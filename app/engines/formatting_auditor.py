"""
SYNAPES PRESENTATION & FORMATTING AUDITOR v4.4
----------------------------------------------
Kiểm toán toàn diện thể thức trình bày, bố cục nhị phân (.docx / .pdf) và tính nhất quán học thuật:
1. Binary DOCX XML audit: font chữ thân bài, cỡ chữ (pt), lề trang (cm), giãn dòng, đoạn trống thừa,
   Heading Style vs in đậm thủ công, căn lề (justify/left), thụt lề đầu dòng, đánh số trang, Mục lục tự động,
   và vị trí chú thích Bảng (trên bảng) / Hình (dưới ảnh).
2. Binary PDF layout audit (PyMuPDF): họ phông chữ thực tế, cỡ chữ chủ đạo, lề trang thực tế.
3. Cấu trúc đề mục (phát hiện nhảy số 1.1 -> 1.3 hoặc nhảy cấp), đánh số & tham chiếu Hình/Bảng,
   tính nhất quán chuẩn trích dẫn (IEEE [n] vs APA), URL trần trong thân bài, đoạn quá dài (>220 từ),
   câu dài lan man (>65 từ), và độ đầy đủ cấu trúc bài báo/luận văn.
"""

from __future__ import annotations

import io
import os
import re
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

try:
    import pymupdf as fitz
    _HAS_FITZ = True
except ImportError:
    _HAS_FITZ = False


_HEADING_NUM_RE = re.compile(
    r"^(?:chương|phần|mục|section|chapter)?\s*(\d+(?:\.\d+)*)\.?\s+([A-ZÀ-Ỹ0-9\[(\"“].{2,95})$",
    re.IGNORECASE,
)
_CAP_FIG_RE = re.compile(r"^\s*(?:hình|figure|sơ đồ|biểu đồ)\s+(\d+)\b[:.\-\s]*([^\n]{0,80})", re.IGNORECASE)
_CAP_TBL_RE = re.compile(r"^\s*(?:bảng|table)\s+(\d+)\b[:.\-\s]*([^\n]{0,80})", re.IGNORECASE)
_IEEE_CIT_RE = re.compile(r"\[\d+(?:\s*[-–,]\s*\d+)*\]")
_APA_CIT_RE = re.compile(r"\([A-ZÀ-Ỹ][A-Za-zÀ-ỹ\-\s]{1,32}(?:et al\.|và cs\.)?,\s*(?:19|20)\d{2}[a-z]?\)")
_RAW_URL_RE = re.compile(r"https?://[^\s\)\]>\"']+")
_REF_HEADER_RE = re.compile(r"^(tài liệu tham khảo|danh mục tài liệu tham khảo|references|bibliography)\b", re.IGNORECASE)


class FormattingPresentationAuditor:
    """Kiểm toán viên Trình bày, Bố cục & Thể thức Học thuật v4.3."""

    def _norm_font_name(self, raw: str) -> str:
        s = (raw or "").strip()
        if not s:
            return ""
        # Strip PDF subset prefix like ABCDEE+TimesNewRomanPSMT
        if "+" in s and len(s.split("+", 1)[0]) == 6:
            s = s.split("+", 1)[1]
        s = re.sub(r"[-,](BoldItalic|Bold|Italic|Regular|Medium|Light|Semibold|PSMT|MT)$", "", s, flags=re.IGNORECASE)
        s = re.sub(r"(BoldItalic|Bold|Italic|PSMT|MT)$", "", s, flags=re.IGNORECASE)
        low = s.lower().replace(" ", "")
        if "timesnewroman" in low:
            return "Times New Roman"
        if "arial" in low:
            return "Arial"
        if "calibri" in low:
            return "Calibri"
        if "cambria" in low:
            return "Cambria"
        if "helvetica" in low:
            return "Helvetica"
        if "garamond" in low:
            return "Garamond"
        if "liberationsans" in low:
            return "Liberation Sans"
        if "liberationserif" in low:
            return "Liberation Serif"
        return s

    def _audit_docx_binary(self, file_bytes: bytes) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        metrics: Dict[str, Any] = {
            "format": "docx",
            "dominant_font": "Mặc định Word",
            "font_breakdown": [],
            "dominant_size_pt": None,
            "margins_cm": None,
            "line_spacing": None,
            "heading_styles_used": False,
            "page_numbers": False,
            "toc_detected": False,
        }
        issues: List[Dict[str, Any]] = []
        if not file_bytes:
            return metrics, issues

        header_footer_xmls: List[bytes] = []
        try:
            with zipfile.ZipFile(io.BytesIO(file_bytes), "r") as zf:
                names = zf.namelist()
                doc_xml = zf.read("word/document.xml") if "word/document.xml" in names else b""
                styles_xml = zf.read("word/styles.xml") if "word/styles.xml" in names else b""
                for nm in names:
                    if (nm.startswith("word/header") or nm.startswith("word/footer")) and nm.endswith(".xml"):
                        header_footer_xmls.append(zf.read(nm))
        except Exception:
            return metrics, issues

        default_font = "Calibri"
        default_size_pt: Optional[float] = None
        w_ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

        if styles_xml:
            try:
                sroot = ET.fromstring(styles_xml)
                rpr_def = sroot.find(f".//{w_ns}docDefaults/{w_ns}rPrDefault/{w_ns}rPr")
                if rpr_def is not None:
                    rf = rpr_def.find(f"{w_ns}rFonts")
                    if rf is not None:
                        fval = rf.attrib.get(f"{w_ns}ascii") or rf.attrib.get(f"{w_ns}hAnsi")
                        if fval:
                            default_font = self._norm_font_name(fval)
                    sz = rpr_def.find(f"{w_ns}sz")
                    if sz is not None and sz.attrib.get(f"{w_ns}val", "").isdigit():
                        default_size_pt = round(int(sz.attrib[f"{w_ns}val"]) / 2.0, 1)
            except Exception:
                pass

        if not doc_xml:
            return metrics, issues

        try:
            root = ET.fromstring(doc_xml)
        except Exception:
            return metrics, issues

        font_chars: Counter = Counter()
        size_chars: Counter = Counter()
        spacing_vals: Counter = Counter()
        jc_counts: Counter = Counter()
        sample_anchor_by_jc: Dict[str, str] = {}
        indent_counts: Counter = Counter()
        sample_anchor_indent: str = ""
        manual_bold_headings: List[str] = []
        total_word_est = 0
        empty_run = 0
        max_empty_run = 0
        sample_anchor_by_font: Dict[str, str] = {}
        sample_anchor_by_size: Dict[float, str] = {}
        has_toc_style = False

        for p in root.findall(f".//{w_ns}p"):
            p_texts = [t.text or "" for t in p.findall(f".//{w_ns}t")]
            p_joined = "".join(p_texts).strip()
            if not p_joined:
                empty_run += 1
                max_empty_run = max(max_empty_run, empty_run)
                continue
            empty_run = 0
            total_word_est += len(p_joined.split())

            ppr = p.find(f"{w_ns}pPr")
            p_style = ""
            jc_val = "left"
            has_num_pr = False
            has_first_line = False
            if ppr is not None:
                ps = ppr.find(f"{w_ns}pStyle")
                if ps is not None:
                    p_style = (ps.attrib.get(f"{w_ns}val") or "").lower()
                sp = ppr.find(f"{w_ns}spacing")
                if sp is not None and sp.attrib.get(f"{w_ns}line", "").isdigit():
                    line_val = int(sp.attrib[f"{w_ns}line"])
                    if line_val >= 120:
                        spacing_vals[round(line_val / 240.0, 2)] += len(p_joined)
                jc_el = ppr.find(f"{w_ns}jc")
                if jc_el is not None:
                    jc_val = (jc_el.attrib.get(f"{w_ns}val") or "left").lower()
                has_num_pr = ppr.find(f"{w_ns}numPr") is not None
                ind_el = ppr.find(f"{w_ns}ind")
                if ind_el is not None:
                    fl_raw = ind_el.attrib.get(f"{w_ns}firstLine", "")
                    if fl_raw.isdigit() and int(fl_raw) >= 120:
                        has_first_line = True

            if "toc" in p_style:
                has_toc_style = True
            is_heading_style = "heading" in p_style or "title" in p_style
            if is_heading_style:
                metrics["heading_styles_used"] = True

            # Thống kê căn lề & thụt lề đầu dòng đối với đoạn văn thân bài dài
            if not is_heading_style and "toc" not in p_style and "caption" not in p_style and len(p_joined) >= 60:
                norm_jc = "both" if jc_val == "both" else ("left" if jc_val in ("left", "start") else jc_val)
                if norm_jc in ("both", "left"):
                    jc_counts[norm_jc] += 1
                    if norm_jc not in sample_anchor_by_jc:
                        sample_anchor_by_jc[norm_jc] = p_joined[:90]
                if not has_num_pr:
                    key_ind = "indented" if has_first_line else "flush"
                    indent_counts[key_ind] += 1
                    if not sample_anchor_indent and key_ind == "flush":
                        sample_anchor_indent = p_joined[:90]

            # Phát hiện tiêu đề in đậm thủ công không dùng Heading Style
            bold_runs = 0
            text_runs = 0
            for r in p.findall(f".//{w_ns}r"):
                rt = "".join(t.text or "" for t in r.findall(f"{w_ns}t")).strip()
                if not rt:
                    continue
                text_runs += 1
                rpr_chk = r.find(f"{w_ns}rPr")
                if rpr_chk is not None:
                    b_el = rpr_chk.find(f"{w_ns}b")
                    if b_el is not None and (b_el.attrib.get(f"{w_ns}val", "1").lower() not in ("0", "false")):
                        bold_runs += 1

            if (
                not is_heading_style
                and "toc" not in p_style
                and text_runs > 0
                and bold_runs == text_runs
                and 2 <= len(p_joined.split()) <= 14
                and len(p_joined) <= 95
                and not p_joined.endswith((".", ";", ","))
                and re.match(
                    r'^(?:\d+(?:\.\d+)*[.)]?\s+|(?:Chương|Phần|CHƯƠNG|PHẦN|MỞ ĐẦU|KẾT LUẬN|TÀI LIỆU|ABSTRACT|INTRODUCTION|METHODOLOGY|CONCLUSION)\b)',
                    p_joined,
                )
            ):
                manual_bold_headings.append(p_joined)

            for r in p.findall(f".//{w_ns}r"):
                rt = "".join(t.text or "" for t in r.findall(f"{w_ns}t")).strip()
                if len(rt) < 2:
                    continue
                rpr = r.find(f"{w_ns}rPr")
                fname = default_font
                fsize = default_size_pt
                if rpr is not None:
                    rf = rpr.find(f"{w_ns}rFonts")
                    if rf is not None:
                        raw_fn = rf.attrib.get(f"{w_ns}ascii") or rf.attrib.get(f"{w_ns}hAnsi") or rf.attrib.get(f"{w_ns}cs")
                        if raw_fn:
                            fname = self._norm_font_name(raw_fn)
                    sz = rpr.find(f"{w_ns}sz")
                    if sz is not None and sz.attrib.get(f"{w_ns}val", "").isdigit():
                        fsize = round(int(sz.attrib[f"{w_ns}val"]) / 2.0, 1)

                if fname:
                    font_chars[fname] += len(rt)
                    if fname not in sample_anchor_by_font and len(rt) >= 10:
                        sample_anchor_by_font[fname] = rt[:90]
                if fsize and not is_heading_style:
                    size_chars[fsize] += len(rt)
                    if fsize not in sample_anchor_by_size and len(rt) >= 10:
                        sample_anchor_by_size[fsize] = rt[:90]

        # Page margins from sectPr
        pg_mar = root.find(f".//{w_ns}sectPr/{w_ns}pgMar")
        if pg_mar is not None:
            def _cm(attr: str) -> Optional[float]:
                v = pg_mar.attrib.get(f"{w_ns}{attr}", "")
                return round(int(v) / 567.0, 2) if v.isdigit() else None

            margins = {
                "top": _cm("top"),
                "bottom": _cm("bottom"),
                "left": _cm("left"),
                "right": _cm("right"),
            }
            if all(v is not None for v in margins.values()):
                metrics["margins_cm"] = margins
                if margins["left"] < 2.2 or margins["right"] < 1.3 or margins["top"] < 1.3 or margins["bottom"] < 1.3:
                    issues.append({
                        "category": "Lề trang Word",
                        "severity": "MEDIUM",
                        "title": "Lề trang hẹp hơn quy chuẩn trình bày luận văn/báo cáo",
                        "detail": (
                            f"Lề hiện tại (Trái: {margins['left']}cm, Phải: {margins['right']}cm, "
                            f"Trên: {margins['top']}cm, Dưới: {margins['bottom']}cm) chưa đạt ngưỡng khuyến nghị (Trái ≥ 2.5–3.0cm, các lề còn lại ≥ 1.5–2.0cm)."
                        ),
                        "recommendation": "Chỉnh Layout → Margins trong Word (Trái ≥ 2.5cm–3.0cm để đóng gáy, Trên/Dưới/Phải ≥ 2.0cm).",
                        "anchor_text": "",
                    })

        total_f_chars = sum(font_chars.values())
        if total_f_chars > 0:
            top_fonts = font_chars.most_common()
            metrics["dominant_font"] = top_fonts[0][0]
            metrics["font_breakdown"] = [
                {"font": fn, "pct": round(cnt * 100.0 / total_f_chars, 1)}
                for fn, cnt in top_fonts[:4]
            ]
            major_fonts = [(fn, cnt * 100.0 / total_f_chars) for fn, cnt in top_fonts if cnt * 100.0 / total_f_chars >= 12.0]
            if len(major_fonts) >= 2:
                summary_fonts = ", ".join(f"{fn} ({pct:.0f}%)" for fn, pct in major_fonts[:3])
                minor_font = major_fonts[1][0]
                issues.append({
                    "category": "Phông chữ không đồng nhất",
                    "severity": "HIGH",
                    "title": f"Lẫn {len(major_fonts)} phông chữ khác nhau trong thân bài",
                    "detail": f"Tài liệu đang dùng xen kẽ: {summary_fonts}. Trong văn bản học thuật chuẩn, nội dung chính chỉ nên thống nhất 1 họ phông (ví dụ Times New Roman).",
                    "recommendation": "Chọn toàn văn (Ctrl+A) và đồng bộ về một họ phông chữ thống nhất cho toàn bộ phần nội dung.",
                    "anchor_text": sample_anchor_by_font.get(minor_font, ""),
                })

        total_s_chars = sum(size_chars.values())
        if total_s_chars > 0:
            top_sizes = size_chars.most_common()
            dom_sz = top_sizes[0][0]
            metrics["dominant_size_pt"] = dom_sz
            if dom_sz < 10.0 or dom_sz > 14.5:
                issues.append({
                    "category": "Cỡ chữ thân bài",
                    "severity": "MEDIUM",
                    "title": f"Cỡ chữ thân bài chủ đạo ({dom_sz}pt) lệch chuẩn học thuật",
                    "detail": f"Thân bài hiện dùng cỡ {dom_sz}pt, nằm ngoài khoảng quy chuẩn thông dụng (11pt–13pt hoặc 14pt cho NĐ 30).",
                    "recommendation": "Điều chỉnh cỡ chữ nội dung chính về 12pt–13pt (hoặc theo biểu mẫu của trường).",
                    "anchor_text": sample_anchor_by_size.get(dom_sz, ""),
                })
            major_sizes = [(sz, cnt * 100.0 / total_s_chars) for sz, cnt in top_sizes if cnt * 100.0 / total_s_chars >= 12.0]
            if len(major_sizes) >= 3:
                issues.append({
                    "category": "Cỡ chữ lẫn lộn",
                    "severity": "MEDIUM",
                    "title": "Nhiều cỡ chữ lẫn lộn trong đoạn văn thân bài",
                    "detail": "Ghi nhận từ 3 cỡ chữ khác nhau trở lên cùng chiếm tỷ lệ đáng kể trong phần nội dung.",
                    "recommendation": "Áp dụng Style Normal thống nhất thay vì định dạng thủ công từng đoạn.",
                    "anchor_text": sample_anchor_by_size.get(major_sizes[1][0], ""),
                })

        if spacing_vals:
            dom_sp = spacing_vals.most_common(1)[0][0]
            metrics["line_spacing"] = f"{dom_sp}x"

        if max_empty_run >= 3:
            issues.append({
                "category": "Khoảng trống thừa",
                "severity": "LOW",
                "title": f"Xuất hiện {max_empty_run} dòng Enter trống liên tiếp",
                "detail": "Dùng nhiều phím Enter liên tiếp để giãn đoạn/ngắt trang dễ gây xô lệch bố cục khi in hoặc mở trên máy khác.",
                "recommendation": "Xóa các đoạn trống thừa và dùng Paragraph Spacing / Page Break (Ctrl+Enter) chuẩn mực.",
                "anchor_text": "",
            })

        # Heading Style vs In đậm thủ công
        if len(manual_bold_headings) >= 2 and not metrics["heading_styles_used"]:
            issues.append({
                "category": "Định dạng đề mục (Heading)",
                "severity": "MEDIUM",
                "title": f"Dùng in đậm thủ công cho {len(manual_bold_headings)} đề mục thay vì Heading Style",
                "detail": (
                    f"Phát hiện các đề mục như '{manual_bold_headings[0][:60]}' đang được tô đậm trực tiếp trên Style Normal, "
                    "khiến Word không thể tự tạo Mục lục (TOC) và Navigation Pane."
                ),
                "recommendation": "Áp dụng Style Heading 1 / Heading 2 / Heading 3 cho các tiêu đề chương mục.",
                "anchor_text": manual_bold_headings[0][:90],
            })

        # Trộn lẫn căn lề thân bài (Justify vs Left)
        total_jc = sum(jc_counts.values())
        if total_jc >= 4 and jc_counts.get("both", 0) >= 2 and jc_counts.get("left", 0) >= 2:
            left_pct = jc_counts["left"] * 100.0 / total_jc
            both_pct = jc_counts["both"] * 100.0 / total_jc
            if left_pct >= 20.0 and both_pct >= 20.0:
                issues.append({
                    "category": "Căn lề đoạn văn",
                    "severity": "LOW",
                    "title": "Trộn lẫn căn đều hai bên (Justify) và căn trái (Left) trong thân bài",
                    "detail": f"Ghi nhận {both_pct:.0f}% đoạn căn đều (Justify) xen kẽ {left_pct:.0f}% đoạn căn trái (Left).",
                    "recommendation": "Thống nhất căn đều hai bên (Ctrl+J) cho toàn bộ đoạn văn nội dung chính.",
                    "anchor_text": sample_anchor_by_jc.get("left", ""),
                })

        # Thụt lề đầu dòng không đồng nhất
        total_ind = sum(indent_counts.values())
        if total_ind >= 4 and indent_counts.get("indented", 0) >= 2 and indent_counts.get("flush", 0) >= 2:
            if (indent_counts["indented"] * 100.0 / total_ind) >= 20.0 and (indent_counts["flush"] * 100.0 / total_ind) >= 20.0:
                issues.append({
                    "category": "Thụt lề đầu dòng",
                    "severity": "LOW",
                    "title": "Thụt lề đầu dòng (First-line indent) không đồng nhất giữa các đoạn văn",
                    "detail": f"Có {indent_counts['indented']} đoạn thụt đầu dòng và {indent_counts['flush']} đoạn sát lề trái xen kẽ nhau.",
                    "recommendation": "Cấu hình First line indent thống nhất (vd: 1.0–1.27 cm) trong Style Normal.",
                    "anchor_text": sample_anchor_indent,
                })

        # Kiểm tra vị trí chú thích Bảng (phải ở TRÊN bảng) và Hình (phải ở DƯỚI hình)
        body = root.find(f"{w_ns}body")
        if body is not None:
            seq: List[Tuple[str, str]] = []
            for child in body:
                if child.tag == f"{w_ns}tbl":
                    seq.append(("tbl", ""))
                elif child.tag == f"{w_ns}p":
                    ptxt = "".join(t.text or "" for t in child.findall(f".//{w_ns}t")).strip()
                    has_draw = child.find(f".//{w_ns}drawing") is not None or child.find(f".//{w_ns}pict") is not None
                    if has_draw:
                        seq.append(("drawing", ptxt))
                    if ptxt:
                        seq.append(("p", ptxt))

            for idx, (kind, payload) in enumerate(seq):
                if kind != "p":
                    continue
                if re.match(r'^(?:Bảng|Table)\s+\d+(?:\.\d+)*\b', payload, flags=re.IGNORECASE):
                    if idx > 0 and seq[idx - 1][0] == "tbl":
                        issues.append({
                            "category": "Vị trí chú thích Bảng/Hình",
                            "severity": "MEDIUM",
                            "title": "Chú thích Bảng đặt sai vị trí (nằm dưới bảng thay vì phía trên)",
                            "detail": f"Phát hiện tiêu đề '{payload[:70]}' nằm ngay sau bảng số liệu. Chuẩn học thuật yêu cầu tên Bảng đặt ở phía TRÊN bảng.",
                            "recommendation": "Di chuyển dòng tiêu đề Bảng lên ngay phía trên bảng tương ứng.",
                            "anchor_text": payload[:90],
                        })
                elif re.match(r'^(?:Hình|Figure|Fig\.|Sơ đồ|Biểu đồ)\s+\d+(?:\.\d+)*\b', payload, flags=re.IGNORECASE):
                    if idx + 1 < len(seq) and seq[idx + 1][0] == "drawing":
                        issues.append({
                            "category": "Vị trí chú thích Bảng/Hình",
                            "severity": "MEDIUM",
                            "title": "Chú thích Hình/Biểu đồ đặt sai vị trí (nằm trên ảnh thay vì phía dưới)",
                            "detail": f"Phát hiện tiêu đề '{payload[:70]}' đặt phía trên đối tượng hình ảnh. Chuẩn học thuật yêu cầu tên Hình đặt phía DƯỚI ảnh.",
                            "recommendation": "Di chuyển dòng chú thích Hình xuống ngay bên dưới hình minh họa.",
                            "anchor_text": payload[:90],
                        })

        # Kiểm tra trường PAGE (đánh số trang) & TOC (Mục lục tự động)
        has_page_num = False
        has_toc_field = has_toc_style or bool(re.search(rb'\bTOC\b', doc_xml))
        for hf_xml in header_footer_xmls + [doc_xml]:
            try:
                hf_root = ET.fromstring(hf_xml)
                for instr in hf_root.findall(f".//{w_ns}instrText"):
                    itxt = (instr.text or "").upper()
                    if re.search(r'\bPAGE\b', itxt):
                        has_page_num = True
                    if re.search(r'\bTOC\b', itxt):
                        has_toc_field = True
                for fs in hf_root.findall(f".//{w_ns}fldSimple"):
                    fattr = (fs.attrib.get(f"{w_ns}instr") or "").upper()
                    if re.search(r'\bPAGE\b', fattr):
                        has_page_num = True
                    if re.search(r'\bTOC\b', fattr):
                        has_toc_field = True
            except Exception:
                continue

        metrics["page_numbers"] = has_page_num
        metrics["toc_detected"] = has_toc_field

        if total_word_est >= 900 and not has_page_num:
            issues.append({
                "category": "Đánh số trang",
                "severity": "MEDIUM",
                "title": f"Tài liệu ({total_word_est} từ) chưa chèn trường đánh số trang tự động (PAGE)",
                "detail": "Không phát hiện trường đánh số trang trong Header/Footer của tệp Word.",
                "recommendation": "Vào Insert → Page Number để đánh số trang tự động cho tài liệu.",
                "anchor_text": "",
            })

        if total_word_est >= 2500 and not has_toc_field:
            issues.append({
                "category": "Mục lục tự động",
                "severity": "LOW",
                "title": f"Tài liệu dài ({total_word_est} từ) chưa có Mục lục tự động (Table of Contents)",
                "detail": "Không tìm thấy trường TOC hoặc bảng mục lục chuẩn trong cấu trúc Word XML.",
                "recommendation": "Sử dụng Heading Style kết hợp References → Table of Contents để tạo mục lục tự động.",
                "anchor_text": "",
            })

        return metrics, issues

    def _audit_pdf_binary(self, file_bytes: bytes) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        metrics: Dict[str, Any] = {
            "format": "pdf",
            "dominant_font": "PDF Embedded",
            "font_breakdown": [],
            "dominant_size_pt": None,
            "margins_cm": None,
            "line_spacing": None,
        }
        issues: List[Dict[str, Any]] = []
        if not _HAS_FITZ or not file_bytes:
            return metrics, issues

        try:
            doc = fitz.open(stream=file_bytes, filetype="pdf")
        except Exception:
            return metrics, issues

        font_chars: Counter = Counter()
        size_chars: Counter = Counter()
        sample_anchor_by_font: Dict[str, str] = {}
        min_l, min_r, min_t, min_b = 999.0, 999.0, 999.0, 999.0

        try:
            for idx in range(min(doc.page_count, 20)):
                page = doc[idx]
                pw, ph = float(page.rect.width), float(page.rect.height)
                pdict = page.get_text("dict") or {}
                for blk in pdict.get("blocks", []):
                    if blk.get("type") != 0:
                        continue
                    bx0, by0, bx1, by1 = blk.get("bbox", (pw, ph, 0, 0))
                    if bx1 > bx0 and by1 > by0:
                        min_l = min(min_l, bx0)
                        min_r = min(min_r, pw - bx1)
                        min_t = min(min_t, by0)
                        min_b = min(min_b, ph - by1)
                    for line in blk.get("lines", []):
                        for sp in line.get("spans", []):
                            stxt = (sp.get("text") or "").strip()
                            if len(stxt) < 2:
                                continue
                            fn = self._norm_font_name(sp.get("font") or "")
                            sz = round(float(sp.get("size") or 0.0), 1)
                            if fn:
                                font_chars[fn] += len(stxt)
                                if fn not in sample_anchor_by_font and len(stxt) >= 12:
                                    sample_anchor_by_font[fn] = stxt[:90]
                            if 6.0 <= sz <= 18.0:
                                size_chars[sz] += len(stxt)
        finally:
            doc.close()

        pt_to_cm = 2.54 / 72.0
        if min_l < 900.0:
            margins = {
                "left": round(max(0.0, min_l * pt_to_cm), 2),
                "right": round(max(0.0, min_r * pt_to_cm), 2),
                "top": round(max(0.0, min_t * pt_to_cm), 2),
                "bottom": round(max(0.0, min_b * pt_to_cm), 2),
            }
            metrics["margins_cm"] = margins
            if margins["left"] < 1.2 or margins["right"] < 1.0 or margins["top"] < 1.0:
                issues.append({
                    "category": "Lề trang PDF",
                    "severity": "MEDIUM",
                    "title": "Lề nội dung PDF khá sát mép trang",
                    "detail": f"Lề thực tế đo được nhỏ nhất (Trái {margins['left']}cm, Phải {margins['right']}cm, Trên {margins['top']}cm).",
                    "recommendation": "Nên giữ khoảng lề an toàn tối thiểu 1.5cm – 2.5cm ở tất cả các cạnh trước khi xuất bản.",
                    "anchor_text": "",
                })

        total_f = sum(font_chars.values())
        if total_f > 0:
            top_f = font_chars.most_common()
            metrics["dominant_font"] = top_f[0][0]
            metrics["font_breakdown"] = [{"font": fn, "pct": round(cnt * 100.0 / total_f, 1)} for fn, cnt in top_f[:4]]
            major_f = [(fn, cnt * 100.0 / total_f) for fn, cnt in top_f if cnt * 100.0 / total_f >= 15.0]
            if len(major_f) >= 2:
                summary_fonts = ", ".join(f"{fn} ({pct:.0f}%)" for fn, pct in major_f[:3])
                issues.append({
                    "category": "Phông chữ không đồng nhất",
                    "severity": "MEDIUM",
                    "title": f"Tệp PDF sử dụng {len(major_f)} họ phông chữ chính xen kẽ",
                    "detail": f"Ghi nhận phân bổ phông: {summary_fonts}.",
                    "recommendation": "Đảm bảo thống nhất 1 họ phông chữ cho toàn bộ phần văn xuôi trước khi kết xuất PDF.",
                    "anchor_text": sample_anchor_by_font.get(major_f[1][0], ""),
                })

        if size_chars:
            metrics["dominant_size_pt"] = size_chars.most_common(1)[0][0]

        return metrics, issues

    def _audit_text_structure_and_presentation(
        self,
        text: str,
        structural_audit: Optional[Dict[str, Any]] = None,
    ) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        issues: List[Dict[str, Any]] = []
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        total_words = len(text.split())

        in_refs = False
        ref_line_idx = len(lines)
        for i, ln in enumerate(lines):
            if _REF_HEADER_RE.match(ln) and len(ln.split()) <= 8:
                ref_line_idx = i
                break

        # 1. Kiểm tra đánh số đề mục liên tục & nhảy cấp
        heading_nums: List[Tuple[Tuple[int, ...], str]] = []
        for idx, ln in enumerate(lines[:ref_line_idx]):
            if len(ln.split()) > 16:
                continue
            m = _HEADING_NUM_RE.match(ln)
            if m:
                parts = tuple(int(p) for p in m.group(1).split(".") if p.isdigit())
                if parts and parts[0] <= 25:
                    heading_nums.append((parts, ln))

        for i in range(1, len(heading_nums)):
            prev_p, prev_ln = heading_nums[i - 1]
            cur_p, cur_ln = heading_nums[i]
            if len(cur_p) - len(prev_p) > 1:
                issues.append({
                    "category": "Cấu trúc đề mục",
                    "severity": "MEDIUM",
                    "title": "Đề mục bị nhảy cấp đánh số",
                    "detail": f"Đề mục '{cur_ln[:70]}' nhảy cấp trực tiếp từ mục {'.'.join(map(str, prev_p))} mà thiếu cấp trung gian.",
                    "recommendation": "Rà soát lại thứ tự phân cấp đề mục (Chương/Mục lớn → Mục con trực tiếp).",
                    "anchor_text": cur_ln[:90],
                })
            elif len(cur_p) == len(prev_p) and cur_p[:-1] == prev_p[:-1]:
                if cur_p[-1] > prev_p[-1] + 1:
                    expected = ".".join(map(str, (*prev_p[:-1], prev_p[-1] + 1)))
                    got = ".".join(map(str, cur_p))
                    issues.append({
                        "category": "Đánh số đề mục",
                        "severity": "HIGH",
                        "title": f"Đánh số đề mục bị nhảy cóc ({'.'.join(map(str, prev_p))} → {got})",
                        "detail": f"Thiếu mục '{expected}' trước đề mục '{cur_ln[:70]}'.",
                        "recommendation": f"Cập nhật lại số thứ tự đề mục liên tục hoặc dùng Multi-level List tự động.",
                        "anchor_text": cur_ln[:90],
                    })

        # 2. Kiểm tra đánh số & tham chiếu Hình / Bảng
        fig_caps: List[Tuple[int, str]] = []
        tbl_caps: List[Tuple[int, str]] = []
        for ln in lines:
            mf = _CAP_FIG_RE.match(ln)
            if mf and len(ln.split()) <= 24:
                fig_caps.append((int(mf.group(1)), ln))
            mt = _CAP_TBL_RE.match(ln)
            if mt and len(ln.split()) <= 24:
                tbl_caps.append((int(mt.group(1)), ln))

        for label, caps in (("Hình", fig_caps), ("Bảng", tbl_caps)):
            seen_nums: List[int] = []
            for num, cap_ln in caps:
                if seen_nums and num > seen_nums[-1] + 1:
                    issues.append({
                        "category": f"Đánh số {label}",
                        "severity": "MEDIUM",
                        "title": f"Số thứ tự {label} bị ngắt quãng ({label} {seen_nums[-1]} → {label} {num})",
                        "detail": f"Không tìm thấy '{label} {seen_nums[-1] + 1}' trước '{cap_ln[:70]}'.",
                        "recommendation": f"Dùng tính năng Insert Caption trong Word để tự động đánh số {label}.",
                        "anchor_text": cap_ln[:90],
                    })
                seen_nums.append(num)
                # Kiểm tra có được nhắc trong thân bài ngoài dòng chú thích không
                body_without_cap = text.replace(cap_ln, "")
                if not re.search(rf"\b(?:hình|figure|bảng|table)\s+{num}\b", body_without_cap, re.IGNORECASE):
                    issues.append({
                        "category": "Tham chiếu Hình/Bảng",
                        "severity": "MEDIUM",
                        "title": f"{label} {num} chưa được dẫn chiếu trong phần thuyết minh",
                        "detail": f"Xuất hiện chú thích '{cap_ln[:70]}' nhưng không thấy cụm '(xem {label} {num})' hoặc '{label} {num} cho thấy...' trong thân bài.",
                        "recommendation": f"Bổ sung câu phân tích nhắc trực tiếp '{label} {num}' ngay trong đoạn văn liên quan.",
                        "anchor_text": cap_ln[:90],
                    })

        # 3. Tính nhất quán kiểu trích dẫn & URL trần trong thân bài
        body_text = "\n".join(lines[:ref_line_idx])
        ieee_hits = len(_IEEE_CIT_RE.findall(body_text))
        apa_hits = len(_APA_CIT_RE.findall(body_text))
        cit_style = "Chưa có trích dẫn hình thức"
        if ieee_hits > 0 and apa_hits > 0:
            cit_style = f"Lẫn IEEE ({ieee_hits}) & APA ({apa_hits})"
            issues.append({
                "category": "Chuẩn trích dẫn",
                "severity": "HIGH",
                "title": "Trộn lẫn hai chuẩn trích dẫn IEEE [n] và APA (Tác giả, Năm)",
                "detail": f"Trong phần thân bài vừa có {ieee_hits} trích dẫn dạng [số], vừa có {apa_hits} trích dẫn dạng (Tác giả, Năm).",
                "recommendation": "Thống nhất toàn bài theo duy nhất một chuẩn trích dẫn (IEEE hoặc APA 7th).",
                "anchor_text": (_APA_CIT_RE.search(body_text) or _IEEE_CIT_RE.search(body_text)).group(0),
            })
        elif ieee_hits > 0:
            cit_style = f"IEEE [{ieee_hits} lượt]"
        elif apa_hits > 0:
            cit_style = f"APA/Harvard [{apa_hits} lượt]"

        raw_urls = [m.group(0) for m in _RAW_URL_RE.finditer(body_text)]
        if raw_urls:
            issues.append({
                "category": "Trình bày liên kết",
                "severity": "LOW",
                "title": f"Chèn trực tiếp {len(raw_urls)} đường dẫn URL trần trong thân bài",
                "detail": f"Liên kết '{raw_urls[0][:65]}...' được đặt thẳng giữa đoạn văn thay vì đưa vào mục Tài liệu tham khảo hoặc chú thích chân trang.",
                "recommendation": "Chuyển URL sang mục Tài liệu tham khảo kèm tên tác giả/tiêu đề bài và ngày truy cập.",
                "anchor_text": raw_urls[0][:90],
            })

        # 4. Kiểm tra đoạn văn quá dài (Wall of Text > 220 từ) & cấu trúc thành phần học thuật
        paragraphs = [p.strip() for p in re.split(r"\n{2,}", body_text) if len(p.strip().split()) >= 12]
        long_paras = [p for p in paragraphs if len(p.split()) > 220]
        if long_paras:
            issues.append({
                "category": "Mật độ đoạn văn",
                "severity": "LOW",
                "title": f"Phát hiện {len(long_paras)} đoạn văn quá dài (> 220 từ)",
                "detail": f"Đoạn văn dài tới {len(long_paras[0].split())} từ liên tục làm giảm khả năng theo dõi luận điểm của người đọc.",
                "recommendation": "Tách mỗi đoạn văn dài thành 2–3 đoạn nhỏ theo từng ý chính rõ ràng.",
                "anchor_text": long_paras[0][:90],
            })

        # 5. Kiểm tra lỗi trình bày bảng/hình từ structural_audit
        if structural_audit:
            for mf in (structural_audit.get("media_findings") or [])[:4]:
                if mf.get("status") != "HỢP LỆ":
                    issues.append({
                        "category": "Chú thích Hình ảnh",
                        "severity": "LOW",
                        "title": f"Hình #{mf.get('index')} thiếu chú thích hoặc nguồn chuẩn",
                        "detail": str(mf.get("notes") or ""),
                        "recommendation": "Bổ sung dòng chú thích 'Hình X: Tên hình (Nguồn: ...)' ngay dưới hình.",
                        "anchor_text": "",
                    })
            for tf in (structural_audit.get("tables_findings") or [])[:4]:
                if tf.get("status") != "HỢP LỆ":
                    issues.append({
                        "category": "Trình bày Bảng biểu",
                        "severity": "LOW",
                        "title": f"Bảng #{tf.get('index')} chưa đủ nhãn bảng hoặc đơn vị đo",
                        "detail": str(tf.get("notes") or ""),
                        "recommendation": "Đặt tên bảng phía trên theo chuẩn 'Bảng X: ...' và ghi rõ đơn vị tính trong tiêu đề cột.",
                        "anchor_text": "",
                    })

        # 6. Kiểm tra cấu trúc chuẩn với bài >= 450 từ
        detected_sections: List[str] = []
        low_all = text.lower()
        section_probes = [
            ("Mở đầu / Giới thiệu", r"\b(mở đầu|giới thiệu|đặt vấn đề|introduction|abstract)\b"),
            ("Phương pháp", r"\b(phương pháp|mô hình|kiến trúc|thiết kế|methodology|methods?)\b"),
            ("Kết quả / Thực nghiệm", r"\b(kết quả|thực nghiệm|đánh giá|thảo luận|results?|experiments?|evaluation)\b"),
            ("Kết luận", r"\b(kết luận|hướng phát triển|conclusion)\b"),
            ("Tài liệu tham khảo", r"\b(tài liệu tham khảo|references|bibliography)\b"),
        ]
        for label, pat in section_probes:
            if re.search(pat, low_all):
                detected_sections.append(label)

        if total_words >= 450 and "Tài liệu tham khảo" not in detected_sections:
            issues.append({
                "category": "Cấu trúc học thuật",
                "severity": "HIGH",
                "title": "Thiếu mục 'Tài liệu tham khảo' cho văn bản nghiên cứu",
                "detail": f"Tài liệu dài {total_words} từ nhưng chưa nhận diện được phần Tài liệu tham khảo / References cuối bài.",
                "recommendation": "Bổ sung danh mục Tài liệu tham khảo đầy đủ ở cuối văn bản.",
                "anchor_text": "",
            })

        return {
            "detected_sections": detected_sections,
            "citation_style": cit_style,
            "headings_numbered_count": len(heading_nums),
        }, issues

    def audit_formatting(
        self,
        text: str,
        filename: Optional[str] = None,
        file_bytes: Optional[bytes] = None,
        structural_audit: Optional[Dict[str, Any]] = None,
        spell_audit: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Tổng hợp đánh giá trình bày nhị phân + cấu trúc văn bản."""
        ext = os.path.splitext((filename or "").lower())[1].lstrip(".")
        bin_metrics: Dict[str, Any] = {
            "format": ext or "text",
            "dominant_font": "Văn bản thuần",
            "font_breakdown": [],
            "dominant_size_pt": None,
            "margins_cm": None,
            "line_spacing": None,
        }
        bin_issues: List[Dict[str, Any]] = []

        if ext == "docx" and file_bytes:
            bin_metrics, bin_issues = self._audit_docx_binary(file_bytes)
        elif ext == "pdf" and file_bytes:
            bin_metrics, bin_issues = self._audit_pdf_binary(file_bytes)

        text_metrics, text_issues = self._audit_text_structure_and_presentation(text, structural_audit=structural_audit)

        typo_count = int((spell_audit or {}).get("typography_count") or 0)
        if typo_count >= 2:
            text_issues.append({
                "category": "Thể thức dấu câu",
                "severity": "MEDIUM" if typo_count >= 5 else "LOW",
                "title": f"Ghi nhận {typo_count} lỗi trình bày khoảng trắng & dấu câu",
                "detail": "Tài liệu có khoảng trắng thừa trước dấu câu, dính chữ sau dấu phẩy/chấm hoặc khoảng trắng kép.",
                "recommendation": "Dùng Find & Replace dọn sạch khoảng trắng kép và đảm bảo đặt dấu câu sát chữ đứng trước.",
                "anchor_text": "",
            })

        all_issues = bin_issues + text_issues
        for idx, iss in enumerate(all_issues):
            iss["id"] = idx + 1

        high_c = sum(1 for x in all_issues if x.get("severity") == "HIGH")
        med_c = sum(1 for x in all_issues if x.get("severity") == "MEDIUM")
        low_c = sum(1 for x in all_issues if x.get("severity") == "LOW")

        penalty = high_c * 14.0 + med_c * 7.5 + low_c * 3.5
        formatting_score = round(max(25.0, min(100.0, 100.0 - penalty)), 1)

        layout_metrics = {**bin_metrics, **text_metrics}
        total_issues = len(all_issues)
        summary_label = (
            f"Điểm trình bày: {formatting_score}/100 • Ghi nhận {total_issues} vấn đề bố cục/thể thức (Nghiêm trọng: {high_c}, Trung bình: {med_c}, Nhẹ: {low_c})."
            if total_issues > 0
            else f"Điểm trình bày: {formatting_score}/100 • Thể thức & bố cục tài liệu chuẩn mực."
        )

        return {
            "formatting_score": formatting_score,
            "total_issues": total_issues,
            "high_count": high_c,
            "medium_count": med_c,
            "low_count": low_c,
            "layout_metrics": layout_metrics,
            "issues": all_issues[:60],
            "summary_label": summary_label,
        }


formatting_auditor = FormattingPresentationAuditor()
