import html as html_lib
import io
import re
import zipfile
import xml.etree.ElementTree as ET
from typing import Tuple, Dict, Any, List, Optional

import mammoth
from pypdf import PdfReader

try:
    import pymupdf as fitz
    _HAS_FITZ = True
except ImportError:
    _HAS_FITZ = False

from app.utils.omml_latex import omml_to_latex, enhance_plain_text_math
from app.services.mcp_latex_bridge import mcp_math_bridge

MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB
MAX_PDF_PAGES = 500


def _sanitize_mammoth_html(html_str: str) -> str:
    """Loại bỏ toàn bộ thẻ/thuộc tính có khả năng thực thi mã (XSS) khỏi HTML sinh từ DOCX."""
    if not html_str:
        return ""
    cleaned = re.sub(
        r"<\s*(script|iframe|object|embed|style|svg|form|meta|link|base)\b[^>]*>.*?<\s*/\s*\1\s*>",
        "",
        html_str,
        flags=re.IGNORECASE | re.DOTALL,
    )
    cleaned = re.sub(
        r"<\s*(script|iframe|object|embed|style|svg|form|meta|link|base)\b[^>]*/?\s*>",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        r"\s+on[a-z0-9_-]+\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s>]+)",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )

    def _sanitize_uri_attr(match: re.Match) -> str:
        attr = match.group(1)
        quote = match.group(2)
        val = match.group(3).strip()
        val_lower = re.sub(r"[\s\x00-\x1f]+", "", val.lower())
        if val_lower.startswith(("javascript:", "vbscript:")):
            return f'{attr}={quote}#{quote}'
        if val_lower.startswith("data:") and not re.match(
            r"^data:image/(png|jpeg|jpg|gif|webp);base64,[a-z0-9+/=]+$",
            val_lower,
        ):
            return f'{attr}={quote}#{quote}'
        return match.group(0)

    cleaned = re.sub(
        r"\b(href|src|action|formaction)\s*=\s*([\"'])(.*?)\2",
        _sanitize_uri_attr,
        cleaned,
        flags=re.IGNORECASE | re.DOTALL,
    )
    return cleaned


def validate_and_sanitize_upload(filename: str, file_bytes: bytes) -> str:
    """
    KIỂM DUYỆT TỆP KHÔNG TIN CẬY (ZERO-TRUST FILE SANITIZATION):
    1. Giới hạn kích thước tối đa 20MB.
    2. Kiểm tra Magic Bytes nhị phân chống giả mạo đuôi tệp.
    3. Chống Zip Bomb, Zip Slip, và XXE / Billion Laughs.
    4. Từ chối .doc OLE2 cũ kèm hướng dẫn chuyển sang .docx.
    """
    if len(file_bytes) > MAX_FILE_SIZE:
        raise ValueError("Tệp tải lên vượt quá dung lượng tối đa cho phép (20MB).")

    if not filename or "." not in filename:
        raise ValueError("Tên tệp không hợp lệ: Thiếu phần mở rộng.")

    ext = filename.lower().split(".")[-1]

    if ext == "doc":
        if file_bytes.startswith(b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1"):
            raise ValueError(
                "Định dạng .doc cũ (Word 97-2003 OLE2) không được hỗ trợ trực tiếp. Vui lòng mở bằng Word và lưu lại dưới dạng .docx."
            )
        if not file_bytes.startswith(b"PK\x03\x04"):
            raise ValueError(
                "Định dạng .doc cũ không được hỗ trợ trực tiếp. Vui lòng lưu tài liệu sang chuẩn .docx hoặc .pdf."
            )

    if ext in ["docx", "doc"]:
        if not file_bytes.startswith(b"PK\x03\x04"):
            raise ValueError(
                "Cảnh báo an ninh: Chữ ký nhị phân (Magic Bytes) không khớp với tệp Word DOCX chuẩn."
            )

        try:
            with zipfile.ZipFile(io.BytesIO(file_bytes), "r") as zf:
                total_uncompressed = 0
                file_count = 0
                for info in zf.infolist():
                    file_count += 1
                    if ".." in info.filename or info.filename.startswith(("/", "\\")):
                        raise ValueError("Cảnh báo an ninh: Đường dẫn bên trong tệp nén không hợp lệ.")
                    total_uncompressed += info.file_size
                    if info.file_size > 25 * 1024 * 1024:
                        raise ValueError("Cảnh báo an ninh: Tệp con trong tài liệu nén vượt quá ngưỡng an toàn.")
                    if total_uncompressed > 35 * 1024 * 1024:
                        raise ValueError("Cảnh báo an ninh: Kích thước giải nén vượt quá 35MB (Chống Zip Bomb).")
                    if file_count > 300:
                        raise ValueError("Cảnh báo an ninh: Số lượng thành phần trong tệp vượt quá ngưỡng bình thường.")

                    if info.filename.lower().endswith((".xml", ".rels")):
                        xml_sample = zf.read(info.filename)[:16384].upper()
                        if b"<!DOCTYPE" in xml_sample or b"<!ENTITY" in xml_sample:
                            raise ValueError("Cảnh báo an ninh: Tài liệu chứa thực thể XML không hợp lệ.")

                if "word/document.xml" not in zf.namelist():
                    raise ValueError("Tệp DOCX không hợp lệ: Thiếu thành phần bắt buộc word/document.xml.")
        except zipfile.BadZipFile:
            raise ValueError("Tệp DOCX bị lỗi hoặc bị hư hỏng cấu trúc nhị phân.")

    elif ext == "pdf":
        if b"%PDF-" not in file_bytes[:1024]:
            raise ValueError("Cảnh báo an ninh: Chữ ký nhị phân không khớp với tệp PDF chuẩn.")

    elif ext in ["txt", "md"]:
        if b"\x00" in file_bytes[:4096]:
            raise ValueError("Cảnh báo an ninh: Tệp văn bản chứa ký tự nhị phân nghi vấn.")

    else:
        raise ValueError(f"Định dạng .{ext} không được hỗ trợ. Vui lòng tải file .docx, .pdf hoặc .txt.")

    return ext


def convert_omml_in_xml(xml_bytes: bytes) -> bytes:
    """Chuyển đổi thẻ công thức toán học Word (m:oMath, m:oMathPara) sang LaTeX trong XML."""
    upper_head = xml_bytes.upper()
    if b"<!DOCTYPE" in upper_head or b"<!ENTITY" in upper_head:
        raise ValueError("Tài liệu chứa thực thể XML không hợp lệ.")

    try:
        root = ET.fromstring(xml_bytes)
        ns = {
            "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
            "m": "http://schemas.openxmlformats.org/officeDocument/2006/math",
        }

        for para in root.findall(".//m:oMathPara", ns):
            math_parts = []
            for omath in para.findall(".//m:oMath", ns):
                l = omml_to_latex(omath, display_mode=True)
                if l:
                    math_parts.append(l)
            if math_parts:
                combined_latex = " ".join(math_parts)
                t = ET.Element(f'{{{ns["w"]}}}t')
                t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
                t.text = f" {combined_latex} "
                para.clear()
                para.tag = f'{{{ns["w"]}}}r'
                para.append(t)

        for omath in root.findall(".//m:oMath", ns):
            l = omml_to_latex(omath, display_mode=False)
            if l:
                t = ET.Element(f'{{{ns["w"]}}}t')
                t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
                t.text = f" {l} "
                omath.clear()
                omath.tag = f'{{{ns["w"]}}}r'
                omath.append(t)

        return ET.tostring(root, encoding="utf-8")
    except ValueError:
        raise
    except Exception:
        return xml_bytes


def preprocess_docx_math(file_bytes: bytes) -> bytes:
    """Tiền xử lý DOCX trong bộ nhớ: chuyển OMML sang LaTeX trong word/document.xml."""
    try:
        in_buf = io.BytesIO(file_bytes)
        if not zipfile.is_zipfile(in_buf):
            return file_bytes

        out_buf = io.BytesIO()
        with zipfile.ZipFile(in_buf, "r") as zin, zipfile.ZipFile(out_buf, "w", compression=zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == "word/document.xml":
                    data = convert_omml_in_xml(data)
                zout.writestr(item, data)

        return out_buf.getvalue()
    except ValueError:
        raise
    except Exception:
        return file_bytes


def _extract_pdf_page_text_fitz(page) -> str:
    """
    Trích xuất văn bản PDF theo đúng thứ tự đọc (hỗ trợ phát hiện bố cục 2 cột chuẩn IEEE/ACM).
    """
    blocks = page.get_text("blocks") or []
    text_blocks = [b for b in blocks if len(b) >= 5 and (len(b) < 7 or b[6] == 0) and (b[4] or "").strip()]
    if not text_blocks:
        return ""

    mid_x = page.rect.width * 0.5
    narrow_left = [b for b in text_blocks if b[2] <= mid_x + 18]
    narrow_right = [b for b in text_blocks if b[0] >= mid_x - 18]
    spanning = [b for b in text_blocks if b not in narrow_left and b not in narrow_right]

    # Chỉ xếp kiểu 2 cột khi cả 2 nửa đều có nhiều khối nội dung độc lập
    if len(narrow_left) >= 2 and len(narrow_right) >= 2:
        spanning_top = [b for b in spanning if b[3] < min(b[1] for b in narrow_left + narrow_right)]
        spanning_bot = [b for b in spanning if b not in spanning_top]
        ordered = (
            sorted(spanning_top, key=lambda b: (round(b[1], 1), b[0]))
            + sorted(narrow_left, key=lambda b: (round(b[1], 1), b[0]))
            + sorted(narrow_right, key=lambda b: (round(b[1], 1), b[0]))
            + sorted(spanning_bot, key=lambda b: (round(b[1], 1), b[0]))
        )
    else:
        ordered = sorted(text_blocks, key=lambda b: (round(b[1], 1), b[0]))

    return "\n".join((b[4] or "").strip() for b in ordered if (b[4] or "").strip())


def audit_media_and_tables(rendered_html: str, raw_text: str, pdf_image_count: int = 0) -> Dict[str, Any]:
    """
    Giám định cấu trúc Hình ảnh, Biểu đồ và Bảng số liệu dựa trên ngữ cảnh lân cận thực tế.
    """
    img_matches = list(re.finditer(r"<img[^>]+>", rendered_html))
    table_matches = list(re.finditer(r"<table[^>]*>.*?</table>", rendered_html, re.DOTALL))

    plain_rendered = re.sub(r"<[^>]+>", " ", rendered_html)
    plain_rendered = re.sub(r"\s+", " ", plain_rendered)

    media_findings: List[Dict[str, Any]] = []
    img_total = max(len(img_matches), pdf_image_count)

    for idx in range(img_total):
        fig_num = idx + 1
        cap_m = re.search(rf"(hình|figure|sơ đồ|biểu đồ)\s*{fig_num}\b[:.\-\s]*([^\n]{{0,120}})", raw_text, re.IGNORECASE)
        has_fig_caption = bool(cap_m)

        # Kiểm tra nguồn trích dẫn ngay quanh nhãn chú thích Hình đó (không match toàn văn mù)
        local_ctx = ""
        if cap_m:
            s_i = max(0, cap_m.start() - 120)
            e_i = min(len(raw_text), cap_m.end() + 180)
            local_ctx = raw_text[s_i:e_i]
        elif idx < len(img_matches):
            m = img_matches[idx]
            html_ctx = rendered_html[max(0, m.start() - 400):min(len(rendered_html), m.end() + 500)]
            local_ctx = re.sub(r"<[^>]+>", " ", html_ctx)

        has_citation = bool(re.search(r"(nguồn|source|theo)\s*[:–—\-]|(\[[0-9]+\]|\([A-ZÀ-Ỹ][^\)]{3,40}(?:19|20)\d{2}\))", local_ctx, re.IGNORECASE))

        status = "CẦN LƯU Ý"
        notes = []
        if not has_fig_caption:
            notes.append(f"Chưa thấy nhãn chú thích quy chuẩn ngay cạnh hình (Ví dụ: 'Hình {fig_num}: Tên sơ đồ...').")
        if not has_citation:
            notes.append("Chưa thấy ghi chú nguồn gốc ngay tại chú thích hình ('Nguồn: ...' hoặc trích dẫn chuẩn).")
        if has_fig_caption and has_citation:
            status = "HỢP LỆ"
            notes.append("Đầy đủ nhãn chú thích và nguồn gốc trích dẫn tại vị trí hình.")

        media_findings.append({
            "index": fig_num,
            "status": status,
            "has_caption": has_fig_caption,
            "has_source": has_citation,
            "notes": " ".join(notes),
        })

    tables_findings: List[Dict[str, Any]] = []
    for idx, m in enumerate(table_matches):
        tbl = m.group(0)
        tbl_num = idx + 1
        html_before = re.sub(r"<[^>]+>", " ", rendered_html[max(0, m.start() - 350):m.start()])
        html_after = re.sub(r"<[^>]+>", " ", rendered_html[m.end():min(len(rendered_html), m.end() + 250)])
        nearby_text = f"{html_before} {html_after}"

        has_tbl_caption = bool(
            re.search(rf"(bảng|table)\s*{tbl_num}\b", nearby_text, re.IGNORECASE)
            or re.search(rf"(bảng|table)\s*{tbl_num}\b", raw_text, re.IGNORECASE)
        )
        has_units = bool(re.search(r"(đơn vị|unit|%|ms|s\b|kb|mb|bpm|hz|°c|vnd|usd|\(.*?\))", tbl, re.IGNORECASE))

        status = "CẦN LƯU Ý"
        notes = []
        if not has_tbl_caption:
            notes.append(f"Chưa thấy tiêu đề bảng quy chuẩn gần Bảng {tbl_num} (Ví dụ: 'Bảng {tbl_num}: Thông số...').")
        if not has_units:
            notes.append("Nên bổ sung rõ đơn vị đo lường cho các cột dữ liệu định lượng.")
        if has_tbl_caption and has_units:
            status = "HỢP LỆ"
            notes.append("Đầy đủ tiêu đề bảng và thông số đơn vị đo lường chuẩn.")

        tables_findings.append({
            "index": tbl_num,
            "status": status,
            "has_caption": has_tbl_caption,
            "has_units": has_units,
            "notes": " ".join(notes),
        })

    return {
        "images_count": img_total,
        "tables_count": len(table_matches),
        "media_findings": media_findings,
        "tables_findings": tables_findings,
    }


def extract_document(filename: str, file_bytes: bytes) -> Tuple[str, str, Dict[str, Any]]:
    """Bóc tách tài liệu trả về (rendered_html sạch XSS, raw_text sạch, structural_audit)."""
    ext = validate_and_sanitize_upload(filename, file_bytes)

    if ext in ["docx", "doc"]:
        processed_bytes = preprocess_docx_math(file_bytes)

        html_result = mammoth.convert_to_html(io.BytesIO(processed_bytes))
        rendered_html = _sanitize_mammoth_html(html_result.value)

        text_result = mammoth.extract_raw_text(io.BytesIO(processed_bytes))
        raw_text = text_result.value.strip()

        rendered_html = _sanitize_mammoth_html(enhance_plain_text_math(rendered_html, is_html=True))
        raw_text = enhance_plain_text_math(raw_text, is_html=False)

        structural_audit = audit_media_and_tables(rendered_html, raw_text)
        structural_audit["math_audit"] = mcp_math_bridge.audit_math_density(raw_text)
        return rendered_html, raw_text, structural_audit

    elif ext == "pdf":
        pages_html: List[str] = []
        raw_pages: List[str] = []
        pdf_images_total = 0

        if _HAS_FITZ:
            doc = fitz.open(stream=file_bytes, filetype="pdf")
            try:
                if doc.page_count > MAX_PDF_PAGES:
                    raise ValueError(f"Tài liệu PDF vượt quá giới hạn tối đa {MAX_PDF_PAGES} trang.")
                for idx in range(doc.page_count):
                    page = doc[idx]
                    pdf_images_total += len(page.get_images(full=False))
                    t = _extract_pdf_page_text_fitz(page)
                    raw_pages.append(t)
                    if t.strip():
                        t_math = enhance_plain_text_math(t, is_html=False)
                        safe_t = html_lib.escape(t_math).replace("\n", "<br>")
                        pages_html.append(f"<div class='pdf-page-marker' data-page='{idx+1}'></div>{safe_t}")
            finally:
                doc.close()
        else:
            reader = PdfReader(io.BytesIO(file_bytes))
            if len(reader.pages) > MAX_PDF_PAGES:
                raise ValueError(f"Tài liệu PDF vượt quá giới hạn tối đa {MAX_PDF_PAGES} trang.")
            for idx, page in enumerate(reader.pages):
                try:
                    pdf_images_total += len(page.images)
                except Exception:
                    pass
                t = page.extract_text() or ""
                raw_pages.append(t)
                if t.strip():
                    t_math = enhance_plain_text_math(t, is_html=False)
                    safe_t = html_lib.escape(t_math).replace("\n", "<br>")
                    pages_html.append(f"<div class='pdf-page-marker' data-page='{idx+1}'></div>{safe_t}")

        raw_text = enhance_plain_text_math("\n\n".join(raw_pages).strip(), is_html=False)
        if len(raw_text.strip()) < 20 and pdf_images_total > 0:
            raise ValueError(
                "Tệp PDF này là bản quét hình ảnh (không chứa lớp văn bản). Vui lòng chuyển sang PDF có thể chọn chữ hoặc tệp .docx."
            )

        rendered_html = (
            "<div class='pdf-rendered-body'>"
            + "<hr class='my-8 border-dashed border-zinc-300'>".join(pages_html)
            + "</div>"
        )
        structural_audit = audit_media_and_tables(rendered_html, raw_text, pdf_image_count=pdf_images_total)
        structural_audit["math_audit"] = mcp_math_bridge.audit_math_density(raw_text)
        return rendered_html, raw_text, structural_audit

    elif ext in ["txt", "md"]:
        raw_text = file_bytes.decode("utf-8", errors="ignore").strip()
        raw_text = enhance_plain_text_math(raw_text, is_html=False)
        safe_html_text = html_lib.escape(raw_text)
        rendered_html = f"<div class='whitespace-pre-wrap font-times text-base'>{safe_html_text}</div>"
        structural_audit = audit_media_and_tables(rendered_html, raw_text)
        structural_audit["math_audit"] = mcp_math_bridge.audit_math_density(raw_text)
        return rendered_html, raw_text, structural_audit

    else:
        raise ValueError(f"Định dạng .{ext} không được hỗ trợ. Vui lòng tải file .docx, .pdf hoặc .txt.")


def _normalize_fitz_rects(rects: List[Any], page_w: float, page_h: float) -> List[List[float]]:
    """Chuẩn hóa danh sách fitz.Rect theo tỷ lệ [x, y, w, h] trong [0..1] và gộp các đoạn cùng dòng."""
    if page_w <= 0 or page_h <= 0 or not rects:
        return []

    raw: List[List[float]] = []
    for r in rects:
        x0 = max(0.0, float(r.x0))
        y0 = max(0.0, float(r.y0))
        x1 = min(page_w, float(r.x1))
        y1 = min(page_h, float(r.y1))
        if x1 - x0 < 1.5 or y1 - y0 < 1.5:
            continue
        raw.append([x0, y0, x1, y1])

    if not raw:
        return []

    raw.sort(key=lambda b: (round(b[1], 1), b[0]))
    merged: List[List[float]] = [raw[0][:]]
    for cur in raw[1:]:
        prev = merged[-1]
        h_min = max(1.0, min(prev[3] - prev[1], cur[3] - cur[1]))
        y_overlap = min(prev[3], cur[3]) - max(prev[1], cur[1])
        if y_overlap > h_min * 0.5 and cur[0] <= prev[2] + 6.0 and cur[0] >= prev[0] - 4.0:
            prev[0] = min(prev[0], cur[0])
            prev[1] = min(prev[1], cur[1])
            prev[2] = max(prev[2], cur[2])
            prev[3] = max(prev[3], cur[3])
        else:
            merged.append(cur[:])

    return [
        [
            round(b[0] / page_w, 5),
            round(b[1] / page_h, 5),
            round((b[2] - b[0]) / page_w, 5),
            round((b[3] - b[1]) / page_h, 5),
        ]
        for b in merged[:24]
    ]


def compute_pdf_annotations(
    file_bytes: bytes,
    sentences: List[Dict[str, Any]],
    spell_details: List[Dict[str, Any]],
    format_issues: Optional[List[Dict[str, Any]]] = None,
    discourse_findings: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Định vị tọa độ thực [x, y, w, h] của câu nghi vấn, lỗi chính tả, lỗi trình bày và dấu hiệu diễn ngôn AI trên trang PDF gốc."""
    if not _HAS_FITZ or not file_bytes:
        return {"page_count": 0, "pages": [], "sentence_rects": [], "spell_rects": [], "format_rects": [], "discourse_rects": []}

    pages_meta: List[Dict[str, Any]] = []
    sentence_rects: List[Dict[str, Any]] = []
    spell_rects: List[Dict[str, Any]] = []
    format_rects: List[Dict[str, Any]] = []
    discourse_rects: List[Dict[str, Any]] = []

    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
    except Exception:
        return {"page_count": 0, "pages": [], "sentence_rects": [], "spell_rects": [], "format_rects": [], "discourse_rects": []}

    try:
        max_pages = min(doc.page_count, 120)
        page_objs = []
        for idx in range(max_pages):
            page = doc[idx]
            page_objs.append(page)
            pages_meta.append({
                "page": idx + 1,
                "width": round(float(page.rect.width), 2),
                "height": round(float(page.rect.height), 2),
            })

        flagged = [
            s for s in (sentences or [])
            if isinstance(s, dict)
            and not s.get("is_header")
            and s.get("risk_level") in ("high_ai", "medium_ai", "plagiarism", "semantic_paraphrase", "rebutted")
        ][:180]

        for s in flagged:
            clean = re.sub(r"\s+", " ", str(s.get("text") or "")).strip()
            if len(clean) < 12:
                continue

            snippet = clean[:140]
            best_page_idx = -1
            best_rects: List[Any] = []

            for p_idx, page in enumerate(page_objs):
                hits = page.search_for(snippet)
                if hits:
                    best_page_idx = p_idx
                    best_rects = hits
                    break

            if best_page_idx < 0:
                words = clean.split()
                phrases: List[str] = []
                if len(words) >= 6:
                    step = max(5, len(words) // 4)
                    for i in range(0, len(words), step):
                        chunk = " ".join(words[i:i + 7])
                        if len(chunk) >= 12:
                            phrases.append(chunk)
                        if len(phrases) >= 4:
                            break
                elif len(clean) >= 12:
                    phrases.append(clean)

                best_score = 0
                for p_idx, page in enumerate(page_objs):
                    matched_hits: List[Any] = []
                    phrase_hits = 0
                    for ph in phrases:
                        res = page.search_for(ph)
                        if res:
                            phrase_hits += 1
                            matched_hits.extend(res)
                    if phrase_hits > best_score:
                        best_score = phrase_hits
                        best_page_idx = p_idx
                        best_rects = matched_hits

            if best_page_idx >= 0 and best_rects:
                pw = float(page_objs[best_page_idx].rect.width)
                ph = float(page_objs[best_page_idx].rect.height)
                norm = _normalize_fitz_rects(best_rects, pw, ph)
                if norm:
                    diags = s.get("diagnostics") or []
                    sentence_rects.append({
                        "page": best_page_idx + 1,
                        "sentence_id": s.get("id"),
                        "risk_level": s.get("risk_level"),
                        "ai_confidence": s.get("ai_confidence", 0),
                        "summary": str(diags[0])[:140] if diags else "",
                        "rects": norm,
                    })

        seen_spell_words: Dict[str, int] = {}
        for d in (spell_details or [])[:120]:
            if not isinstance(d, dict):
                continue
            err_word = re.sub(r"\s+", " ", str(d.get("error_text") or "")).strip()
            if len(err_word) < 2:
                continue
            key_low = err_word.lower()
            if seen_spell_words.get(key_low, 0) >= 3:
                continue

            found_count = seen_spell_words.get(key_low, 0)
            for p_idx, page in enumerate(page_objs):
                hits = page.search_for(err_word)
                if not hits:
                    continue
                pw = float(page.rect.width)
                ph = float(page.rect.height)
                norm = _normalize_fitz_rects(hits, pw, ph)
                for nr in norm:
                    if found_count >= 3:
                        break
                    spell_rects.append({
                        "page": p_idx + 1,
                        "error_text": err_word,
                        "suggestion": str(d.get("suggestion") or ""),
                        "rule": str(d.get("rule") or ""),
                        "lang_label": str(d.get("lang_label") or "VI/EN"),
                        "rects": [nr],
                    })
                    found_count += 1
                if found_count >= 3:
                    break
            seen_spell_words[key_low] = found_count

        # Định vị các lỗi trình bày / thể thức có anchor_text trên PDF
        for iss in (format_issues or [])[:40]:
            if not isinstance(iss, dict):
                continue
            anchor = re.sub(r"\s+", " ", str(iss.get("anchor_text") or "")).strip()
            if len(anchor) < 4:
                continue
            snippet = anchor[:85]
            for p_idx, page in enumerate(page_objs):
                hits = page.search_for(snippet)
                if not hits and len(snippet) > 36:
                    hits = page.search_for(snippet[:36])
                if not hits:
                    continue
                pw = float(page.rect.width)
                ph = float(page.rect.height)
                norm = _normalize_fitz_rects(hits[:3], pw, ph)
                if norm:
                    format_rects.append({
                        "page": p_idx + 1,
                        "issue_id": iss.get("id"),
                        "category": str(iss.get("category") or "Trình bày"),
                        "severity": str(iss.get("severity") or "MEDIUM"),
                        "title": str(iss.get("title") or ""),
                        "detail": str(iss.get("detail") or ""),
                        "recommendation": str(iss.get("recommendation") or ""),
                        "rects": norm,
                    })
                    break

        # Định vị các dấu hiệu diễn ngôn AI trên trang PDF gốc
        for df in (discourse_findings or [])[:25]:
            if not isinstance(df, dict):
                continue
            anchor = re.sub(r"\s+", " ", str(df.get("anchor_text") or "")).strip()
            if len(anchor) < 4:
                continue
            snippet = anchor[:85]
            for p_idx, page in enumerate(page_objs):
                hits = page.search_for(snippet)
                if not hits and len(snippet) > 36:
                    hits = page.search_for(snippet[:36])
                if not hits:
                    continue
                pw = float(page.rect.width)
                ph = float(page.rect.height)
                norm = _normalize_fitz_rects(hits[:3], pw, ph)
                if norm:
                    discourse_rects.append({
                        "page": p_idx + 1,
                        "axis": str(df.get("axis") or "discourse"),
                        "axis_label": str(df.get("axis_label") or "Diễn ngôn AI"),
                        "severity": str(df.get("severity") or "MEDIUM"),
                        "title": str(df.get("title") or ""),
                        "detail": str(df.get("detail") or ""),
                        "rects": norm,
                    })
                    break

        return {
            "page_count": doc.page_count,
            "pages": pages_meta,
            "sentence_rects": sentence_rects,
            "spell_rects": spell_rects,
            "format_rects": format_rects,
            "discourse_rects": discourse_rects,
        }
    finally:
        doc.close()
