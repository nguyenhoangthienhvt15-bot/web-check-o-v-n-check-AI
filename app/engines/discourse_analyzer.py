"""
SYNAPES AI DISCOURSE & STRUCTURAL STYLOMETRY ENGINE v4.4
--------------------------------------------------------
Phân tích dấu hiệu văn phong AI ở cấp độ diễn ngôn toàn tài liệu (6 trục):
1. lexicon      - Từ vựng khuôn mẫu, quán ngữ LLM & cụm rào đón (hedging/framing clichés)
2. structure    - Cấu trúc trình bày liệt kê tuần tự, đoạn khuôn đối xứng
3. argument     - Lập luận tổng quát thiếu điểm neo thực nghiệm / số liệu / nguồn dẫn
4. presentation - Dấu tích Markdown (**bold**, ##), gạch nối đều (—) & listicle hai chấm
5. rhythm       - Nhịp điệu đồng nhất độ dài đoạn / câu và khung câu lặp cú pháp
6. cohesion     - Liên kết đoạn bằng trạng từ nối khuôn mẫu & tiến trình mở-thân-kết sáo rỗng
"""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any, Dict, List, Tuple


AI_SIGNATURE_VI: Tuple[str, ...] = (
    r"\bbên\s+cạnh\s+đó\s*,\s*cần\s+lưu\s+ý\s+rằng\b",
    r"\btổng\s+thể\s+mà\s+nói\b",
    r"\bkhông\s+thể\s+phủ\s+nhận\s+rằng\b",
    r"\bđáng\s+chú\s+ý\s+là\b",
    r"\btừ\s+góc\s+độ\s+tổng\s+quan\b",
    r"\bqua\s+đó\s+khẳng\s+định\b",
    r"\bđóng\s+vai\s+trò\s+then\s+chốt\s+trong\s+việc\b",
    r"\bmang\s+lại\s+những\s+giá\s+trị\s+thiết\s+thực\b",
    r"\bmở\s+ra\s+nhiều\s+triển\s+vọng\b",
    r"\blà\s+minh\s+chứng\s+rõ\s+nét\s+cho\s+thấy\b",
    r"\btrong\s+bối\s+cảnh\s+hiện\s+nay\b",
    r"\bcụ\s+thể\s+hơn\s+nữa\b",
    r"\bmặt\s+khác\s*,\s*xét\s+về\b",
    r"\bnhìn\s+một\s+cách\s+toàn\s+diện\b",
    r"\bcó\s+thể\s+khẳng\s+định\s+rằng\b",
    r"\bđây\s+là\s+nền\s+tảng\s+vững\s+chắc\s+để\b",
    r"\btạo\s+động\s+lực\s+mạnh\s+mẽ\s+cho\b",
    r"\bgóp\s+phần\s+quan\s+trọng\s+vào\s+việc\b",
    r"\bđáp\s+ứng\s+ngày\s+càng\s+tốt\s+hơn\s+nhu\s+cầu\b",
    r"\bkhai\s+thác\s+tối\s+đa\s+tiềm\s+năng\b",
    r"\bnhiều\s+khía\s+cạnh\s+khác\s+nhau\b",
    r"\bphát\s+triển\s+bền\s+vững\s+và\s+toàn\s+diện\b",
)

AI_SIGNATURE_EN: Tuple[str, ...] = (
    r"\bdelve\s+into\b",
    r"\bdelves\s+into\b",
    r"\btapestry\s+of\b",
    r"\btestament\s+to\b",
    r"\bnuanced\s+landscape\b",
    r"\bcomprehensive\s+framework\b",
    r"\bparamount\s+importance\b",
    r"\bpivotal\s+role\s+in\s+shaping\b",
    r"\bfoster\s+innovation\b",
    r"\bunderscore\s+the\s+significance\b",
    r"\bin\s+conclusion\s*,\s*it\s+is\s+evident\b",
    r"\bmoreover\s*,\s*it\s+is\s+imperative\b",
    r"\bholistic\s+understanding\b",
    r"\bseamlessly\s+integrates?\b",
    r"\bmulti-?faceted\s+nature\b",
    r"\bleveraging\s+cutting-?edge\b",
    r"\brevolutionize\s+the\s+landscape\b",
    r"\bpave\s+the\s+way\s+for\b",
    r"\bserves?\s+as\s+a\s+cornerstone\b",
)

AI_SIGNATURE_VI_RXS: Tuple[re.Pattern, ...] = tuple(
    re.compile(p, flags=re.IGNORECASE | re.UNICODE) for p in AI_SIGNATURE_VI
)
AI_SIGNATURE_EN_RXS: Tuple[re.Pattern, ...] = tuple(
    re.compile(p, flags=re.IGNORECASE | re.UNICODE) for p in AI_SIGNATURE_EN
)

_PARAGRAPH_STARTER_RX = re.compile(
    r"^\s*(?:Thứ\s+(?:nhất|hai|ba|tư|năm)|Đầu\s+tiên|Tiếp\s+theo|Bên\s+cạnh\s+đó|Ngoài\s+ra|"
    r"Hơn\s+thế\s+nữa|Hơn\s+nữa|Mặt\s+khác|Cuối\s+cùng|Tóm\s+lại|Nhìn\s+chung|Tổng\s+kết\s+lại|"
    r"Firstly|Secondly|Thirdly|Additionally|Furthermore|Moreover|In\s+addition|On\s+the\s+other\s+hand|In\s+conclusion|Overall)\b",
    flags=re.IGNORECASE | re.UNICODE,
)

_SEQUENTIAL_MARKER_RX = re.compile(
    r"\b(?:Thứ\s+nhất|Thứ\s+hai|Thứ\s+ba|Đầu\s+tiên|Tiếp\s+theo|Cuối\s+cùng|"
    r"Firstly|Secondly|Thirdly|Lastly|Finally)\b",
    flags=re.IGNORECASE | re.UNICODE,
)

_EMPIRICAL_GROUNDING_RX = re.compile(
    r"(\b\d+(?:[.,]\d+)?\s*(?:%|ms|s\b|hz|khz|mhz|mb|gb|kb|kg|mg|ml|mm|cm|m\b|km|lần|mẫu|người)\b"
    r"|\b[pn]\s*[=<>≤≥]\s*0?\.\d+"
    r"|\[\d+(?:\s*[-–,]\s*\d+)*\]"
    r"|\([A-Z][A-Za-zÀ-ỹ\-]+\s*(?:et\s+al\.|&|và|,)?\s*(?:19|20)\d{2}[a-z]?\)"
    r"|\b(?:Bảng|Table|Hình|Figure|Fig\.)\s+\d+(?:\.\d+)*\b)",
    flags=re.IGNORECASE | re.UNICODE,
)

_MARKDOWN_RESIDUAL_RX = re.compile(
    r"(^#{1,4}\s+\S|\*\*[^*\n]{2,55}\*\*|^```|^\s*[-*]\s+\*\*[^*\n]{2,45}\*\*\s*:)",
    flags=re.MULTILINE,
)

_COLON_LIST_ITEM_RX = re.compile(
    r"^\s*(?:[-*•]|\d+[.)])\s+([^:\n]{3,60})\s*:\s+(.{15,})$",
    flags=re.MULTILINE,
)

_SYNTACTIC_TEMPLATE_RX = re.compile(
    r"(?:\bViệc\s+[a-zà-ỹ]+\s+[a-zà-ỹ]+\s+(?:giúp|góp\s+phần|cho\s+phép|tạo\s+điều\s+kiện)\b"
    r"|\b[A-ZÀ-Ỹ][a-zà-ỹ\s]{2,25}\s+đóng\s+vai\s+trò\s+(?:quan\s+trọng|then\s+chốt|cốt\s+lõi)\b"
    r"|\bThis\s+(?:enables|allows|ensures|facilitates|highlights)\b"
    r"|\bBy\s+[a-z]+ing\b[^.]{4,40},\s*(?:it|this|organizations|researchers)\s+(?:can|could|may)\b)",
    flags=re.IGNORECASE | re.UNICODE,
)

_VAGUE_HEDGE_RX = re.compile(
    r"\b(?:có\s+thể|góp\s+phần|tương\s+đối|khá\s+quan\s+trọng|đáng\s+kể|một\s+cách\s+hiệu\s+quả|"
    r"phần\s+nào|về\s+cơ\s+bản|might|could|potentially|significantly|effectively|plays\s+a\s+vital)\b",
    flags=re.IGNORECASE | re.UNICODE,
)

AXIS_LABELS: Dict[str, str] = {
    "lexicon": "Từ vựng & Quán ngữ AI",
    "structure": "Cấu trúc trình bày khuôn mẫu",
    "argument": "Lập luận thiếu dẫn chứng",
    "presentation": "Trình bày Markdown / Listicle",
    "rhythm": "Nhịp điệu đồng nhất",
    "cohesion": "Liên kết đoạn rập khuôn",
}


class AIDiscourseAnalyzer:
    """
    Phân tích diễn ngôn và cấu trúc toàn tài liệu theo 6 trục độc lập để phát hiện
    văn phong sinh bởi LLM ngay cả khi từng câu đơn lẻ đã được paraphrase nhẹ.
    """

    def analyze(
        self,
        text: str,
        sentences: List[Dict[str, Any]],
        ai_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        clean_text = (text or "").strip()
        words = re.findall(r"[A-Za-zÀ-ỹ0-9]+", clean_text)
        word_count = len(words)
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n+", clean_text) if len(p.strip()) >= 20]
        if len(paragraphs) <= 1 and "\n" in clean_text:
            paragraphs = [p.strip() for p in clean_text.split("\n") if len(p.strip()) >= 25]

        findings: List[Dict[str, Any]] = []

        # ------------------------------------------------------------------
        # 1. LEXICON: Quán ngữ AI & Cụm rào đón tổng quát
        # ------------------------------------------------------------------
        sig_hits: List[Tuple[str, str]] = []
        for rx in AI_SIGNATURE_VI_RXS:
            for m in rx.finditer(clean_text):
                sig_hits.append((m.group(0), clean_text[max(0, m.start() - 18):min(len(clean_text), m.end() + 35)].strip()))
        for rx in AI_SIGNATURE_EN_RXS:
            for m in rx.finditer(clean_text):
                sig_hits.append((m.group(0), clean_text[max(0, m.start() - 18):min(len(clean_text), m.end() + 35)].strip()))

        density_500 = len(sig_hits) * (500.0 / max(150, word_count))
        lexicon_score = min(100.0, round(density_500 * 19.0, 1))
        if sig_hits:
            uniq_phrases = list(dict.fromkeys(h[0].lower() for h in sig_hits))[:4]
            findings.append({
                "axis": "lexicon",
                "axis_label": AXIS_LABELS["lexicon"],
                "title": f"Mật độ quán ngữ AI cao ({len(sig_hits)} cụm rào đón / khung diễn ngôn)",
                "detail": f"Xuất hiện lặp lại các cụm đặc trưng của LLM như: {', '.join(uniq_phrases)}.",
                "severity": "HIGH" if lexicon_score >= 55 else "MEDIUM",
                "anchor_text": sig_hits[0][1][:90],
            })

        # ------------------------------------------------------------------
        # 2. STRUCTURE: Mở đoạn tuần tự & Danh sách đối xứng kiểu LLM
        # ------------------------------------------------------------------
        seq_hits = _SEQUENTIAL_MARKER_RX.findall(clean_text)
        colon_items = _COLON_LIST_ITEM_RX.findall(clean_text)
        para_starters = []
        for p in paragraphs:
            m = _PARAGRAPH_STARTER_RX.match(p)
            if m:
                para_starters.append((m.group(0).strip().lower(), p[:90]))

        struct_raw = 0.0
        if len(seq_hits) >= 3:
            struct_raw += min(45.0, len(seq_hits) * 11.0)
            findings.append({
                "axis": "structure",
                "axis_label": AXIS_LABELS["structure"],
                "title": f"Chuỗi liệt kê tuần tự máy móc ({len(seq_hits)} mốc 'Thứ nhất / Tiếp theo / Cuối cùng')",
                "detail": "Tổ chức ý theo trình tự tuyến tính đều đặn là mô thức sinh đoạn điển hình của LLM.",
                "severity": "MEDIUM",
                "anchor_text": (para_starters[0][1] if para_starters else clean_text[:90]),
            })
        if len(colon_items) >= 3:
            item_lengths = [len(b.split()) for _, b in colon_items]
            mean_len = sum(item_lengths) / max(1, len(item_lengths))
            std_len = math.sqrt(sum((x - mean_len) ** 2 for x in item_lengths) / max(1, len(item_lengths)))
            sym_bonus = 35.0 if mean_len >= 6 and (std_len / max(1.0, mean_len)) < 0.45 else 22.0
            struct_raw += sym_bonus
            sample_item = f"{colon_items[0][0]}: {colon_items[0][1]}"[:90]
            findings.append({
                "axis": "structure",
                "axis_label": AXIS_LABELS["structure"],
                "title": f"Cấu trúc liệt kê '[Khái niệm]: [Giải thích]' đối xứng ({len(colon_items)} mục)",
                "detail": "Các gạch đầu dòng có cấu trúc hai vế qua dấu hai chấm và độ dài đồng đều bất thường.",
                "severity": "HIGH" if len(colon_items) >= 4 else "MEDIUM",
                "anchor_text": sample_item,
            })
        if len(paragraphs) >= 3 and len(para_starters) >= max(2, int(len(paragraphs) * 0.45)):
            struct_raw += 28.0
        structure_score = min(100.0, round(struct_raw, 1))

        # ------------------------------------------------------------------
        # 3. ARGUMENT: Khẳng định tổng quát thiếu điểm neo thực nghiệm
        # ------------------------------------------------------------------
        grounding_hits = _EMPIRICAL_GROUNDING_RX.findall(clean_text)
        hedge_hits = _VAGUE_HEDGE_RX.findall(clean_text)
        long_prose_paras = [p for p in paragraphs if len(p.split()) >= 35]
        ungrounded_paras = [p for p in long_prose_paras if not _EMPIRICAL_GROUNDING_RX.search(p)]
        ungrounded_ratio = len(ungrounded_paras) / max(1, len(long_prose_paras))

        arg_raw = 0.0
        if long_prose_paras and ungrounded_ratio >= 0.7 and len(grounding_hits) <= 1:
            arg_raw += 42.0 * ungrounded_ratio
            findings.append({
                "axis": "argument",
                "axis_label": AXIS_LABELS["argument"],
                "title": "Lập luận tổng quát thiếu điểm neo định lượng / trích dẫn cụ thể",
                "detail": f"{len(ungrounded_paras)}/{len(long_prose_paras)} đoạn văn dài không chứa số liệu, phép đo hoặc tham chiếu học thuật.",
                "severity": "MEDIUM",
                "anchor_text": ungrounded_paras[0][:90],
            })
        hedge_density = len(hedge_hits) * (500.0 / max(150, word_count))
        if hedge_density >= 3.5:
            arg_raw += min(45.0, hedge_density * 6.0)
        argument_score = min(100.0, round(arg_raw, 1))

        # ------------------------------------------------------------------
        # 4. PRESENTATION: Dấu tích Markdown & Gạch ngang dài đồng loạt
        # ------------------------------------------------------------------
        md_hits = list(_MARKDOWN_RESIDUAL_RX.finditer(clean_text))
        em_dashes = clean_text.count("—") + len(re.findall(r"\s–\s", clean_text))
        pres_raw = 0.0
        if md_hits:
            pres_raw += min(60.0, len(md_hits) * 18.0)
            findings.append({
                "axis": "presentation",
                "axis_label": AXIS_LABELS["presentation"],
                "title": f"Còn dấu tích định dạng Markdown ({len(md_hits)} vị trí **in đậm** / ##)",
                "detail": "Ký hiệu Markdown thô là dấu hiệu phổ biến khi sao chép trực tiếp từ giao diện chat AI.",
                "severity": "HIGH",
                "anchor_text": md_hits[0].group(0).strip()[:90],
            })
        em_density = em_dashes * (500.0 / max(150, word_count))
        if em_density >= 2.0:
            pres_raw += min(45.0, em_density * 11.0)
            dash_idx = clean_text.find("—")
            if dash_idx < 0:
                dash_idx = clean_text.find(" – ")
            snippet = clean_text[max(0, dash_idx - 30):min(len(clean_text), dash_idx + 55)].strip() if dash_idx >= 0 else ""
            findings.append({
                "axis": "presentation",
                "axis_label": AXIS_LABELS["presentation"],
                "title": f"Lạm dụng dấu gạch ngang dài chèn vế giải thích ({em_dashes} lượt)",
                "detail": "Tần suất dùng dấu gạch ngang (—) cao hơn văn phong luận văn tiếng Việt thông thường.",
                "severity": "MEDIUM",
                "anchor_text": snippet[:90],
            })
        if len(colon_items) >= 3:
            pres_raw += min(30.0, len(colon_items) * 6.5)
        presentation_score = min(100.0, round(pres_raw, 1))

        # ------------------------------------------------------------------
        # 5. RHYTHM: Độ đồng đều nhịp đoạn & Lặp khung cú pháp câu
        # ------------------------------------------------------------------
        rhythm_raw = 0.0
        para_word_lens = [len(p.split()) for p in paragraphs if len(p.split()) >= 18]
        if len(para_word_lens) >= 3:
            p_mean = sum(para_word_lens) / len(para_word_lens)
            p_std = math.sqrt(sum((x - p_mean) ** 2 for x in para_word_lens) / len(para_word_lens))
            p_cv = p_std / max(1.0, p_mean)
            if p_cv < 0.22 and 40.0 <= p_mean <= 135.0:
                rhythm_raw += min(50.0, (0.26 - p_cv) * 210.0)
                findings.append({
                    "axis": "rhythm",
                    "axis_label": AXIS_LABELS["rhythm"],
                    "title": f"Độ dài các đoạn văn đồng đều bất thường (CV = {p_cv:.2f})",
                    "detail": "Các đoạn văn có số từ xấp xỉ nhau liên tiếp, ít biến thiên tự nhiên như người viết.",
                    "severity": "LOW",
                    "anchor_text": paragraphs[0][:90],
                })

        tpl_hits = list(_SYNTACTIC_TEMPLATE_RX.finditer(clean_text))
        tpl_density = len(tpl_hits) * (500.0 / max(150, word_count))
        if len(tpl_hits) >= 2:
            rhythm_raw += min(55.0, tpl_density * 14.0)
            findings.append({
                "axis": "rhythm",
                "axis_label": AXIS_LABELS["rhythm"],
                "title": f"Lặp khung cú pháp câu đặc trưng AI ({len(tpl_hits)} câu)",
                "detail": "Lặp lại mô thức 'Việc [V]... giúp...' hoặc '[Chủ thể] đóng vai trò then chốt...'.",
                "severity": "MEDIUM",
                "anchor_text": tpl_hits[0].group(0).strip()[:90],
            })
        sent_lens = [len((s.get("text") or "").split()) for s in (sentences or []) if len((s.get("text") or "").split()) >= 6]
        if len(sent_lens) >= 5:
            s_mean = sum(sent_lens) / len(sent_lens)
            s_std = math.sqrt(sum((x - s_mean) ** 2 for x in sent_lens) / len(sent_lens))
            s_cv = s_std / max(1.0, s_mean)
            if s_cv < 0.25:
                rhythm_raw += 22.0
        rhythm_score = min(100.0, round(rhythm_raw, 1))

        # ------------------------------------------------------------------
        # 6. COHESION: Lặp liên từ mở đầu đoạn & Khung dẫn nhập -> tổng kết
        # ------------------------------------------------------------------
        cohesion_raw = 0.0
        starter_counts = Counter(st for st, _ in para_starters)
        repeated_starters = [k for k, v in starter_counts.items() if v >= 2]
        if len(para_starters) >= 3:
            cohesion_raw += min(55.0, (len(para_starters) / max(1, len(paragraphs))) * 65.0)
        if repeated_starters:
            cohesion_raw += min(35.0, len(repeated_starters) * 18.0)
            findings.append({
                "axis": "cohesion",
                "axis_label": AXIS_LABELS["cohesion"],
                "title": f"Mở đầu nhiều đoạn bằng liên từ chuyển tiếp lặp lại ({', '.join(repeated_starters[:3])})",
                "detail": "Các đoạn văn nối tiếp nhau bằng chuỗi trạng từ liên kết khuôn mẫu thay vì mạch lập luận nội tại.",
                "severity": "MEDIUM",
                "anchor_text": para_starters[0][1][:90] if para_starters else "",
            })
        has_context_open = bool(paragraphs and re.search(r"(trong\s+bối\s+cảnh|ngày\s+nay|in\s+today's|in\s+recent\s+years)", paragraphs[0], re.IGNORECASE))
        has_template_close = bool(paragraphs and re.search(r"^(?:Tóm\s+lại|Nhìn\s+chung|Tổng\s+kết\s+lại|In\s+conclusion|Overall|To\s+summarize)", paragraphs[-1], re.IGNORECASE))
        if len(paragraphs) >= 3 and has_context_open and has_template_close:
            cohesion_raw += 25.0
        cohesion_score = min(100.0, round(cohesion_raw, 1))

        axes: Dict[str, float] = {
            "lexicon": lexicon_score,
            "structure": structure_score,
            "argument": argument_score,
            "presentation": presentation_score,
            "rhythm": rhythm_score,
            "cohesion": cohesion_score,
        }

        # Bảo vệ chống dương tính giả trên văn bản ngắn (< 150 từ)
        if word_count < 150:
            scale = 0.6
            axes = {k: round(v * scale, 1) for k, v in axes.items()}

        weights = {
            "lexicon": 0.24,
            "structure": 0.20,
            "argument": 0.22,
            "presentation": 0.14,
            "rhythm": 0.10,
            "cohesion": 0.10,
        }
        discourse_ai_score = round(sum(axes[k] * weights[k] for k in weights), 1)

        if discourse_ai_score >= 60.0:
            verdict = "Dấu hiệu diễn ngôn AI rõ rệt trên nhiều trục cấu trúc & từ vựng"
        elif discourse_ai_score >= 38.0:
            verdict = "Có dấu hiệu pha trộn văn phong khuôn mẫu AI ở mức trung bình"
        else:
            verdict = "Cấu trúc diễn ngôn và mạch lập luận tự nhiên, mang dấu ấn cá nhân"

        top_axes = sorted(axes.items(), key=lambda kv: kv[1], reverse=True)
        top_desc = ", ".join(f"{AXIS_LABELS[k]} ({v:.0f}/100)" for k, v in top_axes[:2] if v >= 20)
        summary = (
            f"Chỉ số diễn ngôn AI đạt {discourse_ai_score:.1f}/100"
            + (f" — nổi bật ở: {top_desc}." if top_desc else " — không ghi nhận cấu trúc rập khuôn đáng kể.")
        )

        # Kết hợp tín hiệu câu đơn lẻ từ ai_result nếu cần thống nhất mô tả
        base_sent_ai = float((ai_result or {}).get("ai_percentage", 0.0) or 0.0)

        return {
            "discourse_ai_score": discourse_ai_score,
            "sentence_ai_baseline": base_sent_ai,
            "axes": axes,
            "axis_labels": AXIS_LABELS,
            "findings": findings[:25],
            "verdict": verdict,
            "summary": summary,
            "word_count": word_count,
        }


discourse_analyzer = AIDiscourseAnalyzer()
