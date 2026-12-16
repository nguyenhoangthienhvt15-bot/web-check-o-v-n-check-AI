import asyncio
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import time
import unicodedata
import uuid
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, Optional, Tuple
from urllib.parse import quote

from fastapi import APIRouter, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.quota_manager import quota_manager
from app.core.security_middleware import extract_safe_client_ip
from app.engines.academic_evaluator import academic_evaluator
from app.engines.ai_detector import DeepForensicAcademicAIDetector
from app.engines.discourse_analyzer import discourse_analyzer
from app.engines.formatting_auditor import formatting_auditor
from app.engines.plagiarism import plagiarism_engine
from app.engines.source_verifier import AcademicSourceVerificationEngine
from app.engines.spell_grammar_engine import spell_grammar_engine
from app.services.pdf_report_service import compile_vector_pdf
from app.services.task_manager import async_task_manager
from app.services.verification_service import verification_service
from app.utils.extractor import compute_pdf_annotations, extract_document

logger = logging.getLogger("synapes.scan")

router = APIRouter()
ai_detector = DeepForensicAcademicAIDetector()
source_verifier = AcademicSourceVerificationEngine()

VN_TZ = timezone(timedelta(hours=7))
_SCAN_SEMAPHORE = asyncio.Semaphore(settings.MAX_CONCURRENT_SCANS)
_FILENAME_CLEAN_RE = re.compile(r"[\x00-\x1f\x7f<>:\"/\\|?*]+")


def _sanitize_filename(raw_name: Optional[str]) -> str:
    base = os.path.basename((raw_name or "document.docx").strip())
    cleaned = _FILENAME_CLEAN_RE.sub("_", base).strip(". ")
    if not cleaned:
        return "document.docx"
    if len(cleaned) > 180:
        stem, dot, ext = cleaned.rpartition(".")
        if dot and ext and len(ext) <= 10:
            cleaned = f"{stem[:180 - len(ext) - 1]}.{ext}"
        else:
            cleaned = cleaned[:180]
    return cleaned


def _norm_sent_key(s: str) -> str:
    return re.sub(r"[\s.!?,;:]+$", "", re.sub(r"\s+", " ", (s or "").strip().lower()))


async def _read_upload_bounded(file: UploadFile, max_bytes: int = settings.MAX_UPLOAD_BYTES) -> bytes:
    """Đọc tệp tải lên theo khối 64KB, ngắt ngay nếu vượt 20MB để chống tràn RAM."""
    chunks = []
    total = 0
    chunk_size = 65536
    while True:
        chunk = await file.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=413,
                detail="Tệp tải lên vượt quá dung lượng tối đa cho phép (20MB).",
            )
        chunks.append(chunk)
    return b"".join(chunks)


class ScanSubmissionRequest(BaseModel):
    content: str = Field(..., min_length=20, max_length=250000, description="Nội dung văn bản cần kiểm tra")


class RebuttalRequest(BaseModel):
    cert_id: str = Field(..., min_length=4, max_length=80)
    sentence_id: int = Field(..., ge=1, le=50000)
    reason: str = Field(..., min_length=2, max_length=300)
    notes: str = Field("", max_length=1500)


class RebuttalDeleteRequest(BaseModel):
    cert_id: str = Field(..., min_length=4, max_length=80)
    sentence_id: int = Field(..., ge=1, le=50000)


class PdfReportRequest(BaseModel):
    report_type: str = Field(..., pattern=r"^(main|spelling|sources_type1|sources_type2|sources_type3)$")
    audit_data: Dict[str, Any]


async def analyze_document_content_async(
    text: str,
    filename: Optional[str] = None,
    rendered_html: Optional[str] = None,
    structural_audit: Optional[Dict[str, Any]] = None,
    progress_cb: Optional[Callable[[int, str], None]] = None,
    enable_live: Optional[bool] = None,
    file_bytes: Optional[bytes] = None,
) -> Dict[str, Any]:
    if progress_cb:
        progress_cb(28, "2/5: Đang phân tích Stylometry, Perplexity ngữ liệu và biến thiên nhịp câu...")

    ai_result = await asyncio.to_thread(ai_detector.analyze_full_document, text)
    ai_base_percentage = ai_result["ai_percentage"]
    discourse_audit = await asyncio.to_thread(
        discourse_analyzer.analyze, text, ai_result["sentences"], ai_result
    )
    content_sent_cnt = sum(1 for s in ai_result["sentences"] if not s.get("is_header"))
    discourse_score = float(discourse_audit.get("discourse_ai_score") or 0.0)
    if discourse_score >= 50.0 and content_sent_cnt >= 5:
        ai_percentage = round(min(98.0, ai_base_percentage + (discourse_score - 50.0) * 0.35), 1)
        ai_result = {**ai_result, "ai_percentage": ai_percentage}
    else:
        ai_percentage = ai_base_percentage

    if progress_cb:
        progress_cb(52, "3/5: Đang truy vấn đối soát trực tuyến OpenAlex, CrossRef, arXiv & Wikipedia...")

    plag_audit, citation_audit = await asyncio.gather(
        plagiarism_engine.analyze_multi_tier_plagiarism_async(
            text,
            presegmented_sentences=ai_result["sentences"],
            enable_live_search=enable_live,
        ),
        source_verifier.audit_citation_integrity_async(
            text,
            enable_live_doi_check=enable_live,
        ),
    )

    raw_similarity = plag_audit["raw_similarity_percentage"]
    net_similarity = plag_audit["net_similarity_percentage"]

    plag_matches_by_id: Dict[int, Dict[str, Any]] = {}
    plag_matches_by_text: Dict[str, Dict[str, Any]] = {}
    for m in plag_audit.get("matches", []):
        for s_match in m.get("overlap_sentences", []):
            sid = s_match.get("sentence_id")
            if sid is not None:
                plag_matches_by_id[int(sid)] = s_match
            plag_matches_by_text[_norm_sent_key(s_match.get("text", ""))] = s_match

    enriched_sentences = []
    plag_sentence_count = 0
    semantic_paraphrase_count = 0

    for s in ai_result["sentences"]:
        is_header = s.get("is_header", False)
        sid = s.get("id")
        matched_plag = plag_matches_by_id.get(sid) or plag_matches_by_text.get(_norm_sent_key(s["text"]))
        is_plag = (not is_header) and (matched_plag is not None)

        if is_plag and matched_plag:
            plag_sentence_count += 1
            m_type = matched_plag.get("type", "exact")
            if m_type == "semantic_paraphrase":
                semantic_paraphrase_count += 1
                risk_level = "semantic_paraphrase"
                diag = [matched_plag.get("diagnostics", "Tương đồng ngữ nghĩa / Paraphrase.")]
                rewrite = None
                guidance = "Nên bổ sung trích dẫn nguồn gốc hoặc diễn đạt lại theo lập luận riêng."
            else:
                risk_level = "plagiarism"
                diag = ["Trùng khớp từ vựng mức cao với tài liệu đối chiếu"]
                rewrite = None
                guidance = "Bổ sung trích dẫn chuẩn (IEEE / APA) và dấu ngoặc kép nếu trích nguyên văn."
        else:
            risk_level = s["risk_level"]
            diag = s["diagnostics"]
            rewrite = s.get("rewrite_suggestion")
            guidance = s.get("revision_guidance")

        enriched_sentences.append({
            "id": sid,
            "text": s["text"],
            "is_header": is_header,
            "word_count": s.get("word_count", 0),
            "ai_confidence": s.get("ai_confidence", 0),
            "is_ai": s.get("is_ai", False),
            "is_plagiarism": is_plag,
            "risk_level": risk_level,
            "diagnostics": diag,
            "rewrite_suggestion": rewrite,
            "revision_guidance": guidance,
        })

    if progress_cb:
        progress_cb(76, "4/5: Đang thẩm tra nguồn, rà soát chính tả VI–EN & kiểm toán trình bày...")

    sources_audit, spell_audit = await asyncio.gather(
        source_verifier.verify_sources_async(
            text,
            enriched_sentences,
            citation_audit=citation_audit,
            enable_live=enable_live,
        ),
        asyncio.to_thread(spell_grammar_engine.audit_document, text),
    )

    struct = structural_audit or {
        "images_count": 0,
        "tables_count": 0,
        "media_findings": [],
        "tables_findings": [],
    }

    formatting_audit = await asyncio.to_thread(
        formatting_auditor.audit_formatting,
        text,
        filename=filename,
        file_bytes=file_bytes,
        structural_audit=struct,
        spell_audit=spell_audit,
    )

    academic_evaluation = academic_evaluator.evaluate_document(
        text=text,
        sentences=enriched_sentences,
        ai_result=ai_result,
        plag_audit=plag_audit,
        citation_audit=citation_audit,
        sources_audit=sources_audit,
        spell_audit=spell_audit,
        formatting_audit=formatting_audit,
        discourse_audit=discourse_audit,
    )

    if progress_cb:
        progress_cb(93, "5/5: Đang khởi tạo chứng thư xác thực SQLite & chữ ký điện tử HMAC-SHA256...")

    now_vn = datetime.now(VN_TZ)
    report_date_vn = f"ngày {now_vn.day:02d} tháng {now_vn.month:02d} năm {now_vn.year}"
    report_date = now_vn.strftime("%d/%m/%Y")
    report_time = now_vn.strftime("%H:%M:%S")
    report_datetime = f"{report_time} {report_date}"

    doc_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
    cert_id = f"SYN-2026/BB-GDHT-{doc_hash[:4].upper()}"

    human_authenticity_score = round(max(0.0, 100.0 - ai_percentage), 1)

    verification_info = verification_service.register_certificate(
        cert_id=cert_id,
        filename=filename or "Tài liệu học thuật",
        text=text,
        ai_percentage=ai_percentage,
        plag_percentage=net_similarity,
        orig_percentage=human_authenticity_score,
        ppl=ai_result["perplexity"],
        burstiness=ai_result["burstiness"],
        report_date_vn=report_date_vn,
        report_datetime=report_datetime,
        total_words=len(text.split()),
        total_sentences=len(enriched_sentences),
        net_similarity=net_similarity,
        raw_similarity=raw_similarity,
        highest_single_source_pct=plag_audit["highest_single_source"].get("similarity", 0.0),
        ci_95_low=ai_result.get("ci_95_low", 0.0),
        ci_95_high=ai_result.get("ci_95_high", 0.0),
        yule_k=ai_result.get("yule_k", 85.0),
        citation_matching_ratio=citation_audit["citation_matching_ratio"],
        model_attribution=ai_result.get("model_attribution"),
        academic_verdict=ai_result.get("academic_verdict"),
        verdict_badge=ai_result.get("verdict_badge"),
        academic_integrity_index=ai_result.get("academic_integrity_index"),
    )

    return {
        "status": "COMPLETED",
        "filename": filename or "Tài liệu học thuật",
        "cert_id": cert_id,
        "doc_hash": doc_hash,
        "verification": verification_info,
        "report_date_vn": report_date_vn,
        "report_date": report_date,
        "report_time": report_time,
        "report_datetime": report_datetime,
        "total_words": len(text.split()),
        "total_characters": len(text),
        "total_sentences": len(enriched_sentences),
        "ai_sentence_count": ai_result["ai_sentence_count"],
        "plag_sentence_count": plag_sentence_count,
        "semantic_paraphrase_count": semantic_paraphrase_count,
        "full_text": text,
        "rendered_html": rendered_html or "",
        "structural_audit": struct,
        "sources_verification": sources_audit,
        "citation_integrity": citation_audit,
        "ai_detection": {
            "methodology": ai_result.get("methodology", ""),
            "binoculars_score": ai_result["binoculars_score"],
            "stylometric_index": ai_result["stylometric_index"],
            "is_ai_generated": ai_result["is_ai_generated"],
            "ai_percentage": ai_percentage,
            "ai_percentage_base": ai_base_percentage,
            "discourse": discourse_audit,
            "ci_95": ai_result.get("ci_95", [0.0, 0.0]),
            "ci_95_low": ai_result.get("ci_95_low", 0.0),
            "ci_95_high": ai_result.get("ci_95_high", 0.0),
            "p_value": ai_result.get("p_value"),
            "reliability_level": ai_result.get("reliability_level", ""),
            "confidence_statement": ai_result.get("confidence_statement", ""),
            "ttr": ai_result.get("ttr", 0.72),
            "sttr": ai_result.get("sttr", 0.72),
            "yule_k": ai_result.get("yule_k", 85.0),
            "advanced_stylometrics": ai_result.get("advanced_stylometrics", {}),
            "perplexity": ai_result["perplexity"],
            "burstiness": ai_result["burstiness"],
            "lexical_diversity": ai_result["lexical_diversity"],
            "section_distribution": ai_result["section_distribution"],
            "actual_sections": ai_result.get("actual_sections", []),
            "radar_metrics": ai_result["radar_metrics"],
            "stylometric_consistency": ai_result["stylometric_consistency"],
            "cliche_count": ai_result["cliche_count"],
            "academic_verdict": ai_result.get("academic_verdict", "AN TOÀN HỌC THUẬT"),
            "verdict_badge": ai_result.get("verdict_badge", "SAFE_AUTHENTIC"),
            "academic_integrity_index": ai_result.get("academic_integrity_index", 90.0),
            "model_attribution": ai_result.get("model_attribution", {}),
        },
        "plagiarism": {
            "raw_similarity_percentage": raw_similarity,
            "net_similarity_percentage": net_similarity,
            "highest_single_source": plag_audit["highest_single_source"],
            "longest_matching_sequence": plag_audit["longest_matching_sequence"],
            "quotes_excluded_count": plag_audit["quotes_excluded_count"],
            "references_excluded": plag_audit["references_excluded"],
            "live_candidates_fetched": plag_audit.get("live_candidates_fetched", 0),
            "live_sources_used": plag_audit.get("live_sources_used", []),
            "verdict": plag_audit["verdict"],
            "risk_tier": plag_audit["risk_tier"],
            "corpus_scope": plag_audit["corpus_scope"],
            "attribution_list": plag_audit["attribution_list"],
            "candidates_found": len(plag_audit.get("matches", [])),
            "max_similarity_percentage": net_similarity,
            "semantic_paraphrase_detected": semantic_paraphrase_count > 0,
            "semantic_paraphrase_count": semantic_paraphrase_count,
            "matches": plag_audit.get("matches", []),
        },
        "originality_percentage": human_authenticity_score,
        "sentences": enriched_sentences,
        "spell_grammar_audit": spell_audit,
        "formatting_audit": formatting_audit,
        "academic_evaluation": academic_evaluation,
    }


def analyze_document_content(
    text: str,
    filename: Optional[str] = None,
    rendered_html: Optional[str] = None,
    structural_audit: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Wrapper đồng bộ cho test nội bộ."""
    return asyncio.run(
        analyze_document_content_async(
            text,
            filename=filename,
            rendered_html=rendered_html,
            structural_audit=structural_audit,
            enable_live=False,
        )
    )


async def process_document_background(task_id: str, filename: str, file_bytes: bytes, client_ip: str = "127.0.0.1"):
    """Quy trình phân tích tài liệu thật theo từng giai đoạn (cập nhật tiến độ trực tiếp qua SSE)."""
    try:
        async with _SCAN_SEMAPHORE:
            async_task_manager.update_progress(
                task_id,
                "1/5: Đang bóc tách văn bản, bảng biểu & chuyển đổi công thức toán OMML...",
                14,
            )
            rendered_html, extracted_text, structural_audit = await asyncio.to_thread(
                extract_document, filename, file_bytes
            )

            if len(extracted_text.strip()) < 20:
                raise ValueError("Tệp tải lên không chứa đủ nội dung văn bản (tối thiểu 20 ký tự).")

            def _on_progress(pct: int, stage_msg: str):
                async_task_manager.update_progress(task_id, stage_msg, pct)

            result = await analyze_document_content_async(
                extracted_text,
                filename=filename,
                rendered_html=rendered_html,
                structural_audit=structural_audit,
                progress_cb=_on_progress,
                file_bytes=file_bytes,
            )

            result["tier_used"] = 3
            result["quota_status"] = quota_manager.get_quota_status(client_ip)
            ext = os.path.splitext(filename.lower())[1].lstrip(".")
            result["source_format"] = ext
            if ext == "pdf":
                result["pdf_annotations"] = await asyncio.to_thread(
                    compute_pdf_annotations,
                    file_bytes,
                    result.get("sentences") or [],
                    (result.get("spell_grammar_audit") or {}).get("details") or [],
                    (result.get("formatting_audit") or {}).get("issues") or [],
                    ((result.get("ai_detection") or {}).get("discourse") or {}).get("findings") or [],
                )

            async_task_manager.update_progress(
                task_id,
                "Hoàn tất phân tích! Đang dựng giao diện tài liệu & biên bản xác thực.",
                100,
                status="COMPLETED",
                result=result,
            )
    except ValueError as ve:
        async_task_manager.update_progress(
            task_id,
            str(ve),
            100,
            status="FAILED",
            error=str(ve),
        )
    except Exception:
        logger.exception("Background document scan failed for task_id=%s", task_id)
        safe_msg = "Không thể xử lý tài liệu. Vui lòng kiểm tra định dạng tệp và thử lại."
        async_task_manager.update_progress(
            task_id,
            safe_msg,
            100,
            status="FAILED",
            error=safe_msg,
        )


@router.post("/scan/async")
async def submit_file_scan_async(request: Request, file: UploadFile = File(...)):
    """Tiếp nhận tệp vào hàng đợi phân tích bất đồng bộ (Miễn phí 100%)."""
    client_ip = extract_safe_client_ip(request)
    safe_name = _sanitize_filename(file.filename)
    file_bytes = await _read_upload_bounded(file)

    try:
        task_id = str(uuid.uuid4())
        async_task_manager.create_task(task_id, safe_name)
        asyncio.create_task(process_document_background(task_id, safe_name, file_bytes, client_ip))
        return {
            "task_id": task_id,
            "status": "QUEUED",
            "tier_used": 3,
            "quota": quota_manager.get_quota_status(client_ip),
            "message": "Tài liệu đã được tiếp nhận vào hàng đợi phân tích.",
        }
    except Exception:
        logger.exception("Failed to queue async scan")
        raise HTTPException(status_code=500, detail="Không thể khởi tạo tác vụ phân tích tài liệu.")


@router.get("/scan/status/{task_id}")
def get_scan_task_status(task_id: str):
    """Kiểm tra tiến độ tác vụ."""
    task = async_task_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Không tìm thấy mã tác vụ.")
    return task


@router.get("/scan/stream/{task_id}")
async def stream_scan_task_status(task_id: str, request: Request):
    """Server-Sent Events (SSE) đẩy tiến độ thực tế theo thời gian thực tới giao diện."""
    task = async_task_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Không tìm thấy mã tác vụ.")

    async def event_generator():
        last_sig = None
        for _ in range(480):
            if await request.is_disconnected():
                break
            cur = async_task_manager.get_task(task_id)
            if not cur:
                yield f"event: error\ndata: {json.dumps({'error': 'Tác vụ đã hết hạn.'}, ensure_ascii=False)}\n\n"
                break

            status = cur.get("status")
            sig = (status, cur.get("progress_percent"), cur.get("current_stage"))
            if sig != last_sig:
                last_sig = sig
                if status == "COMPLETED":
                    payload = json.dumps(
                        {
                            "status": "COMPLETED",
                            "progress_percent": 100,
                            "current_stage": cur.get("current_stage"),
                            "result": cur.get("result"),
                        },
                        ensure_ascii=False,
                    )
                    yield f"event: completed\ndata: {payload}\n\n"
                    break
                elif status == "FAILED":
                    payload = json.dumps(
                        {
                            "status": "FAILED",
                            "progress_percent": 100,
                            "error": cur.get("error") or cur.get("current_stage"),
                        },
                        ensure_ascii=False,
                    )
                    yield f"event: error\ndata: {payload}\n\n"
                    break
                else:
                    payload = json.dumps(
                        {
                            "status": status,
                            "progress_percent": cur.get("progress_percent", 10),
                            "current_stage": cur.get("current_stage", ""),
                        },
                        ensure_ascii=False,
                    )
                    yield f"event: progress\ndata: {payload}\n\n"
            await asyncio.sleep(0.25)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/scan/upload")
async def submit_file_scan(request: Request, file: UploadFile = File(...)):
    """Endpoint tải tệp đồng bộ (Miễn phí 100%)."""
    client_ip = extract_safe_client_ip(request)
    safe_name = _sanitize_filename(file.filename)
    file_bytes = await _read_upload_bounded(file)

    try:
        async with _SCAN_SEMAPHORE:
            rendered_html, extracted_text, structural_audit = await asyncio.to_thread(
                extract_document, safe_name, file_bytes
            )

            if len(extracted_text.strip()) < 20:
                raise HTTPException(
                    status_code=400,
                    detail="Tệp tải lên không chứa đủ nội dung văn bản (tối thiểu 20 ký tự).",
                )

            result = await analyze_document_content_async(
                extracted_text,
                filename=safe_name,
                rendered_html=rendered_html,
                structural_audit=structural_audit,
                file_bytes=file_bytes,
            )
            result["tier_used"] = 3
            result["quota_status"] = quota_manager.get_quota_status(client_ip)
            ext = os.path.splitext(safe_name.lower())[1].lstrip(".")
            result["source_format"] = ext
            if ext == "pdf":
                result["pdf_annotations"] = await asyncio.to_thread(
                    compute_pdf_annotations,
                    file_bytes,
                    result.get("sentences") or [],
                    (result.get("spell_grammar_audit") or {}).get("details") or [],
                    (result.get("formatting_audit") or {}).get("issues") or [],
                    ((result.get("ai_detection") or {}).get("discourse") or {}).get("findings") or [],
                )
            return result
    except HTTPException:
        raise
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception:
        logger.exception("Synchronous document scan failed")
        raise HTTPException(status_code=500, detail="Lỗi khi phân tích tệp tài liệu. Vui lòng thử lại.")


@router.post("/scan/direct")
async def scan_direct_sync(payload: ScanSubmissionRequest, request: Request):
    """Endpoint phân tích văn bản dán trực tiếp (Miễn phí 100%)."""
    client_ip = extract_safe_client_ip(request)
    try:
        async with _SCAN_SEMAPHORE:
            result = await analyze_document_content_async(payload.content, filename="Van_ban_dan_truc_tiep.txt")
            result["tier_used"] = 3
            result["quota_status"] = quota_manager.get_quota_status(client_ip)
            result["source_format"] = "paste"
            return result
    except Exception:
        logger.exception("Direct text scan failed")
        raise HTTPException(status_code=500, detail="Lỗi khi phân tích văn bản.")


@router.post("/rebuttal")
def save_author_rebuttal(payload: RebuttalRequest):
    """Lưu giải trình học thuật của tác giả theo câu vào SQLite."""
    saved = verification_service.save_rebuttal(
        cert_id=payload.cert_id,
        sentence_id=payload.sentence_id,
        reason=payload.reason,
        notes=payload.notes,
    )
    return {"status": "SAVED", "rebuttal": saved}


@router.delete("/rebuttal")
def remove_author_rebuttal(payload: RebuttalDeleteRequest):
    """Xóa giải trình học thuật của câu đã lưu trong SQLite."""
    deleted = verification_service.delete_rebuttal(payload.cert_id, payload.sentence_id)
    return {"status": "DELETED" if deleted else "NOT_FOUND"}


_PDF_CACHE: OrderedDict[str, Dict[str, Any]] = OrderedDict()
_PDF_CACHE_MAX_ITEMS = 20
_PDF_CACHE_TTL_SECONDS = 600


def _prune_pdf_cache() -> None:
    now = time.time()
    expired = [
        k for k, v in _PDF_CACHE.items()
        if (now - float(v.get("created_at", 0))) > _PDF_CACHE_TTL_SECONDS
    ]
    for k in expired:
        _PDF_CACHE.pop(k, None)
    while len(_PDF_CACHE) > _PDF_CACHE_MAX_ITEMS:
        _PDF_CACHE.popitem(last=False)


def _resolve_public_base_url(request: Request) -> str:
    base = str(request.base_url).rstrip("/")
    proto = (request.headers.get("x-forwarded-proto") or "").split(",")[0].strip().lower()
    if proto == "https" and base.startswith("http://"):
        base = "https://" + base[len("http://"):]
    return base


def _build_pdf_content_disposition(
    report_type: str,
    raw_filename: Optional[str],
    inline: bool = False,
) -> Tuple[str, str]:
    clean_utf8 = _sanitize_filename(raw_filename or "Tai_lieu")
    stem_utf8 = os.path.splitext(clean_utf8)[0][:60].strip(" .-_") or "Tai_lieu"

    vn_ascii = stem_utf8.replace("đ", "d").replace("Đ", "D")
    vn_ascii = unicodedata.normalize("NFKD", vn_ascii).encode("ascii", "ignore").decode("ascii")
    ascii_stem = re.sub(r"[^A-Za-z0-9_-]+", "_", vn_ascii).strip("_")[:60] or "Tai_lieu"

    ascii_name = f"SYNAPES_{report_type}_{ascii_stem}.pdf"
    utf8_name = f"SYNAPES_{report_type}_{stem_utf8}.pdf"
    disp = "inline" if inline else "attachment"
    header_val = f'{disp}; filename="{ascii_name}"; filename*=UTF-8\'\'{quote(utf8_name)}'
    return ascii_name, header_val


@router.post("/report/pdf")
async def export_vector_pdf_report(payload: PdfReportRequest, request: Request):
    """Biên soạn và trả về Vector A4 PDF bằng Typst (tên file ASCII + RFC5987 UTF-8 an toàn tuyệt đối)."""
    try:
        base_url = _resolve_public_base_url(request)
        pdf_bytes = await asyncio.to_thread(
            compile_vector_pdf,
            payload.report_type,
            payload.audit_data,
            base_url=base_url,
        )
        raw_name = str((payload.audit_data or {}).get("filename") or (payload.audit_data or {}).get("cert_id") or "Tai_lieu")
        _, cd_header = _build_pdf_content_disposition(payload.report_type, raw_name, inline=False)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": cd_header,
                "Content-Length": str(len(pdf_bytes)),
                "Cache-Control": "no-store",
            },
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception:
        logger.exception("Vector PDF generation failed")
        raise HTTPException(status_code=500, detail="Không thể khởi tạo báo cáo Vector PDF.")


@router.post("/report/pdf/prepare")
async def prepare_vector_pdf_report(payload: PdfReportRequest, request: Request):
    """Biên soạn Vector PDF và cấp URL tải trực tiếp / xem trước ổn định cho mọi trình duyệt."""
    try:
        base_url = _resolve_public_base_url(request)
        pdf_bytes = await asyncio.to_thread(
            compile_vector_pdf,
            payload.report_type,
            payload.audit_data,
            base_url=base_url,
        )
        raw_name = str((payload.audit_data or {}).get("filename") or (payload.audit_data or {}).get("cert_id") or "Tai_lieu")
        ascii_name, _ = _build_pdf_content_disposition(payload.report_type, raw_name, inline=False)

        _prune_pdf_cache()
        token = secrets.token_urlsafe(18)
        _PDF_CACHE[token] = {
            "bytes": pdf_bytes,
            "report_type": payload.report_type,
            "raw_name": raw_name,
            "ascii_name": ascii_name,
            "created_at": time.time(),
        }
        _prune_pdf_cache()

        return {
            "token": token,
            "filename": ascii_name,
            "size_bytes": len(pdf_bytes),
            "download_url": f"{settings.API_V1_STR}/report/pdf/file/{token}",
            "preview_url": f"{settings.API_V1_STR}/report/pdf/file/{token}?inline=1",
        }
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception:
        logger.exception("Vector PDF prepare failed")
        raise HTTPException(status_code=500, detail="Không thể khởi tạo báo cáo Vector PDF.")


@router.get("/report/pdf/file/{token}")
@router.head("/report/pdf/file/{token}")
def download_prepared_vector_pdf(token: str, inline: bool = Query(False)):
    """Trả về file PDF đã chuẩn bị qua HTTP GET/HEAD gốc của trình duyệt."""
    _prune_pdf_cache()
    entry = _PDF_CACHE.get(token)
    if not entry:
        raise HTTPException(status_code=404, detail="Tệp PDF đã hết hạn hoặc không tồn tại. Vui lòng tạo lại.")

    _, cd_header = _build_pdf_content_disposition(
        entry.get("report_type") or "main",
        entry.get("raw_name") or "Tai_lieu",
        inline=inline,
    )
    pdf_bytes = entry["bytes"]
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": cd_header,
            "Content-Length": str(len(pdf_bytes)),
            "Cache-Control": "private, max-age=300",
        },
    )


@router.get("/verify")
@router.get("/verify/{code_or_hash:path}")
def verify_document_certificate(
    code_or_hash: Optional[str] = None,
    id: Optional[str] = Query(None),
    hash: Optional[str] = Query(None),
    fn: Optional[str] = Query(None),
    orig: Optional[float] = Query(None),
    ai: Optional[float] = Query(None),
    plag: Optional[float] = Query(None),
    ppl: Optional[float] = Query(None),
    b: Optional[float] = Query(None),
    dt: Optional[str] = Query(None),
    w: Optional[int] = Query(None),
    s: Optional[int] = Query(None),
    mdl: Optional[str] = Query(None),
    sig: Optional[str] = Query(None),
):
    """API tra cứu chứng thư xác thực số hóa trên SQLite & chữ ký HMAC-SHA256."""
    lookup_id = id or code_or_hash
    lookup_hash = hash or code_or_hash

    if sig is not None and fn is not None and (lookup_id or lookup_hash):
        cid_chk = lookup_id or f"SYN-2026/BB-GDHT-{(lookup_hash or '0000')[:4].upper()}"
        if not verification_service.verify_qr_signature(
            sig=sig, cert_id=cid_chk, doc_hash=lookup_hash or "", orig=orig, ai=ai, plag=plag, ppl=ppl, b=b
        ):
            raise HTTPException(
                status_code=403,
                detail="Chữ ký xác thực biên bản QR không hợp lệ hoặc tham số đã bị chỉnh sửa.",
            )

    cert = verification_service.get_certificate(cert_id=lookup_id, doc_hash=lookup_hash)

    if not cert and (lookup_id or lookup_hash) and fn:
        cid = lookup_id or f"SYN-2026/BB-GDHT-{(lookup_hash or '0000')[:4].upper()}"
        sig_valid = verification_service.verify_qr_signature(
            sig=sig,
            cert_id=cid,
            doc_hash=lookup_hash or "",
            orig=orig,
            ai=ai,
            plag=plag,
            ppl=ppl,
            b=b,
        )
        if not sig_valid:
            raise HTTPException(
                status_code=403,
                detail="Chữ ký xác thực biên bản QR không hợp lệ hoặc tham số đã bị chỉnh sửa.",
            )
        dhash = lookup_hash or hashlib.sha256(f"{cid}_{fn}".encode("utf-8")).hexdigest()
        detected_model = mdl or "Văn phong Tác giả Tự nhiên (Stylometric Profile)"
        cert = verification_service.register_certificate(
            cert_id=cid,
            filename=_sanitize_filename(fn),
            text=f"{fn}_{cid}_{dhash}",
            ai_percentage=float(ai if ai is not None else 0.0),
            plag_percentage=float(plag if plag is not None else 0.0),
            orig_percentage=float(orig if orig is not None else 100.0),
            ppl=float(ppl if ppl is not None else 100.0),
            burstiness=float(b if b is not None else 0.7),
            report_date_vn="ngày 16 tháng 12 năm 2026",
            report_datetime=dt or "16/12/2026 UTC+7",
            total_words=w or 0,
            total_sentences=s or 0,
            model_attribution={
                "primary_model": detected_model,
                "confidence": 0.9,
                "family": "natural" if "tự nhiên" in detected_model.lower() else "hybrid",
            },
        )

    if not cert:
        raise HTTPException(status_code=404, detail="Không tìm thấy chứng thư hợp lệ với mã cung cấp.")
    return cert


@router.get("/self-test")
def run_regression_self_test(request: Request):
    """Chạy bộ kiểm chuẩn nội bộ (yêu cầu X-Admin-Key hợp lệ)."""
    admin_key = (settings.SYNAPES_ADMIN_KEY or "").strip()
    req_key = (request.headers.get("X-Admin-Key") or "").strip()
    if not admin_key or not req_key or not hmac.compare_digest(req_key, admin_key):
        raise HTTPException(status_code=404, detail="Not Found")
    from app.engines.regression_harness import ForensicRegressionHarness
    harness = ForensicRegressionHarness()
    return harness.run_all_benchmarks()


@router.get("/quota/status")
def get_ip_quota_status(request: Request):
    """Trả về trạng thái truy cập toàn phần miễn phí 100%."""
    client_ip = extract_safe_client_ip(request)
    return quota_manager.get_quota_status(client_ip)
