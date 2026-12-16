from __future__ import annotations

import io
import os
import re
import shutil
import tempfile
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

import segno
import typst

VN_TZ = timezone(timedelta(hours=7))

_LOGO_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "static", "img", "synapes-logo.jpg"
)


def _typ_str(val: Any, max_len: int = 1200) -> str:
    """Chuyển giá trị bất kỳ sang Typst string literal code-mode an toàn 100%."""
    s = "" if val is None else str(val)
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) > max_len:
        s = s[: max_len - 3] + "..."
    s = s.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{s}"'


def _typ_cell(val: Any, max_len: int = 1200) -> str:
    """Bọc Typst string literal trong [#"..."] để các ký tự $, #, _, @ không bao giờ bị parse thành markup."""
    return f"[#{_typ_str(val, max_len=max_len)}]"


def _generate_qr_svg_bytes(url: str) -> bytes:
    qr = segno.make(url or "https://synapeseducheck.onrender.com/verify", error="m")
    buf = io.BytesIO()
    qr.save(buf, kind="svg", xmldecl=False, scale=3, border=1, dark="#111827", light="#ffffff")
    return buf.getvalue()


def _base_typst_preamble(title: str, doc_code: str, date_vn: str, has_logo: bool) -> str:
    logo_block = (
        '#box(width: 30pt, height: 30pt, stroke: 0.5pt + rgb("#cbd5e1"), radius: 3pt, inset: 2pt)[#image("logo.jpg", width: 26pt)]'
        if has_logo
        else '#box(width: 30pt, height: 30pt, fill: rgb("#18181b"), radius: 4pt)[#align(center + horizon)[#text(fill: white, weight: "bold", size: 12pt)[#"S"]]]'
    )
    return f"""
#set page(
  paper: "a4",
  margin: (top: 16mm, bottom: 16mm, left: 16mm, right: 16mm),
  footer: context [
    #set text(size: 7.5pt, fill: rgb("#64748b"))
    #line(length: 100%, stroke: 0.4pt + rgb("#e2e8f0"))
    #v(3pt)
    #grid(
      columns: (1fr, auto),
      align: (left, right),
      [#text("SYNAPES AUDIT v4.0 — Hệ thống Phân tích Tính toàn vẹn Học thuật Tự động")],
      [Trang #counter(page).display("1 / 1", both: true)]
    )
  ]
)
#set text(font: ("Times New Roman", "Liberation Serif", "DejaVu Serif"), size: 9.5pt, fill: rgb("#0f172a"))
#set par(leading: 0.62em, justify: true)

#grid(
  columns: (auto, 1fr, auto),
  gutter: 10pt,
  align: (left + horizon, left + horizon, right + horizon),
  [{logo_block}],
  [
    #text(size: 8.5pt, weight: "bold", fill: rgb("#1e3a8a"))[#"SYNAPES AUDIT — PHÂN TÍCH HỌC THUẬT TỰ ĐỘNG"] #linebreak()
    #text(size: 8pt, fill: rgb("#475569"))[#("Mã hồ sơ: " + {_typ_str(doc_code)})]
  ],
  [
    #text(size: 8.5pt, style: "italic", fill: rgb("#334155"))[#{_typ_str("Ngày xuất: " + date_vn)}]
  ]
)
#v(6pt)
#line(length: 100%, stroke: 1.2pt + rgb("#18181b"))
#v(8pt)
#align(center)[
  #text(size: 13pt, weight: "bold")[#{_typ_str(title)}]
]
#v(8pt)
"""


def _safe_dict(val: Any) -> Dict[str, Any]:
    return val if isinstance(val, dict) else {}


def _safe_list(val: Any) -> List[Any]:
    return val if isinstance(val, list) else []


def _build_main_typst(data: Dict[str, Any], has_logo: bool, has_qr: bool) -> str:
    data = _safe_dict(data)
    cert_id = str(data.get("cert_id") or "SYN-2026/BB-GDHT-0000")
    filename = str(data.get("filename") or "Tài liệu học thuật")
    doc_hash = str(data.get("doc_hash") or "--")
    date_vn = str(data.get("report_date_vn") or datetime.now(VN_TZ).strftime("ngày %d tháng %m năm %Y"))
    report_dt = str(data.get("report_datetime") or datetime.now(VN_TZ).strftime("%H:%M:%S %d/%m/%Y"))

    total_words = int(data.get("total_words") or 0)
    total_sents = int(data.get("total_sentences") or 0)
    total_chars = int(data.get("total_characters") or 0)

    ai_det = _safe_dict(data.get("ai_detection"))
    plag = _safe_dict(data.get("plagiarism"))
    cit = _safe_dict(data.get("citation_integrity"))
    spell = _safe_dict(data.get("spell_grammar_audit"))

    net_sim = plag.get("net_similarity_percentage", 0.0)
    raw_sim = plag.get("raw_similarity_percentage", 0.0)
    highest_src = (plag.get("highest_single_source") or {}).get("similarity", 0.0)
    lms = plag.get("longest_matching_sequence", 0)
    quotes_ex = plag.get("quotes_excluded_count", 0)
    plag_verdict = plag.get("verdict", "")

    ai_pct = ai_det.get("ai_percentage", 0.0)
    ppl = ai_det.get("perplexity", "--")
    burst = ai_det.get("burstiness", "--")
    yule_k = ai_det.get("yule_k", "--")
    ci_l = ai_det.get("ci_95_low", 0.0)
    ci_h = ai_det.get("ci_95_high", 0.0)
    rel_lvl = ai_det.get("reliability_level", "--")
    ai_verdict = ai_det.get("academic_verdict", "")
    style_profile = (ai_det.get("model_attribution") or {}).get("primary_model", "Văn phong Tác giả Tự nhiên")
    consistency = ai_det.get("stylometric_consistency", "")

    cmr = cit.get("citation_matching_ratio")
    cmr_str = f"{cmr}%" if cmr is not None else "Không có trích dẫn hình thức"
    cit_verdict = cit.get("verdict", "")
    spell_summary = spell.get("summary_label", "")

    sec_names = ai_det.get("actual_sections") or []
    sec_scores = ai_det.get("section_distribution") or []
    sec_rows = []
    for idx, sname in enumerate(sec_names):
        sc = sec_scores[idx] if idx < len(sec_scores) else 0.0
        sec_rows.append(f"{_typ_cell(str(idx + 1))}, {_typ_cell(sname)}, {_typ_cell(f'{sc}%')},")
    if not sec_rows:
        sec_rows.append(f'{_typ_cell("1")}, {_typ_cell("Toàn văn tài liệu")}, {_typ_cell(f"{ai_pct}%")},')

    sentences: List[Dict[str, Any]] = [s for s in (data.get("sentences") or []) if not s.get("is_header")]
    flagged = [
        s for s in sentences
        if s.get("risk_level") in ("high_ai", "medium_ai", "plagiarism", "semantic_paraphrase", "rebutted")
    ]
    sample_rows = (flagged if flagged else sentences)[:60]
    sent_rows = []
    for s in sample_rows:
        sid = s.get("id", "")
        r_lvl = s.get("risk_level", "human")
        badge_label = {
            "high_ai": "Nghi vấn AI cao",
            "medium_ai": "Nghi vấn AI vừa",
            "plagiarism": "Trùng lặp từ vựng",
            "semantic_paraphrase": "Paraphrase ngữ nghĩa",
            "rebutted": "Đã có giải trình",
            "human": "Tự nhiên",
        }.get(r_lvl, r_lvl)
        conf = f"{s.get('ai_confidence', 0)}%"
        diag = "; ".join((s.get("diagnostics") or [])[:2])
        if s.get("is_rebutted"):
            diag = f"[Giải trình tác giả: {s.get('rebuttal_reason', '')}] {s.get('rebuttal_notes', '')}"
        sent_rows.append(
            f"{_typ_cell(f'#{sid}')}, {_typ_cell(s.get('text', ''), 280)}, {_typ_cell(f'{badge_label} ({conf})')}, {_typ_cell(diag, 220)},"
        )
    if not sent_rows:
        sent_rows.append(f'{_typ_cell("--")}, {_typ_cell("Không phát hiện câu nghi vấn.")}, {_typ_cell("An toàn")}, {_typ_cell("--")},')

    qr_panel = (
        '#image("qr.svg", width: 54pt)'
        if has_qr
        else '#box(width: 54pt, height: 54pt, stroke: 0.5pt)[#align(center + horizon)[#"QR"]]'
    )

    eval_data = _safe_dict(data.get("academic_evaluation"))
    fmt_data = _safe_dict(data.get("formatting_audit"))
    dims = [d for d in _safe_list(eval_data.get("dimensions")) if isinstance(d, dict)]
    dim_rows = []
    for idx, dm in enumerate(dims):
        score_pair = f"{dm.get('score', 0)}/{dm.get('max_score', 0)}"
        dim_rows.append(
            f"{_typ_cell(str(idx + 1))}, {_typ_cell(dm.get('name', ''))}, "
            f"{_typ_cell(score_pair)}, "
            f"{_typ_cell(dm.get('status', '--'))}, {_typ_cell(dm.get('evidence', ''), 160)},"
        )
    if not dim_rows:
        dim_rows.append(
            f'{_typ_cell("--")}, {_typ_cell("Tổng quan đánh giá")}, {_typ_cell("--")}, '
            f'{_typ_cell("--")}, {_typ_cell("Chưa có dữ liệu rubrics chi tiết.")},'
        )
    fmt_issues = [x for x in _safe_list(fmt_data.get("issues"))[:15] if isinstance(x, dict)]
    fmt_rows = [
        f"{_typ_cell(str(i + 1))}, {_typ_cell(x.get('category', ''))}, "
        f"{_typ_cell(x.get('title', ''), 150)}, {_typ_cell(x.get('recommendation', ''), 180)},"
        for i, x in enumerate(fmt_issues)
    ]
    if not fmt_rows:
        fmt_rows.append(
            f'{_typ_cell("--")}, {_typ_cell("Thể thức")}, {_typ_cell("Không ghi nhận lỗi trình bày lớn")}, '
            f'{_typ_cell("Giữ nguyên định dạng hiện tại.")},'
        )
    overall_sc = eval_data.get("overall_score", "--")
    grade_str = eval_data.get("grade", "--")
    grade_lbl = eval_data.get("grade_label", "Đánh giá định lượng đa trục")
    fmt_sc = fmt_data.get("formatting_score", "--")

    disc_data = _safe_dict(ai_det.get("discourse"))
    disc_axes = _safe_dict(disc_data.get("axes"))
    disc_labels = _safe_dict(disc_data.get("axis_labels"))
    disc_sc = disc_data.get("discourse_ai_score", 0.0)
    disc_verdict = disc_data.get("verdict", "Phân tích diễn ngôn chuẩn")
    disc_order = [
        ("lexicon", "Từ vựng & Quán ngữ AI"),
        ("structure", "Cấu trúc trình bày khuôn mẫu"),
        ("argument", "Lập luận thiếu dẫn chứng"),
        ("presentation", "Trình bày Markdown / Listicle"),
        ("rhythm", "Nhịp điệu đồng nhất"),
        ("cohesion", "Liên kết đoạn rập khuôn"),
    ]
    disc_rows = []
    for idx, (ak, default_lbl) in enumerate(disc_order):
        aval = float(disc_axes.get(ak, 0.0) or 0.0)
        albl = disc_labels.get(ak, default_lbl)
        lvl_txt = "Rủi ro cao" if aval >= 55 else ("Trung bình" if aval >= 30 else "Tự nhiên")
        disc_rows.append(
            f"{_typ_cell(str(idx + 1))}, {_typ_cell(albl)}, {_typ_cell(f'{aval:.1f}/100')}, {_typ_cell(lvl_txt)},"
        )

    preamble = _base_typst_preamble("BÁO CÁO PHÂN TÍCH TÍNH TOÀN VẸN HỌC THUẬT", cert_id, date_vn, has_logo)
    meth = ai_det.get("methodology", "SYNAPES Multi-Signal Forensic Stylometry v4.0")
    return preamble + f"""
#text(size: 8pt, style: "italic", fill: rgb("#475569"))[#("Phương pháp luận: " + {_typ_str(meth)})]
#v(6pt)

#text(size: 10pt, weight: "bold")[#"I. THÔNG TIN TÀI LIỆU & TỔNG QUAN HAI TRỤC ĐỘC LẬP"]
#v(4pt)
#table(
  columns: (28%, 72%),
  stroke: 0.4pt + rgb("#cbd5e1"),
  inset: 5pt,
  fill: (x, y) => if x == 0 {{ rgb("#f8fafc") }} else {{ white }},
  [*Tên tài liệu*], {_typ_cell(filename)},
  [*Quy mô & Thời điểm*], {_typ_cell(f"{total_words} từ • {total_sents} câu • {total_chars} ký tự • {report_dt}")},
  [*Mã băm SHA-256*], [#text(size: 7.5pt, font: ("Liberation Mono", "DejaVu Sans Mono"))[#{_typ_str(doc_hash)}]],
  [*Trục 1 — Trùng lặp (Similarity)*], {_typ_cell(f"Hiệu chỉnh (Net): {net_sim}% | Thô (Raw): {raw_sim}% | Đơn nguồn max: {highest_src}% | LMS: {lms} từ | Ngoặc kép loại trừ: {quotes_ex}")},
  [*Kết luận Trùng lặp*], {_typ_cell(plag_verdict)},
  [*Trục 2 — Văn phong & AI Risk*], {_typ_cell(f"Chỉ số AI Risk: {ai_pct}% | Wilson 95% CI: [{ci_l}% – {ci_h}%] | Độ tin cậy: {rel_lvl}")},
  [*Chỉ số Ngôn ngữ (Stylometry)*], {_typ_cell(f"PPL: {ppl} | Burstiness: {burst} | Yule's K: {yule_k} | Hồ sơ: {style_profile}")},
  [*Kết luận Văn phong*], {_typ_cell(f"{ai_verdict} — {consistency}")},
  [*Liêm chính Trích dẫn & Chính tả*], {_typ_cell(f"Khớp trích dẫn: {cmr_str} ({cit_verdict}) | Chính tả: {spell_summary}")},
)

#v(8pt)
#text(size: 10pt, weight: "bold")[#"II. PHÂN BỔ CHỈ SỐ THEO PHÂN ĐOẠN TÀI LIỆU"]
#v(4pt)
#table(
  columns: (8%, 72%, 20%),
  stroke: 0.4pt + rgb("#cbd5e1"),
  inset: 5pt,
  fill: (_, y) => if y == 0 {{ rgb("#f1f5f9") }} else {{ white }},
  [*STT*], [*Phân đoạn / Đề mục*], [*Tỷ lệ nghi vấn*],
  {chr(10).join(sec_rows)}
)

#v(8pt)
#text(size: 10pt, weight: "bold")[#{_typ_str(f"III. CHI TIẾT CÁC CÂU ĐƯỢC GẮN CỜ ({len(sample_rows)} câu tiêu biểu)")}]
#v(4pt)
#table(
  columns: (7%, 45%, 18%, 30%),
  stroke: 0.4pt + rgb("#cbd5e1"),
  inset: 4.5pt,
  fill: (_, y) => if y == 0 {{ rgb("#f1f5f9") }} else {{ white }},
  [*Câu*], [*Nội dung trích đoạn*], [*Phân loại*], [*Chẩn đoán / Giải trình*],
  {chr(10).join(sent_rows)}
)

#v(8pt)
#text(size: 10pt, weight: "bold")[#{_typ_str(f"IV. ĐÁNH GIÁ CHẤT LƯỢNG 5 TRỤC ({overall_sc}/100 • Hạng {grade_str}) & TRÌNH BÀY ({fmt_sc}/100)")}]
#v(3pt)
#text(size: 8.5pt, style: "italic", fill: rgb("#334155"))[#{_typ_str(grade_lbl)}]
#v(4pt)
#table(
  columns: (6%, 28%, 12%, 14%, 40%),
  stroke: 0.4pt + rgb("#cbd5e1"),
  inset: 4.5pt,
  fill: (_, y) => if y == 0 {{ rgb("#f1f5f9") }} else {{ white }},
  [*TT*], [*Trục đánh giá*], [*Điểm*], [*Mức độ*], [*Minh chứng định lượng*],
  {chr(10).join(dim_rows)}
)
#v(6pt)
#text(size: 9pt, weight: "bold")[#"Các vấn đề Trình bày & Thể thức cần khắc phục:"]
#v(3pt)
#table(
  columns: (6%, 20%, 34%, 40%),
  stroke: 0.4pt + rgb("#cbd5e1"),
  inset: 4.5pt,
  fill: (_, y) => if y == 0 {{ rgb("#f1f5f9") }} else {{ white }},
  [*STT*], [*Hạng mục*], [*Vấn đề ghi nhận*], [*Khuyến nghị sửa*],
  {chr(10).join(fmt_rows)}
)

#v(8pt)
#text(size: 10pt, weight: "bold")[#{_typ_str(f"V. DẤU HIỆU AI THEO DIỄN NGÔN TOÀN BÀI ({disc_sc}/100)")}]
#v(3pt)
#text(size: 8.5pt, style: "italic", fill: rgb("#334155"))[#{_typ_str(disc_verdict)}]
#v(4pt)
#table(
  columns: (8%, 46%, 18%, 28%),
  stroke: 0.4pt + rgb("#cbd5e1"),
  inset: 4.5pt,
  fill: (_, y) => if y == 0 {{ rgb("#f1f5f9") }} else {{ white }},
  [*TT*], [*Trục phân tích diễn ngôn*], [*Chỉ số*], [*Đánh giá*],
  {chr(10).join(disc_rows)}
)

#v(10pt)
#block(
  stroke: 0.6pt + rgb("#cbd5e1"),
  fill: rgb("#f8fafc"),
  radius: 4pt,
  inset: 8pt,
  breakable: false,
)[
  #grid(
    columns: (auto, 1fr),
    gutter: 12pt,
    align: (center + horizon, left + horizon),
    [{qr_panel}],
    [
      #text(size: 9pt, weight: "bold")[#"XÁC THỰC TOÀN VẸN DỮ LIỆU SỐ HÓA (HMAC-SHA256)"] #linebreak()
      #text(size: 8pt)[#("Mã tra cứu chứng thư: " + {_typ_str(cert_id)})] #linebreak()
      #text(size: 7.5pt, fill: rgb("#475569"))[#"Quét mã QR hoặc truy cập cổng /verify để kiểm tra chữ ký điện tử và đối chiếu tính nguyên bản của báo cáo tự động."]
      #v(2pt)
      #text(size: 7.2pt, style: "italic", fill: rgb("#64748b"))[#"* Miễn trừ trách nhiệm: Kết quả phân tích định lượng bằng thuật toán chỉ mang tính chất tham khảo kỹ thuật hỗ trợ kiểm tra học thuật, không thay thế quyết định đánh giá của cơ sở đào tạo."]
    ]
  )
]
"""


def _build_spelling_typst(data: Dict[str, Any], has_logo: bool) -> str:
    data = _safe_dict(data)
    cert_id = str(data.get("cert_id") or "SYN-2026/SP-0000")
    filename = str(data.get("filename") or "Tài liệu học thuật")
    date_vn = str(data.get("report_date_vn") or datetime.now(VN_TZ).strftime("ngày %d tháng %m năm %Y"))
    spell = _safe_dict(data.get("spell_grammar_audit"))
    details = [d for d in _safe_list(spell.get("details"))[:120] if isinstance(d, dict)]

    rows = []
    for idx, d in enumerate(details):
        rows.append(
            f"{_typ_cell(str(idx + 1))}, {_typ_cell(d.get('lang_label', 'VI/EN'))}, "
            f"{_typ_cell(d.get('error_text', ''), 120)}, {_typ_cell(d.get('suggestion', ''), 120)}, "
            f"{_typ_cell(d.get('rule', ''), 200)},"
        )
    if not rows:
        rows.append(
            f'{_typ_cell("1")}, {_typ_cell("--")}, {_typ_cell("Không phát hiện lỗi")}, {_typ_cell("Đạt chuẩn")}, '
            f'{_typ_cell("Không ghi nhận sai lệch chính tả hoặc ngữ pháp theo từ điển đối soát.")},'
        )

    summary_line = (
        f"Tài liệu: {filename} • Tổng số điểm phát hiện: {spell.get('total_errors', len(details))} "
        f"(Tiếng Việt: {spell.get('vi_errors_count', 0)}, Tiếng Anh: {spell.get('en_errors_count', 0)})"
    )
    fmt_data = _safe_dict(data.get("formatting_audit"))
    fmt_issues = [x for x in _safe_list(fmt_data.get("issues"))[:30] if isinstance(x, dict)]
    fmt_rows = [
        f"{_typ_cell(str(idx + 1))}, {_typ_cell(x.get('category', ''))}, "
        f"{_typ_cell(x.get('title', ''), 160)}, {_typ_cell(x.get('recommendation', ''), 200)},"
        for idx, x in enumerate(fmt_issues)
    ]
    if not fmt_rows:
        fmt_rows.append(
            f'{_typ_cell("--")}, {_typ_cell("Thể thức")}, {_typ_cell("Đạt chuẩn trình bày")}, '
            f'{_typ_cell("Không phát hiện lỗi bố cục, phông chữ hay đánh số.")},'
        )
    preamble = _base_typst_preamble("BÁO CÁO RÀ SOÁT CHÍNH TẢ, NGỮ PHÁP & TRÌNH BÀY", cert_id, date_vn, has_logo)
    return preamble + f"""
#text(size: 9pt, weight: "bold")[#{_typ_str(summary_line)}]
#v(6pt)
#table(
  columns: (6%, 12%, 20%, 22%, 40%),
  stroke: 0.4pt + rgb("#cbd5e1"),
  inset: 4.5pt,
  fill: (_, y) => if y == 0 {{ rgb("#f1f5f9") }} else {{ white }},
  [*STT*], [*Ngôn ngữ*], [*Từ / Cụm gốc*], [*Gợi ý chuẩn*], [*Giải thích quy tắc*],
  {chr(10).join(rows)}
)
#v(8pt)
#text(size: 9.5pt, weight: "bold")[#{_typ_str(f"II. RÀ SOÁT TRÌNH BÀY & THỂ THỨC TÀI LIỆU (Điểm: {fmt_data.get('formatting_score', '--')}/100)")}]
#v(4pt)
#table(
  columns: (6%, 20%, 34%, 40%),
  stroke: 0.4pt + rgb("#cbd5e1"),
  inset: 4.5pt,
  fill: (_, y) => if y == 0 {{ rgb("#f1f5f9") }} else {{ white }},
  [*STT*], [*Hạng mục*], [*Lỗi ghi nhận*], [*Khuyến nghị khắc phục*],
  {chr(10).join(fmt_rows)}
)
#v(8pt)
#text(size: 7.5pt, style: "italic", fill: rgb("#64748b"))[#"Báo cáo tạo tự động bởi SYNAPES AUDIT v4.3 (Chính tả VI/EN + Kiểm toán Trình bày)."]
"""


def _build_sources_typst(data: Dict[str, Any], report_type: str, has_logo: bool) -> str:
    data = _safe_dict(data)
    cert_id = str(data.get("cert_id") or "SYN-2026/SRC-0000")
    filename = str(data.get("filename") or "Tài liệu học thuật")
    date_vn = str(data.get("report_date_vn") or datetime.now(VN_TZ).strftime("ngày %d tháng %m năm %Y"))
    src = _safe_dict(data.get("sources_verification"))

    if report_type == "sources_type1":
        title = "BÁO CÁO NGUỒN & TRÍCH DẪN CẦN KIỂM CHỨNG THỰC TẾ"
        items = [it for it in _safe_list(src.get("type1_unverified"))[:60] if isinstance(it, dict)]
        rows = [
            f"{_typ_cell(str(i + 1))}, {_typ_cell(it.get('claim_text', ''), 180)}, {_typ_cell(it.get('source_title', ''), 140)}, {_typ_cell(it.get('risk_analysis', ''), 180)},"
            for i, it in enumerate(items)
        ]
        if not rows:
            rows.append(
                f'{_typ_cell("--")}, {_typ_cell("Không phát hiện liên kết mạng xã hội/diễn đàn hoặc trích dẫn thiếu khớp trong tài liệu.")}, '
                f'{_typ_cell("An toàn")}, {_typ_cell("Không có cảnh báo nguồn rủi ro.")},'
            )
        headers = "[*STT*], [*Ngữ cảnh / Trích dẫn*], [*Nguồn phát hiện*], [*Phân tích rủi ro*],"
        cols = "(6%, 34%, 28%, 32%)"
    elif report_type == "sources_type2":
        title = "BÁO CÁO DOI ĐÃ XÁC THỰC & TÀI LIỆU BÌNH DUYỆT LIÊN QUAN"
        items = src.get("type2_academic") or []
        rows = []
        for i, it in enumerate(items[:60]):
            meta_txt = f"{it.get('authors', '')} ({it.get('journal', '')}, {it.get('year', '')})"
            rows.append(
                f"{_typ_cell(str(i + 1))}, {_typ_cell(it.get('paper_title', ''), 160)}, "
                f"{_typ_cell(meta_txt, 140)}, {_typ_cell(it.get('doi', ''), 90)},"
            )
        if not rows:
            rows.append(f'{_typ_cell("--")}, {_typ_cell("Chưa ghi nhận mã DOI hợp lệ trong tài liệu.")}, {_typ_cell("--")}, {_typ_cell("--")},')
        headers = "[*STT*], [*Công trình khoa học*], [*Tác giả / Tạp chí*], [*Mã DOI*],"
        cols = "(6%, 40%, 34%, 20%)"
    else:
        title = "MA TRẬN TỔNG HỢP THẨM TRA NGUỒN & TRÍCH DẪN"
        items = src.get("type3_comprehensive") or []
        rows = [
            f"{_typ_cell(str(i + 1))}, {_typ_cell(it.get('type_name', ''), 100)}, {_typ_cell(it.get('source_name', ''), 170)}, {_typ_cell(it.get('status', ''), 80)},"
            for i, it in enumerate(items[:60])
        ]
        if not rows:
            rows.append(f'{_typ_cell("--")}, {_typ_cell("--")}, {_typ_cell("Chưa có dữ liệu nguồn trích dẫn")}, {_typ_cell("--")},')
        headers = "[*STT*], [*Phân loại*], [*Nguồn / Công trình*], [*Trạng thái*],"
        cols = "(6%, 24%, 50%, 20%)"

    preamble = _base_typst_preamble(title, cert_id, date_vn, has_logo)
    return preamble + f"""
#text(size: 9pt, weight: "bold")[#("Tài liệu: " + {_typ_str(filename)})]
#v(6pt)
#table(
  columns: {cols},
  stroke: 0.4pt + rgb("#cbd5e1"),
  inset: 4.5pt,
  fill: (_, y) => if y == 0 {{ rgb("#f1f5f9") }} else {{ white }},
  {headers}
  {chr(10).join(rows)}
)
#v(8pt)
#text(size: 7.5pt, style: "italic", fill: rgb("#64748b"))[#"Báo cáo tạo tự động bởi SYNAPES AUDIT v4.0 (Xác thực DOI qua CrossRef & OpenAlex)."]
"""


def compile_vector_pdf(report_type: str, audit_data: Dict[str, Any], base_url: str = "") -> bytes:
    """Biên dịch báo cáo A4 Vector PDF sắc nét bằng Typst (100% có thể bôi đen chữ)."""
    safe_data = _safe_dict(audit_data)
    with tempfile.TemporaryDirectory() as tmpdir:
        has_logo = False
        if os.path.exists(_LOGO_PATH):
            shutil.copy2(_LOGO_PATH, os.path.join(tmpdir, "logo.jpg"))
            has_logo = True

        ver_url = (_safe_dict(safe_data.get("verification")).get("verification_url")) or "/verify"
        full_ver_url = f"{base_url.rstrip('/')}{ver_url}" if base_url and str(ver_url).startswith("/") else str(ver_url)

        if report_type == "main":
            svg_bytes = _generate_qr_svg_bytes(full_ver_url)
            with open(os.path.join(tmpdir, "qr.svg"), "wb") as f:
                f.write(svg_bytes)
            typ_src = _build_main_typst(safe_data, has_logo=has_logo, has_qr=True)
        elif report_type == "spelling":
            typ_src = _build_spelling_typst(safe_data, has_logo=has_logo)
        elif report_type in ("sources_type1", "sources_type2", "sources_type3"):
            typ_src = _build_sources_typst(safe_data, report_type, has_logo=has_logo)
        else:
            raise ValueError("Loại báo cáo PDF không hợp lệ.")

        typ_file = os.path.join(tmpdir, "report.typ")
        with open(typ_file, "w", encoding="utf-8") as f:
            f.write(typ_src)

        pdf_bytes = typst.compile(typ_file, root=tmpdir)
        return bytes(pdf_bytes)
