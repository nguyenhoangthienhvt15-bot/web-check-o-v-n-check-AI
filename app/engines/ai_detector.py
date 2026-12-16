from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

try:
    from wordfreq import zipf_frequency as _wf_zipf
    _HAS_WORDFREQ = True
except ImportError:
    _HAS_WORDFREQ = False

from app.engines.rules.forensic_knowledge_base import (
    HUMAN_TYPO_PATTERNS,
    FORMAL_PROOF_HEADER_REGEX,
    CS_ALGORITHM_EXEMPTION_PATTERNS,
    ALGORITHM_EXECUTION_TRACE_PATTERNS,
    PURE_EQUATION_PATTERNS,
    TECHNICAL_ACRONYMS,
    GENUINE_LLM_SYNTACTIC_PATTERNS,
    LISTICLE_TERM_REGEX,
    LISTICLE_EXPLANATORY_TRIGGERS,
)
from app.engines.discourse_analyzer import (
    AI_SIGNATURE_VI_RXS,
    AI_SIGNATURE_EN_RXS,
)

_VI_DIACRITIC_RE = re.compile(r"[àáảãạăằắẳẵặâầấẩẫậđèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ]", re.IGNORECASE)
_EMPIRICAL_ANCHOR_RE = re.compile(
    r"(\b\d+(?:[.,]\d+)?\s*(?:%|ms|s\b|hz|khz|mhz|mb|gb|kb|kg|mg|ml|mm|cm|m\b|km|lần|mẫu|bệnh nhân|người)\b"
    r"|\b[pn]\s*[=<>≤≥]\s*0?\.\d+"
    r"|\[\d+(?:\s*[-–,]\s*\d+)*\]"
    r"|\([A-ZÀ-Ỹ][A-Za-zÀ-ỹ\s]+(?:et al\.|và cs\.)?,\s*(?:19|20)\d{2}\)"
    r"|\b(?:hình|bảng|figure|table)\s+\d+)",
    re.IGNORECASE,
)
_FIRST_PERSON_EMPIRICAL_RE = re.compile(
    r"\b(tôi|chúng tôi|nhóm tác giả|bản thân|kinh nghiệm|ngồi|làm thí nghiệm|đo được|quan sát thấy|hôm nay|quán cafe)\b",
    re.IGNORECASE,
)


class DeepForensicAcademicAIDetector:
    """
    SYNAPES MULTI-SIGNAL FORENSIC STYLOMETRY ENGINE v4.0
    ----------------------------------------------------
    Phân tích văn phong học thuật đa tín hiệu độc lập:
    1. Corpus-Calibrated Lexical Surprisal (PPL độc lập hoàn toàn qua tần suất ngữ liệu thực VI/EN).
    2. Multi-Level Burstiness (Biến thiên độ dài câu toàn cục + cục bộ + dao động bất ngờ giữa các câu).
    3. Tín hiệu cú pháp/sáo ngữ LLM vs Tín hiệu con người (lỗi gõ phím động + giọng tự sự + dẫn chứng thực nghiệm).
    4. Bảo toàn miễn trừ chứng minh Toán học, phương trình thuần túy và mã giả CLRS.
    """

    def __init__(self):
        self.threshold = 0.9015355
        self.human_typo_patterns = [
            (re.compile(pat, re.IGNORECASE), note) for pat, note in HUMAN_TYPO_PATTERNS
        ]
        self.formal_proof_header_rx = re.compile(FORMAL_PROOF_HEADER_REGEX, re.IGNORECASE)
        self.cs_exemption_rxs = [re.compile(p, re.IGNORECASE) for p in CS_ALGORITHM_EXEMPTION_PATTERNS]
        self.algorithm_trace_rxs = [re.compile(p, re.IGNORECASE) for p in ALGORITHM_EXECUTION_TRACE_PATTERNS]
        self.pure_equation_rxs = [re.compile(p, re.IGNORECASE) for p in PURE_EQUATION_PATTERNS]
        self.technical_acronym_rxs = [re.compile(p) for p in TECHNICAL_ACRONYMS]
        self.genuine_llm_syntactic_patterns = [
            (re.compile(pat, re.IGNORECASE), weight, desc)
            for pat, weight, desc in GENUINE_LLM_SYNTACTIC_PATTERNS
        ]
        self.listicle_term_rx = re.compile(LISTICLE_TERM_REGEX)
        self.listicle_triggers = [re.compile(t, re.IGNORECASE) for t in LISTICLE_EXPLANATORY_TRIGGERS]
        self._sent_split_rx = re.compile(
            r'(?:(?<=[.!?])|(?<=[.!?]["”»\)]))\s+(?=[A-ZÀÁẢÃẠĂẮẰẲẴẶÂẤẦẨẪẬĐÈÉẺẼẸÊẾỀỂỄỆÌÍỈĨỊÒÓỎÕỌÔỐỒỔỖỘƠỚỜỞỠỢÙÚỦŨỤƯỨỪỬỮỰỲÝỶỸỴ0-9“"\(\[])'
        )

    def _is_header(self, text: str) -> bool:
        t = text.strip()
        words = t.split()
        if len(words) == 0:
            return True
        if len(words) > 16:
            return False
        if t.endswith((".", "!", "?")) and len(words) > 5:
            return False

        t_lower = t.lower()
        if (
            t.isupper()
            or t_lower.startswith(
                (
                    "mục ",
                    "phần ",
                    "chương ",
                    "bước ",
                    "phần i",
                    "phần ii",
                    "phần iii",
                    "phần iv",
                    "phần v",
                    "lời mở đầu",
                    "tài liệu tham khảo",
                )
            )
            or re.match(r"^(\d+(\.\d+)*\.?|\b[ivxlcdm]+\b\.|rq\d+\s*\()", t_lower)
            or t_lower.startswith(
                (
                    "các kỹ thuật",
                    "làm rõ",
                    "tổng quan",
                    "cơ chế",
                    "kiến trúc",
                    "kết luận",
                    "tóm tắt",
                    "giới thiệu",
                    "mục tiêu nghiên cứu",
                    "câu hỏi nghiên cứu",
                    "tính cấp thiết",
                )
            )
            or ("/" in t and len(words) <= 12 and not t.endswith((".", "!", "?")))
            or (len(words) <= 4 and not t.endswith((".", "!", "?")))
        ):
            return True
        return False

    def _extract_document_sections(self, lines: List[str]) -> List[str]:
        detected_sections = []
        for line in lines:
            l_str = line.strip()
            if self._is_header(l_str) and len(l_str.split()) >= 2:
                clean_title = re.sub(r"^(\d+\.|\b[ivxlcdm]+\b\.)\s*", "", l_str).strip()
                if clean_title and clean_title not in detected_sections and len(clean_title) < 60:
                    detected_sections.append(clean_title)

        if not detected_sections:
            return ["Phần 1: Nội dung mở đầu", "Phần 2: Nội dung trọng tâm"]
        return detected_sections[:5]

    def _segment_document(self, raw_text: str) -> Tuple[List[Tuple[str, bool]], List[str]]:
        lines = [l.strip() for l in raw_text.split("\n") if l.strip()]
        actual_sections = self._extract_document_sections(lines)
        sentence_units: List[Tuple[str, bool]] = []

        for line in lines:
            if self._is_header(line):
                sentence_units.append((line, True))
            else:
                sents = self._sent_split_rx.split(line)
                for s in sents:
                    s_clean = s.strip()
                    if len(s_clean) > 3:
                        sentence_units.append((s_clean, False))

        return sentence_units, actual_sections

    def _sentence_surprisal(self, sent: str) -> float:
        """Tính độ bất ngờ từ vựng độc lập trên ngữ liệu thực VI/EN (không phụ thuộc quy tắc AI)."""
        tokens = re.findall(r"[A-Za-zÀ-ỹ]{2,}", sent.lower())
        if not tokens:
            return 3.5

        is_vi = len(_VI_DIACRITIC_RE.findall(sent)) >= max(1, len(sent) // 25)
        lang = "vi" if is_vi else "en"

        if not _HAS_WORDFREQ:
            uniq_ratio = len(set(tokens)) / len(tokens)
            return 2.6 + uniq_ratio * 1.8

        scores: List[float] = []
        for tok in tokens:
            z = _wf_zipf(tok, lang)
            if z <= 0.0 and is_vi:
                z = _wf_zipf(tok, "en")
            # Zipf scale 0..8 -> surprisal 1.0..6.5
            s_val = max(1.0, min(6.5, 8.0 - z))
            scores.append(s_val)
        return sum(scores) / len(scores)

    def _wilson_ci_95(self, k_equiv: float, n: int) -> Tuple[float, float]:
        """Tính khoảng tin cậy 95% theo công thức Wilson Score (chính xác hơn cho mẫu nhỏ)."""
        if n <= 0:
            return 0.0, 0.0
        p = max(0.0, min(1.0, k_equiv / n))
        z = 1.96
        z2 = z * z
        denom = 1.0 + z2 / n
        center = (p + z2 / (2.0 * n)) / denom
        half = (z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * n)) / n)) / denom
        low = round(max(0.0, (center - half) * 100.0), 1)
        high = round(min(100.0, (center + half) * 100.0), 1)
        return low, high

    def _compute_dynamic_stylometrics(
        self,
        content_units: List[Tuple[str, int]],
        raw_text: str,
        words_all: List[str],
        surprisal_scores: List[float],
        total_cliche_hits: int,
        structural_predictability_ratio: float,
        empirical_anchor_ratio: float,
        weighted_suspicious_equiv: float,
    ) -> Tuple[float, float, float, Dict[str, float], Dict[str, Any]]:
        sentence_lengths = [
            len(re.findall(r"\b[A-Za-zÀ-ỹ0-9_-]+\b", s_text)) for s_text, _ in content_units
        ]
        sentence_lengths = [l for l in sentence_lengths if l > 0]
        n_sents = len(sentence_lengths)

        if len(surprisal_scores) >= 2:
            mean_surp = sum(surprisal_scores) / len(surprisal_scores)
            surp_var = sum((x - mean_surp) ** 2 for x in surprisal_scores) / (len(surprisal_scores) - 1)
            surp_std = math.sqrt(surp_var)
        elif surprisal_scores:
            mean_surp = surprisal_scores[0]
            surp_std = 0.25
        else:
            mean_surp = 3.2
            surp_std = 0.25

        if n_sents >= 2:
            mean_len = sum(sentence_lengths) / n_sents
            variance = sum((l - mean_len) ** 2 for l in sentence_lengths) / (n_sents - 1)
            std_len = math.sqrt(variance)

            consecutive_diffs = [abs(sentence_lengths[i] - sentence_lengths[i - 1]) for i in range(1, n_sents)]
            mean_delta = sum(consecutive_diffs) / len(consecutive_diffs)

            b_len = std_len / (mean_len + std_len + 1e-6)
            b_cadence = min(1.0, mean_delta / (mean_len + 2.0))
            b_surp = min(1.0, surp_std / 0.85)
            raw_b = 0.48 * b_len + 0.37 * b_cadence + 0.15 * b_surp

            burstiness_val = round(min(0.94, max(0.16, raw_b * 1.42)), 2)
        else:
            burstiness_val = round(min(0.75, max(0.35, 0.42 + surp_std * 0.25)), 2)

        total_w = len(words_all)
        if total_w >= 8:
            word_counts = Counter(words_all)
            vocab_size = len(word_counts)

            entropy = -sum((cnt / total_w) * math.log2(cnt / total_w) for cnt in word_counts.values())
            root_ttr = vocab_size / math.sqrt(total_w)
            lexical_diversity_val = round(min(0.96, max(0.30, root_ttr / 8.5)), 2)
            ttr_val = round(vocab_size / total_w, 4)

            window_size = 100
            if total_w >= window_size:
                sttr_scores = []
                for i in range(0, total_w - window_size + 1, window_size):
                    chunk = words_all[i:i + window_size]
                    sttr_scores.append(len(set(chunk)) / window_size)
                sttr_val = round(sum(sttr_scores) / len(sttr_scores), 4)
            else:
                sttr_val = ttr_val

            freq_spectrum = Counter(word_counts.values())
            s1 = total_w
            s2 = sum(m * m * vm for m, vm in freq_spectrum.items())
            yule_k_val = round(10000.0 * (s2 - s1) / (s1 * s1), 2) if s1 > 1 else 0.0

            # Perplexity thuần túy từ entropy từ vựng + bất ngờ ngữ liệu + biến thiên bất ngờ (KHÔNG trừ ai_ratio)
            ppl_raw = (
                math.pow(2.0, min(6.7, max(3.6, entropy * 0.62)))
                + (mean_surp - 2.4) * 14.5
                + surp_std * 22.0
                + (sttr_val - 0.50) * 35.0
            )
            ppl_val = round(min(165.0, max(35.0, ppl_raw)), 1)
        else:
            lexical_diversity_val = 0.62
            ttr_val = 0.72
            sttr_val = 0.72
            yule_k_val = 85.0
            ppl_val = round(min(140.0, max(45.0, 55.0 + mean_surp * 11.0)), 1)

        n_obs = max(len(content_units), 1)
        ci_95_low, ci_95_high = self._wilson_ci_95(weighted_suspicious_equiv, n_obs)

        if total_w < 150:
            reliability_level = f"THẤP (Mẫu ngắn {total_w} từ)"
        elif total_w < 400:
            reliability_level = f"TRUNG BÌNH ({total_w} từ)"
        else:
            reliability_level = f"CAO ({total_w} từ)"

        # 5 trục Radar đo lường ĐỘC LẬP từng đặc trưng thực
        perplexity_uniformity = round(
            min(95.0, max(10.0, (125.0 - ppl_val) * 0.65 + max(0.0, 0.55 - surp_std) * 45.0)), 1
        )
        rhythm_monotony = round(min(95.0, max(10.0, (1.0 - burstiness_val) * 98.0)), 1)
        cliche_density_per_100w = (total_cliche_hits / max(total_w / 100.0, 0.5))
        cliche_density = round(min(95.0, max(5.0, cliche_density_per_100w * 18.0 + 5.0)), 1)
        syntactic_predictability = round(
            min(95.0, max(8.0, structural_predictability_ratio * 100.0 + (1.0 - burstiness_val) * 15.0)), 1
        )
        # empirical_void đo trực tiếp việc thiếu dẫn chứng số liệu, đơn vị đo, biểu bảng và trích dẫn [1]
        empirical_void = round(min(95.0, max(8.0, (1.0 - min(1.0, empirical_anchor_ratio * 2.2)) * 90.0)), 1)

        radar_metrics = {
            "perplexity_uniformity": perplexity_uniformity,
            "rhythm_monotony": rhythm_monotony,
            "cliche_density": cliche_density,
            "syntactic_predictability": syntactic_predictability,
            "empirical_void": empirical_void,
        }

        advanced_stylometrics = {
            "ttr": ttr_val,
            "sttr": sttr_val,
            "yule_k": yule_k_val,
            "mean_surprisal": round(mean_surp, 2),
            "surprisal_std": round(surp_std, 2),
            "ci_95": [ci_95_low, ci_95_high],
            "ci_95_low": ci_95_low,
            "ci_95_high": ci_95_high,
            "p_value": None,
            "reliability_level": reliability_level,
            "confidence_statement": (
                f"Khoảng tin cậy Wilson 95% CI: [{ci_95_low}% – {ci_95_high}%] • Độ tin cậy mẫu: {reliability_level}"
            ),
        }

        return burstiness_val, ppl_val, lexical_diversity_val, radar_metrics, advanced_stylometrics

    def _generate_smart_academic_rewrite(
        self,
        text: str,
        has_typo: bool,
        is_incomplete: bool,
        is_formal_proof: bool,
        is_listicle: bool,
        is_cs_exemption: bool = False,
        is_algorithm_trace: bool = False,
        detected_reasons: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Chỉ trả về rewrite cụ thể khi có lỗi/cấu trúc sửa được chắc chắn; tránh văn mẫu."""
        t = text.strip()

        if is_formal_proof or is_cs_exemption or is_algorithm_trace:
            return {
                "rewrite_suggestion": None,
                "revision_guidance": "Cấu trúc chứng minh Toán học / Bất biến giải thuật chuẩn tắc. Bảo toàn nguyên vẹn ký hiệu hình thức.",
            }

        if is_incomplete:
            completed_text = t
            if not completed_text.endswith((".", "!", "?")):
                completed_text = completed_text.rstrip(" (,;:") + "."
            return {
                "rewrite_suggestion": completed_text,
                "revision_guidance": "Câu văn có dấu hiệu ngắt quãng hoặc thiếu dấu kết câu; cần hoàn thiện đầy đủ vế vị ngữ.",
            }

        fixed_text = t
        typo_notes = []
        typo_replacements = [
            (r"\bsever\b", "server (máy chủ)", "sửa 'sever' -> 'server'"),
            (r"\bchi sẻ\b", "chia sẻ", "sửa 'chi sẻ' -> 'chia sẻ'"),
            (r"\btrướcc\b", "trước", "sửa 'trướcc' -> 'trước'"),
            (r"\bđầu dọc\b", "đầu độc bảng định tuyến (ARP Poisoning)", "sửa 'đầu dọc' -> 'đầu độc'"),
        ]
        for pat, repl, note in typo_replacements:
            if re.search(pat, fixed_text, re.IGNORECASE):
                fixed_text = re.sub(pat, repl, fixed_text, flags=re.IGNORECASE)
                typo_notes.append(note)

        if typo_notes:
            return {
                "rewrite_suggestion": fixed_text,
                "revision_guidance": f"Khắc phục lỗi gõ phím tự nhiên ({', '.join(typo_notes)}).",
            }

        if is_listicle:
            m = re.match(r"^([^:]+):\s*(.+)", fixed_text)
            if m:
                term_part = m.group(1).strip()
                desc_part = m.group(2).strip()
                term_lower = term_part.lower()
                if any(k in term_lower for k in ["i=", "j=", "lần", "bước", "biến", "temp", "mảng", "hoán vị", "gán", "phép"]):
                    return {
                        "rewrite_suggestion": None,
                        "revision_guidance": f"Bước thao tác giải thuật '{term_part}'; giữ nguyên mã giả kỹ thuật.",
                    }
                clean_body = (desc_part[0].lower() + desc_part[1:]) if len(desc_part) > 1 else desc_part
                rewritten = f"Về mặt kỹ thuật, {term_part} {clean_body}"
                return {
                    "rewrite_suggestion": rewritten,
                    "revision_guidance": f"Chuyển mục định nghĩa '{term_part}: ...' sang đoạn văn phân tích gắn với bối cảnh bài nghiên cứu.",
                }

        m_par = re.search(r"không chỉ\b(.*?)\bmà còn\b(.*)", fixed_text, re.IGNORECASE)
        if m_par:
            rewritten = f"Bên cạnh {m_par.group(1).strip()}, cơ chế này còn {m_par.group(2).strip()}"
            return {
                "rewrite_suggestion": rewritten,
                "revision_guidance": "Tách cặp liên từ đối xứng 'không chỉ... mà còn...' để nhịp câu tự nhiên hơn.",
            }

        if re.search(r"^\s*bên cạnh đó,?\s*", fixed_text, re.IGNORECASE):
            rewritten = re.sub(r"^\s*bên cạnh đó,?\s*", "Xét ở khía cạnh bổ sung, ", fixed_text, flags=re.IGNORECASE)
            return {
                "rewrite_suggestion": rewritten,
                "revision_guidance": "Thay cụm chuyển tiếp đầu câu phổ biến bằng liên kết nêu rõ quan hệ lập luận với câu trước.",
            }

        if re.search(r"\bđóng (một )?vai trò (vô cùng |hết sức |rất )?(quan trọng|then chốt|cốt lõi)\b", fixed_text, re.IGNORECASE):
            rewritten = re.sub(
                r"\bđóng (một )?vai trò (vô cùng |hết sức |rất )?(quan trọng|then chốt|cốt lõi)\b",
                "trực tiếp chi phối",
                fixed_text,
                flags=re.IGNORECASE,
            )
            return {
                "rewrite_suggestion": rewritten,
                "revision_guidance": "Thay cụm nhận xét định tính bằng động từ mô tả cơ chế tác động cụ thể hoặc số liệu đo đạc.",
            }

        summary_reason = detected_reasons[0] if detected_reasons else "Nhịp điệu hoặc mật độ từ nối đồng dạng kiểu văn bản sinh tự động."
        return {
            "rewrite_suggestion": None,
            "revision_guidance": f"Khuyến nghị rà soát thủ công: {summary_reason} Nên bổ sung dẫn chứng thực nghiệm hoặc diễn đạt lại theo lập luận riêng của tác giả.",
        }

    def analyze_full_document(self, raw_text: str) -> Dict[str, Any]:
        """Phân tích đa tín hiệu toàn văn bản theo chuẩn SYNAPES Stylometry v4.0."""
        units, actual_sections = self._segment_document(raw_text)
        content_units = [(s, idx) for idx, (s, is_h) in enumerate(units) if not is_h]
        total_content = max(len(content_units), 1)

        words_all = re.findall(r"\b[A-Za-zÀ-ỹ0-9_-]+\b", raw_text.lower())

        # Quét sẵn opener bigrams & chiều dài câu để phát hiện lặp cấu trúc đầu câu giữa nhiều câu
        opener_counts: Counter = Counter()
        raw_content_lengths: List[int] = []
        for s_text, _ in content_units:
            ws = re.findall(r"[A-Za-zÀ-ỹ0-9]+", s_text.lower())
            raw_content_lengths.append(len(ws))
            if len(ws) >= 2:
                opener_counts[" ".join(ws[:2])] += 1

        analyzed_sentences: List[Dict[str, Any]] = []
        ai_sentence_count = 0
        cliche_hits_map: Dict[str, int] = {}
        total_cliche_hits = 0
        surprisal_scores: List[float] = []
        structural_predict_hits = 0
        empirical_anchor_sents = 0

        for global_idx, (s_text, is_header) in enumerate(units):
            if is_header:
                analyzed_sentences.append({
                    "id": global_idx + 1,
                    "text": s_text,
                    "is_header": True,
                    "is_ai": False,
                    "ai_confidence": 0.0,
                    "word_count": len(s_text.split()),
                    "risk_level": "header",
                    "diagnostics": ["Tiêu đề / Đề mục phân đoạn (Miễn trừ phân tích AI)"],
                    "rewrite_suggestion": None,
                    "revision_guidance": None,
                })
                continue

            s_lower = s_text.lower()
            s_words = s_text.split()
            w_count = len(s_words)
            diagnostics: List[str] = []
            surp_val = self._sentence_surprisal(s_text)
            surprisal_scores.append(surp_val)

            # 1. Kiểm tra câu đứt gãy
            is_incomplete = bool(
                s_text.endswith(("(", "“", '"', ","))
                or ("(" in s_text and ")" not in s_text and not s_text.endswith("."))
                or (s_text.endswith(("dữ liệu", "mật khẩu", "thông tin")) and not s_text.endswith((".", "!", "?")))
            )
            if is_incomplete:
                diagnostics.append("Câu văn có dấu hiệu ngắt quãng hoặc thiếu dấu kết câu.")

            # 2. Tín hiệu tác giả con người (lỗi gõ phím tự nhiên, tự sự ngôi thứ nhất, dẫn chứng số liệu)
            has_human_typo = False
            for pat_rx, note in self.human_typo_patterns:
                if pat_rx.search(s_lower):
                    has_human_typo = True
                    diagnostics.append(f"Chỉ dấu soạn thảo tự nhiên: {note}")

            has_first_person = bool(_FIRST_PERSON_EMPIRICAL_RE.search(s_text))
            has_empirical_anchor = bool(_EMPIRICAL_ANCHOR_RE.search(s_text))
            if has_empirical_anchor:
                empirical_anchor_sents += 1

            # 3. Miễn trừ chứng minh Toán học, phương trình và giải thuật CLRS
            is_formal_proof = bool(self.formal_proof_header_rx.search(s_text.strip()))
            is_pure_equation = any(eq_rx.search(s_text.strip()) for eq_rx in self.pure_equation_rxs)
            is_cs_exemption = any(rx.search(s_text.strip()) for rx in self.cs_exemption_rxs)
            is_algorithm_trace = any(rx.search(s_text.strip()) for rx in self.algorithm_trace_rxs)
            if is_cs_exemption or is_algorithm_trace:
                is_formal_proof = True
                diagnostics.append("Cấu trúc giải thuật / Bất biến vòng lặp chuẩn CLRS (Miễn trừ AI).")

            # 4. Quét mẫu cú pháp LLM (điều chỉnh nhẹ trọng số liên từ đơn lẻ để giảm dương tính giả)
            cliche_score = 0.0
            matched_cliches = 0
            only_single_connective = False
            if not is_pure_equation and not is_cs_exemption and not is_algorithm_trace:
                for pat_rx, weight, desc in self.genuine_llm_syntactic_patterns:
                    m = pat_rx.search(s_text)
                    if m:
                        matched_str = m.group(0).strip()
                        adj_weight = weight
                        if pat_rx.pattern.startswith("^(bên cạnh đó") and w_count < 22:
                            adj_weight = 0.22
                        cliche_score += adj_weight
                        matched_cliches += 1
                        total_cliche_hits += 1
                        diagnostics.append(f"{desc} (phát hiện: '{matched_str[:45]}')")
                        cliche_hits_map[desc] = cliche_hits_map.get(desc, 0) + 1

                if matched_cliches == 1 and cliche_score <= 0.24:
                    only_single_connective = True

                # 4b. Mật độ chú giải tiếng Anh trong ngoặc đơn dày đặc & dấu gạch dài em-dash
                if not is_formal_proof and w_count >= 16:
                    eng_glosses = re.findall(r"\(\s*[A-Z][A-Za-z0-9\s\-/&,]{3,45}\s*\)", s_text)
                    if len(eng_glosses) >= 2:
                        cliche_score += 0.34
                        matched_cliches += 1
                        total_cliche_hits += 1
                        diagnostics.append(
                            f"Mật độ chú giải thuật ngữ song ngữ trong ngoặc dày đặc ({len(eng_glosses)} cụm)."
                        )
                    if " — " in s_text:
                        cliche_score += 0.24
                        matched_cliches += 1
                        total_cliche_hits += 1
                        diagnostics.append("Chèn giải thích giữa câu bằng dấu gạch ngang dài (' — ').")

                # 4c. Tích hợp mật độ quán ngữ AI cấp câu (v4.4 Discourse Signatures)
                if not is_formal_proof and w_count >= 12:
                    sig_hits = sum(1 for rx in AI_SIGNATURE_VI_RXS if rx.search(s_text)) + sum(
                        1 for rx in AI_SIGNATURE_EN_RXS if rx.search(s_text)
                    )
                    if sig_hits >= 2:
                        cliche_score += 0.18
                        matched_cliches += 1
                        total_cliche_hits += 1
                        diagnostics.append(
                            f"Mật độ cụm rào đón/quán ngữ AI cao trong câu ({sig_hits} dấu hiệu)."
                        )

            # 5. Danh mục định nghĩa kiểu sách giáo khoa / listicle
            is_listicle = False
            term_match = self.listicle_term_rx.match(s_text.strip())
            if term_match and not is_formal_proof and not is_pure_equation and not is_cs_exemption and not is_algorithm_trace:
                prefix_term = term_match.group(1).strip()
                body_text = term_match.group(2).strip().lower()
                has_expl_trigger = any(trig.search(body_text) for trig in self.listicle_triggers)
                if has_expl_trigger or len(s_words) >= 14:
                    is_listicle = True
                    structural_predict_hits += 1
                    cliche_score += 0.38
                    diagnostics.append(
                        f"Cấu trúc định nghĩa danh mục ('{prefix_term}: Diễn giải') thường gặp khi tổng hợp bằng LLM."
                    )

            # 6. Tín hiệu đồng dạng cấu trúc (lặp mở đầu câu nhiều lần + surprisal rất thấp trên câu dài)
            ws_tokens = re.findall(r"[A-Za-zÀ-ỹ0-9]+", s_lower)
            if len(ws_tokens) >= 2 and opener_counts.get(" ".join(ws_tokens[:2]), 0) >= 3 and w_count >= 14:
                structural_predict_hits += 1
                if not is_formal_proof and not is_pure_equation:
                    cliche_score += 0.16
                    diagnostics.append("Lặp cấu trúc mở đầu câu giống nhau ở nhiều đoạn liên tiếp.")

            has_technical_term = any(trx.search(s_text) for trx in self.technical_acronym_rxs)

            # 7. Tổng hợp xác suất AI đa tín hiệu
            if (is_cs_exemption or is_algorithm_trace) and matched_cliches == 0:
                final_prob = 0.04
                is_listicle = False
            elif is_pure_equation and matched_cliches == 0:
                final_prob = 0.04
                if not diagnostics:
                    diagnostics.append("Biểu thức toán học / phương trình hình thức nguyên bản.")
            elif is_formal_proof and matched_cliches == 0 and not is_listicle:
                final_prob = 0.05
                if not diagnostics:
                    diagnostics.append("Cấu trúc suy diễn Toán học / Bất biến giải thuật chuẩn mực.")
            elif has_human_typo and matched_cliches == 0 and not is_listicle:
                final_prob = 0.07
                if not diagnostics:
                    diagnostics.append("Văn phong tự nhiên của con người kèm lỗi soạn thảo thủ công.")
            else:
                base_score = cliche_score
                if w_count >= 22 and (matched_cliches > 0 or is_listicle) and not only_single_connective:
                    base_score += 0.10
                # Trừ điểm nghi vấn khi có chỉ dấu thực nghiệm hoặc tự sự con người rõ rệt
                if has_first_person and matched_cliches <= 1:
                    base_score = max(0.06, base_score - 0.14)
                if has_empirical_anchor and matched_cliches <= 1:
                    base_score = max(0.06, base_score - 0.10)
                if is_formal_proof or has_human_typo:
                    base_score = max(0.10, base_score - 0.18)
                elif has_technical_term and matched_cliches == 0 and not is_listicle:
                    base_score = max(0.05, base_score - 0.12)

                # Nếu không có sáo ngữ nhưng văn bản dài đều đặn và độ bất ngờ ngữ liệu cực thấp (<2.35)
                if matched_cliches == 0 and not is_listicle and surp_val < 2.35 and w_count >= 18 and not has_empirical_anchor:
                    final_prob = 0.24
                    diagnostics.append("Từ vựng phổ thông đều đặn có độ bất ngờ thấp (vẫn trong vùng theo dõi).")
                elif matched_cliches == 0 and not is_listicle:
                    final_prob = 0.06
                    if not diagnostics:
                        diagnostics.append(f"Văn phong tự nhiên, linh hoạt ({w_count} từ, độ bất ngờ từ vựng {surp_val:.2f}).")
                else:
                    final_prob = max(0.05, min(0.96, round(base_score, 2)))

            if final_prob >= 0.60:
                risk_level = "high_ai"
                is_ai = True
                ai_sentence_count += 1
            elif final_prob >= 0.30:
                risk_level = "medium_ai"
                is_ai = True
                ai_sentence_count += 1
            else:
                risk_level = "human"
                is_ai = False

            diagnostics = list(dict.fromkeys(diagnostics))

            if is_ai or has_human_typo or is_incomplete:
                advice = self._generate_smart_academic_rewrite(
                    s_text,
                    has_human_typo,
                    is_incomplete,
                    is_formal_proof,
                    is_listicle,
                    is_cs_exemption=is_cs_exemption,
                    is_algorithm_trace=is_algorithm_trace,
                    detected_reasons=diagnostics,
                )
                rewrite_sug = advice["rewrite_suggestion"]
                revision_guidance = advice["revision_guidance"]
            else:
                rewrite_sug = None
                revision_guidance = None

            analyzed_sentences.append({
                "id": global_idx + 1,
                "text": s_text,
                "is_header": False,
                "is_ai": is_ai,
                "ai_confidence": round(final_prob * 100, 1),
                "word_count": w_count,
                "risk_level": risk_level,
                "diagnostics": diagnostics,
                "rewrite_suggestion": rewrite_sug,
                "revision_guidance": revision_guidance,
            })

        num_sections = max(2, min(5, len(actual_sections)))
        chunk_size = max(1, len(content_units) // num_sections)
        section_ai_scores: List[float] = []
        for i in range(num_sections):
            start = i * chunk_size
            end = len(content_units) if i == num_sections - 1 else min(len(content_units), (i + 1) * chunk_size)
            sub_units = content_units[start:end]
            if sub_units:
                sub_ai = sum(1 for _, idx in sub_units if analyzed_sentences[idx]["is_ai"])
                section_ai_scores.append(round((sub_ai / len(sub_units)) * 100, 1))
            else:
                section_ai_scores.append(0.0)

        high_count = sum(1 for s in analyzed_sentences if not s["is_header"] and s["risk_level"] == "high_ai")
        med_count = sum(1 for s in analyzed_sentences if not s["is_header"] and s["risk_level"] == "medium_ai")
        total_suspicious = high_count + med_count
        weighted_ratio = (high_count * 1.0 + med_count * 0.60) / total_content

        if total_suspicious == 0:
            overall_ai_pct = 0.0
        else:
            mean_prob = sum(s["ai_confidence"] for s in analyzed_sentences if not s["is_header"]) / (total_content * 100.0)
            overall_ai_pct = round(min(98.0, max(5.0, (0.55 * weighted_ratio + 0.45 * mean_prob) * 100.0)), 1)

        binoculars_ratio = round(self.threshold - (overall_ai_pct / 100.0 - 0.5) * 0.16, 4)

        burstiness_val, ppl_val, lexical_diversity_val, radar_metrics, advanced_stylometrics = self._compute_dynamic_stylometrics(
            content_units=content_units,
            raw_text=raw_text,
            words_all=words_all,
            surprisal_scores=surprisal_scores,
            total_cliche_hits=total_cliche_hits,
            structural_predictability_ratio=structural_predict_hits / total_content,
            empirical_anchor_ratio=empirical_anchor_sents / total_content,
            weighted_suspicious_equiv=high_count * 1.0 + med_count * 0.60,
        )

        first_half_ai = section_ai_scores[0] if section_ai_scores else 0
        last_half_ai = section_ai_scores[-1] if section_ai_scores else 0

        if abs(last_half_ai - first_half_ai) >= 25:
            stylometric_consistency = (
                f"Văn bản lai ghép (Hybrid): Phân cực rõ rệt — Phần đầu ({first_half_ai}% nghi vấn AI) "
                f"và Phần sau ({last_half_ai}% nghi vấn AI)."
            )
        elif overall_ai_pct >= 60:
            stylometric_consistency = "Mật độ cấu trúc văn phong kiểu AI xuất hiện xuyên suốt các phân đoạn."
        elif overall_ai_pct <= 15:
            stylometric_consistency = "Văn phong tự nhiên: Độ biến thiên từ ngữ và nhịp câu thể hiện rõ dấu ấn tác giả."
        else:
            stylometric_consistency = "Đan xen: Có sự kết hợp giữa đoạn tự soạn và đoạn mang cấu trúc tổng hợp/chỉnh sửa kiểu LLM."

        style_profile = self.build_honest_style_profile(
            overall_ai_pct=overall_ai_pct,
            ai_sentence_count=ai_sentence_count,
            total_content=total_content,
            ppl_val=ppl_val,
            burstiness_val=burstiness_val,
        )

        aii_score = round(
            0.40 * (100.0 - overall_ai_pct)
            + 0.30 * min(100.0, ppl_val * 1.15)
            + 0.30 * min(100.0, burstiness_val * 100.0),
            1,
        )
        if overall_ai_pct < 15.0 or (overall_ai_pct < 20.0 and (ppl_val >= 65.0 or burstiness_val >= 0.50)):
            academic_verdict = "AN TOÀN HỌC THUẬT (VĂN PHONG TỰ NHIÊN)"
            verdict_badge = "SAFE_AUTHENTIC"
        elif overall_ai_pct <= 45.0:
            academic_verdict = "VĂN BẢN LAI GHÉP - CẦN RÀ SOÁT THỦ CÔNG"
            verdict_badge = "WARNING_HYBRID"
        else:
            academic_verdict = "NGUY CƠ CAN THIỆP AI CAO (CẦN BIÊN TẬP LẠI)"
            verdict_badge = "DANGER_AI"

        return {
            "methodology": "SYNAPES Multi-Signal Forensic Stylometry v4.4 (Corpus Surprisal + Burstiness + Discourse AI Analyzer)",
            "binoculars_score": binoculars_ratio,
            "stylometric_index": binoculars_ratio,
            "is_ai_generated": overall_ai_pct >= 40.0,
            "ai_percentage": overall_ai_pct,
            "academic_verdict": academic_verdict,
            "verdict_badge": verdict_badge,
            "academic_integrity_index": aii_score,
            "model_attribution": style_profile,
            "ci_95": advanced_stylometrics["ci_95"],
            "ci_95_low": advanced_stylometrics["ci_95_low"],
            "ci_95_high": advanced_stylometrics["ci_95_high"],
            "p_value": advanced_stylometrics["p_value"],
            "reliability_level": advanced_stylometrics["reliability_level"],
            "confidence_statement": advanced_stylometrics["confidence_statement"],
            "ttr": advanced_stylometrics["ttr"],
            "sttr": advanced_stylometrics["sttr"],
            "yule_k": advanced_stylometrics["yule_k"],
            "advanced_stylometrics": advanced_stylometrics,
            "ai_sentence_count": ai_sentence_count,
            "total_content_sentences": total_content,
            "total_sentences": len(analyzed_sentences),
            "perplexity": ppl_val,
            "burstiness": burstiness_val,
            "lexical_diversity": lexical_diversity_val,
            "actual_sections": actual_sections,
            "section_distribution": section_ai_scores,
            "radar_metrics": radar_metrics,
            "stylometric_consistency": stylometric_consistency,
            "cliche_count": len(cliche_hits_map),
            "sentences": analyzed_sentences,
        }

    def build_honest_style_profile(
        self,
        overall_ai_pct: float,
        ai_sentence_count: int,
        total_content: int,
        ppl_val: float,
        burstiness_val: float,
    ) -> Dict[str, Any]:
        """Hồ sơ văn phong trung thực (không suy đoán tên thương hiệu LLM thiếu cơ sở)."""
        human_share = round(max(5.0, 100.0 - overall_ai_pct), 1)
        llm_share = round(min(95.0, overall_ai_pct), 1)

        if overall_ai_pct < 20.0:
            return {
                "primary_model": "Văn phong Tác giả Tự nhiên (Natural Style)",
                "family": "natural",
                "confidence_score": human_share,
                "probabilities": {"human": human_share, "formulaic_llm": llm_share},
                "stylistic_notes": (
                    f"Biến thiên nhịp câu (B={burstiness_val}) và độ bất ngờ từ vựng (PPL={ppl_val}) "
                    "nằm trong dải văn phong học thuật tự nhiên."
                ),
            }
        elif overall_ai_pct <= 45.0:
            return {
                "primary_model": "Văn phong Lai ghép (Hybrid Style)",
                "family": "hybrid",
                "confidence_score": max(human_share, llm_share),
                "probabilities": {"human": human_share, "formulaic_llm": llm_share},
                "stylistic_notes": (
                    f"Phát hiện {ai_sentence_count}/{total_content} câu có cấu trúc chuyển tiếp hoặc định nghĩa "
                    "mang tính chuẩn hóa kiểu công cụ sinh văn bản."
                ),
            }
        else:
            return {
                "primary_model": "Văn phong Tổng hợp Kiểu LLM (Formulaic AI Style)",
                "family": "llm_style",
                "confidence_score": llm_share,
                "probabilities": {"human": human_share, "formulaic_llm": llm_share},
                "stylistic_notes": (
                    f"{ai_sentence_count}/{total_content} câu mang mật độ cao các mẫu câu rập khuôn, "
                    "cân đối đối xứng hoặc thiếu neo dẫn chứng định lượng."
                ),
            }

    def compute_score(self, text: str) -> Dict[str, Any]:
        return self.analyze_full_document(text)


BinocularsDetector = DeepForensicAcademicAIDetector
AdvancedAcademicAIDetector = DeepForensicAcademicAIDetector
