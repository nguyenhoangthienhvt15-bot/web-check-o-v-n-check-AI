"""
SYNAPES 5-DIMENSION ACADEMIC EVALUATION ENGINE v4.3
---------------------------------------------------
Hệ thống đánh giá định lượng toàn diện chất lượng tài liệu học thuật trên thang 100 điểm:
1. Nguyên bản & Liêm chính Nguồn (30đ)
2. Độ tin cậy Văn phong & Dấu ấn Tác giả (20đ)
3. Chiều sâu Khoa học & Dẫn chứng Thực nghiệm (20đ)
4. Ngôn ngữ, Chính tả & Ngữ pháp VI–EN (15đ)
5. Quy chuẩn Trình bày & Thể thức Học thuật (15đ)
Trả về điểm thành phần, xếp loại học thuật (A+..D), điểm mạnh/yếu định lượng và lộ trình chỉnh sửa ưu tiên (P1/P2/P3).
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional


_EMPIRICAL_RE = re.compile(
    r"(\b\d+(?:[.,]\d+)?\s*(?:%|ms|s\b|hz|khz|mb|gb|kb|kg|mg|ml|mm|cm|km|lần|mẫu|bệnh nhân)\b"
    r"|\b[pn]\s*[=<>≤≥]\s*0?\.\d+"
    r"|\[\d+(?:\s*[-–,]\s*\d+)*\]"
    r"|\([A-ZÀ-Ỹ][A-Za-zÀ-ỹ\-\s]+(?:et al\.|và cs\.)?,\s*(?:19|20)\d{2}\)"
    r"|\b(?:hình|bảng|figure|table)\s+\d+)",
    re.IGNORECASE,
)


class AcademicEvaluationEngine:
    """Bộ đánh giá học thuật đa tiêu chí minh bạch v4.4."""

    def evaluate_document(
        self,
        text: str,
        sentences: List[Dict[str, Any]],
        ai_result: Dict[str, Any],
        plag_audit: Dict[str, Any],
        citation_audit: Dict[str, Any],
        sources_audit: Dict[str, Any],
        spell_audit: Dict[str, Any],
        formatting_audit: Dict[str, Any],
        discourse_audit: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        total_words = max(1, len((text or "").split()))
        content_sents = [s for s in (sentences or []) if not s.get("is_header")]
        n_sents = max(1, len(content_sents))

        # ------------------------------------------------------------------
        # TRỤC 1: NGUYÊN BẢN & LIÊM CHÍNH NGUỒN (30 ĐIỂM)
        # ------------------------------------------------------------------
        net_sim = float((plag_audit or {}).get("net_similarity_percentage") or 0.0)
        highest_src = float(((plag_audit or {}).get("highest_single_source") or {}).get("similarity") or 0.0)
        hallucinated_cnt = int((citation_audit or {}).get("hallucinated_citations_count") or 0)
        cmr = (citation_audit or {}).get("citation_matching_ratio")
        unverified_cnt = int(((sources_audit or {}).get("summary") or {}).get("unverified_count") or 0)

        d1_pen = (
            min(20.0, net_sim * 0.62)
            + max(0.0, highest_src - 8.0) * 0.45
            + min(8.0, hallucinated_cnt * 3.5)
            + (max(0.0, (100.0 - float(cmr)) * 0.07) if cmr is not None else 0.0)
            + min(4.0, unverified_cnt * 1.5)
        )
        score_orig = round(max(0.0, min(30.0, 30.0 - d1_pen)), 1)

        # ------------------------------------------------------------------
        # TRỤC 2: ĐỘ TIN CẬY VĂN PHONG & DẤU ẤN TÁC GIẢ (20 ĐIỂM)
        # ------------------------------------------------------------------
        ai_pct = float((ai_result or {}).get("ai_percentage") or 0.0)
        ppl = float((ai_result or {}).get("perplexity") or 65.0)
        burst = float((ai_result or {}).get("burstiness") or 0.50)

        ai_pen = ai_pct * 0.17
        ppl_pen = max(0.0, (55.0 - ppl) * 0.14) if ppl < 55.0 else 0.0
        burst_pen = max(0.0, (0.42 - burst) * 14.0) if burst < 0.42 else 0.0
        disc_score = float((discourse_audit or {}).get("discourse_ai_score") or 0.0)
        disc_pen = min(3.0, max(0.0, (disc_score - 40.0) * 0.06)) if disc_score > 40.0 else 0.0
        score_auth = round(max(0.0, min(20.0, 20.0 - ai_pen - ppl_pen - burst_pen - disc_pen)), 1)

        # ------------------------------------------------------------------
        # TRỤC 3: CHIỀU SÂU KHOA HỌC & DẪN CHỨNG THỰC NGHIỆM (20 ĐIỂM)
        # ------------------------------------------------------------------
        emp_hits = sum(1 for s in content_sents if _EMPIRICAL_RE.search(str(s.get("text") or "")))
        emp_ratio = emp_hits / n_sents
        cliche_cnt = int((ai_result or {}).get("cliche_count") or 0)
        sections_found = len(((formatting_audit or {}).get("layout_metrics") or {}).get("detected_sections") or [])

        # Mẫu ngắn (< 120 từ) đánh giá tỷ lệ dẫn chứng mềm hơn tránh phạt cực đoan
        base_rigor = 11.0 + min(6.5, emp_ratio * 22.0) + min(2.5, sections_found * 0.6)
        if total_words < 120:
            base_rigor = max(base_rigor, 14.0)
        rigor_pen = min(5.5, cliche_cnt * 1.4)
        score_rigor = round(max(3.0, min(20.0, base_rigor - rigor_pen)), 1)

        # ------------------------------------------------------------------
        # TRỤC 4: CHÍNH TẢ, NGỮ PHÁP & VĂN PHONG VI–EN (15 ĐIỂM)
        # ------------------------------------------------------------------
        spell_details = (spell_audit or {}).get("details") or []
        weighted_errs = 0.0
        for d in spell_details:
            sev = str(d.get("severity") or "MEDIUM").upper()
            if sev == "HIGH":
                weighted_errs += 1.5
            elif sev == "MEDIUM":
                weighted_errs += 1.0
            else:
                weighted_errs += 0.5
        err_rate_per_300w = weighted_errs / max(1.0, total_words / 300.0)
        score_lang = round(max(2.0, min(15.0, 15.0 - err_rate_per_300w * 1.35)), 1)

        # ------------------------------------------------------------------
        # TRỤC 5: QUY CHUẨN TRÌNH BÀY & THỂ THỨC HỌC THUẬT (15 ĐIỂM)
        # ------------------------------------------------------------------
        fmt_raw = float((formatting_audit or {}).get("formatting_score") or 85.0)
        score_pres = round(max(2.0, min(15.0, (fmt_raw / 100.0) * 15.0)), 1)

        # Tổng điểm & Xếp loại
        overall_score = round(min(100.0, score_orig + score_auth + score_rigor + score_lang + score_pres), 1)
        if overall_score >= 92.0:
            grade, grade_label = "A+", "Xuất sắc — Sẵn sàng nộp / phản biện"
        elif overall_score >= 85.0:
            grade, grade_label = "A", "Tốt — Chỉ cần tinh chỉnh nhỏ"
        elif overall_score >= 78.0:
            grade, grade_label = "B+", "Khá — Cần hoàn thiện một số lỗi"
        elif overall_score >= 70.0:
            grade, grade_label = "B", "Đạt yêu cầu — Cần biên tập bổ sung"
        elif overall_score >= 62.0:
            grade, grade_label = "C+", "Trung bình khá — Cần sửa nhiều điểm"
        elif overall_score >= 54.0:
            grade, grade_label = "C", "Cần đại tu trước khi nộp"
        else:
            grade, grade_label = "D", "Chưa đạt chuẩn — Rủi ro cao"

        def _dim_status(score: float, max_s: float) -> str:
            ratio = score / max_s if max_s > 0 else 0
            if ratio >= 0.85:
                return "Tốt"
            if ratio >= 0.65:
                return "Khá"
            return "Cần cải thiện"

        dimensions = [
            {
                "key": "originality",
                "name": "Nguyên bản & Nguồn trích dẫn",
                "score": score_orig,
                "max_score": 30,
                "pct": round(score_orig * 100.0 / 30.0, 1),
                "status": _dim_status(score_orig, 30),
                "evidence": f"Trùng lặp Net {net_sim}%, nguồn max {highest_src}%, cảnh báo trích dẫn/DOI: {hallucinated_cnt}.",
            },
            {
                "key": "authenticity",
                "name": "Độ tin cậy Văn phong (Stylometry)",
                "score": score_auth,
                "max_score": 20,
                "pct": round(score_auth * 100.0 / 20.0, 1),
                "status": _dim_status(score_auth, 20),
                "evidence": f"AI Risk {ai_pct}%, PPL {ppl}, Burstiness {burst}" + (f", Diễn ngôn AI {disc_score:.0f}/100." if discourse_audit else "."),
            },
            {
                "key": "rigor",
                "name": "Chiều sâu & Dẫn chứng Thực nghiệm",
                "score": score_rigor,
                "max_score": 20,
                "pct": round(score_rigor * 100.0 / 20.0, 1),
                "status": _dim_status(score_rigor, 20),
                "evidence": f"{emp_hits}/{n_sents} câu có neo số liệu/trích dẫn; sáo ngữ LLM: {cliche_cnt}.",
            },
            {
                "key": "language",
                "name": "Chính tả, Ngữ pháp & Thể thức câu",
                "score": score_lang,
                "max_score": 15,
                "pct": round(score_lang * 100.0 / 15.0, 1),
                "status": _dim_status(score_lang, 15),
                "evidence": f"Phát hiện {int((spell_audit or {}).get('total_errors') or 0)} lỗi (Chính tả: {(spell_audit or {}).get('spelling_count', 0)}, Dấu câu: {(spell_audit or {}).get('typography_count', 0)}).",
            },
            {
                "key": "presentation",
                "name": "Trình bày, Bố cục & Định dạng",
                "score": score_pres,
                "max_score": 15,
                "pct": round(score_pres * 100.0 / 15.0, 1),
                "status": _dim_status(score_pres, 15),
                "evidence": f"Điểm thể thức {fmt_raw}/100 ({int((formatting_audit or {}).get('total_issues') or 0)} lỗi trình bày).",
            },
        ]

        strengths: List[str] = []
        weaknesses: List[str] = []
        action_plan: List[Dict[str, str]] = []

        if net_sim < 15.0 and hallucinated_cnt == 0:
            strengths.append(f"Tính nguyên bản tốt (trùng lặp hiệu chỉnh Net chỉ {net_sim}%, không phát hiện DOI giả).")
        if ai_pct < 20.0 and burst >= 0.48:
            strengths.append(f"Nhịp câu tự nhiên (AI Risk {ai_pct}%, Burstiness {burst}).")
        if int((spell_audit or {}).get("total_errors") or 0) == 0:
            strengths.append("Chính tả & dấu câu chuẩn mực, chưa ghi nhận lỗi sai lệch.")
        if int((formatting_audit or {}).get("total_issues") or 0) == 0:
            strengths.append("Định dạng trình bày đồng bộ về phông chữ, đề mục và tham chiếu.")
        if emp_ratio >= 0.25:
            strengths.append(f"Mật độ dẫn chứng định lượng/trích dẫn khá tốt ({emp_hits}/{n_sents} câu).")
        if not strengths:
            strengths.append("Đã hoàn tất kiểm định đa tầng làm cơ sở rà soát từng hạng mục.")

        if hallucinated_cnt > 0:
            weaknesses.append(f"Có {hallucinated_cnt} trích dẫn/mã DOI cần kiểm chứng hoặc không khớp CrossRef.")
            action_plan.append({
                "priority": "P1",
                "category": "Liêm chính Trích dẫn",
                "action": f"Kiểm tra lại {hallucinated_cnt} mã DOI / mục [n] bị cảnh báo chưa khớp với Danh mục Tài liệu tham khảo.",
                "impact": "Tránh lỗi trích dẫn ảo khi hội đồng thẩm định đối soát.",
            })
        if net_sim >= 18.0:
            weaknesses.append(f"Tỷ lệ trùng lặp hiệu chỉnh ({net_sim}%) vượt ngưỡng an toàn học thuật.")
            action_plan.append({
                "priority": "P1",
                "category": "Nguyên bản",
                "action": "Diễn đạt lại các đoạn trùng lặp từ vựng hoặc bổ sung ngoặc kép + trích dẫn nguồn gốc rõ ràng.",
                "impact": f"Giảm Net Similarity xuống dưới 15%.",
            })
        if ai_pct >= 25.0:
            weaknesses.append(f"Dấu hiệu văn phong AI chiếm {ai_pct}% (sáo ngữ tổng hợp: {cliche_cnt} cụm).")
            action_plan.append({
                "priority": "P1",
                "category": "Văn phong",
                "action": "Biên tập lại các câu bị gắn cờ đỏ/cam bằng dẫn chứng số liệu thực nghiệm cụ thể của nhóm tác giả.",
                "impact": "Tăng tính xác thực và độ biến thiên nhịp câu.",
            })
        if disc_score >= 55.0:
            weaknesses.append(f"Diễn ngôn toàn bài mang đậm khuôn mẫu AI ({disc_score:.0f}/100 — quán ngữ, cấu trúc hoặc lập luận rập khuôn).")
            action_plan.append({
                "priority": "P1",
                "category": "Diễn ngôn AI",
                "action": "Loại bỏ các khung liệt kê/Markdown khuôn mẫu và thay thế quán ngữ rào đón bằng dẫn chứng định lượng cụ thể.",
                "impact": "Giảm rủi ro diễn ngôn AI và nâng độ tin cậy tác giả.",
            })
        total_sp = int((spell_audit or {}).get("total_errors") or 0)
        if total_sp > 0:
            weaknesses.append(f"Tồn tại {total_sp} lỗi chính tả, ngữ pháp hoặc khoảng trắng dấu câu (VI/EN).")
            action_plan.append({
                "priority": "P2",
                "category": "Chính tả & Ngữ pháp",
                "action": f"Sửa toàn bộ {total_sp} lỗi được gạch chân gợn sóng đỏ và ghi chú bên lề tài liệu.",
                "impact": "Cải thiện độ chỉn chu ngôn ngữ học thuật.",
            })
        total_fmt = int((formatting_audit or {}).get("total_issues") or 0)
        if total_fmt > 0:
            weaknesses.append(f"Phát hiện {total_fmt} vấn đề trình bày/thể thức (đề mục, phông chữ, tham chiếu hoặc bố cục).")
            action_plan.append({
                "priority": "P2" if (formatting_audit or {}).get("high_count", 0) > 0 else "P3",
                "category": "Trình bày & Thể thức",
                "action": f"Khắc phục {total_fmt} cảnh báo trình bày (đồng bộ phông chữ, số thứ tự mục/Hình/Bảng, tách đoạn dài).",
                "impact": "Đạt chuẩn chế bản khóa luận / bài báo khoa học.",
            })
        if emp_hits == 0 and total_words >= 80:
            weaknesses.append("Thiếu số liệu đo lường định lượng (%, p-value, cỡ mẫu) hoặc trích dẫn minh chứng.")
            action_plan.append({
                "priority": "P3",
                "category": "Minh chứng Khoa học",
                "action": "Bổ sung số liệu thực nghiệm, bảng so sánh hoặc trích dẫn [n] cho các nhận định trọng tâm.",
                "impact": "Nâng điểm trục Chiều sâu & Dẫn chứng thực nghiệm.",
            })

        exec_summary = (
            f"Tổng điểm chất lượng học thuật: {overall_score}/100 (Xếp loại {grade} — {grade_label}). "
            f"Ghi nhận {total_sp} lỗi ngôn ngữ/chính tả và {total_fmt} lỗi trình bày cần lưu ý."
        )

        return {
            "overall_score": overall_score,
            "grade": grade,
            "grade_label": grade_label,
            "executive_summary": exec_summary,
            "dimensions": dimensions,
            "strengths": strengths[:4],
            "weaknesses": weaknesses[:5],
            "action_plan": action_plan[:6],
        }


academic_evaluator = AcademicEvaluationEngine()
