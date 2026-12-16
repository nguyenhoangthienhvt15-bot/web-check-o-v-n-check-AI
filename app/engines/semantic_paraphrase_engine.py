import re
from typing import Any, Dict, List, Set

try:
    from rapidfuzz import fuzz as _rf_fuzz
    _HAS_RAPIDFUZZ = True
except ImportError:
    _HAS_RAPIDFUZZ = False


class SemanticParaphraseEngine:
    """
    ĐỘNG CƠ PHÁT HIỆN ĐẠO VĂN NGỮ NGHĨA & PARAPHRASE SONG NGỮ (VI - EN) v4.0
    -----------------------------------------------------------------------
    Kết hợp chuẩn hóa khái niệm đồng nghĩa đa tầng (45+ nhóm khái niệm VI-EN),
    so khớp hình thái n-gram ký tự và đối chiếu chuỗi gần đúng qua RapidFuzz.
    """

    SEMANTIC_SYNSETS = [
        # 1-10: Nghiên cứu, Phân tích & Biến đổi
        {"nghiên cứu", "khảo sát", "thực nghiệm", "phân tích", "điều tra", "thăm dò", "khảo cứu", "nghiên cứu thực nghiệm", "study", "research", "investigation", "analysis"},
        {"thay đổi", "biến đổi", "chuyển biến", "cải tổ", "chuyển dịch", "tái định hình", "cải biến", "đổi mới", "transform", "transformation", "reshape", "modify"},
        {"căn bản", "sâu sắc", "toàn diện", "triệt để", "cốt lõi", "trọng yếu", "nền tảng", "fundamental", "profound", "comprehensive"},
        {"then chốt", "cốt lõi", "quyết định", "quan trọng", "trọng yếu", "bậc nhất", "chủ đạo", "hàng đầu", "crucial", "pivotal", "critical", "essential"},
        {"đóng vai trò", "giữ vị trí", "nắm giữ vai trò", "là nhân tố", "là yếu tố", "thể hiện vai trò", "plays a role", "serves as"},
        {"phương pháp", "phương thức", "kỹ thuật", "cách tiếp cận", "quy trình", "giải pháp", "method", "methodology", "approach", "technique"},
        {"kết quả", "thành quả", "đầu ra", "hiệu quả", "chỉ số đạt được", "finding", "findings", "outcome", "results"},
        {"đánh giá", "thẩm định", "kiểm định", "đo lường", "kiểm chứng", "so sánh", "evaluate", "assessment", "validation", "benchmark"},
        {"tổng hợp", "tích hợp", "kết hợp", "liên kết", "hội tụ", "integration", "synthesis", "combine"},
        {"tối ưu hóa", "cải thiện", "nâng cao", "tăng cường", "củng cố", "optimize", "optimization", "enhance", "improve"},

        # 11-25: Công nghệ, AI, Dữ liệu & Hệ thống
        {"trí tuệ nhân tạo", "ai", "học máy", "machine learning", "mô hình học sâu", "deep learning", "artificial intelligence"},
        {"chuyển đổi số", "số hóa", "digital transformation", "tin học hóa", "công nghệ hóa"},
        {"dữ liệu lớn", "big data", "tập dữ liệu quy mô lớn", "kho dữ liệu lớn", "large-scale dataset"},
        {"dữ liệu", "tập dữ liệu", "ngữ liệu", "thông tin đầu vào", "dataset", "data", "corpus"},
        {"vi dịch vụ", "microservices", "kiến trúc phân tán", "dịch vụ phân tán", "distributed architecture"},
        {"hệ thống", "nền tảng", "kiến trúc", "mô hình", "framework", "system", "platform", "architecture"},
        {"thuật toán", "giải thuật", "cơ chế tính toán", "algorithm", "algorithms"},
        {"mạng nơ-ron", "neural network", "học sâu", "transformer", "mô hình ngôn ngữ", "llm"},
        {"đám mây", "cloud computing", "hạ tầng đám mây", "máy chủ phân tán"},
        {"bảo mật", "an ninh mạng", "an toàn thông tin", "mã hóa", "phòng thủ", "cybersecurity", "security", "encryption"},
        {"lỗ hổng", "điểm yếu", "khai thác", "tấn công mạng", "vulnerability", "exploit", "attack"},
        {"độ chính xác", "hiệu năng", "tỷ lệ đúng", "độ tin cậy", "accuracy", "precision", "performance", "reliability"},
        {"thời gian thực", "real-time", "tức thời", "độ trễ thấp", "low latency"},
        {"tự động hóa", "tự động", "automated", "automation"},
        {"bất đồng bộ", "hàng đợi", "asynchronous", "message queue", "task queue"},

        # 26-38: Phát triển bền vững, Xã hội, Kinh tế & Y tế
        {"phát triển bền vững", "tăng trưởng dài hạn", "phát triển cân bằng", "sustainable development"},
        {"hiện tại", "đương đại", "ngày nay", "hôm nay", "present", "current"},
        {"thế hệ tương lai", "mai sau", "tương lai dài hạn", "future generations"},
        {"biến đổi khí hậu", "khí hậu toàn cầu", "ấm lên toàn cầu", "climate change"},
        {"an ninh", "an toàn", "bảo đảm", "bảo vệ", "phòng ngừa", "safety", "protection"},
        {"thách thức", "khó khăn", "trở ngại", "nguy cơ", "rủi ro", "áp lực", "challenge", "challenges", "risk", "barrier"},
        {"giải pháp", "biện pháp", "hướng xử lý", "khắc phục", "solution", "remedy"},
        {"tăng trưởng", "phát triển", "mở rộng", "gia tăng", "growth", "expansion"},
        {"người học", "sinh viên", "học viên", "học sinh", "đối tượng đào tạo", "students", "learners"},
        {"lộ trình", "quy trình", "tiến trình", "chu trình", "kế hoạch", "workflow", "process", "pipeline"},
        {"tiếp thu", "lĩnh hội", "tiếp nhận", "chiếm lĩnh", "nắm bắt", "learning", "acquisition"},
        {"sức khỏe", "y tế", "lâm sàng", "bệnh lý", "điều trị", "healthcare", "clinical", "medical"},
        {"chẩn đoán", "phát hiện sớm", "sàng lọc", "diagnosis", "screening", "detection"},

        # 39-47: Toán học, Logic & Học thuật
        {"đạo văn", "trùng lặp", "sao chép", "plagiarism", "similarity", "duplication"},
        {"trích dẫn", "tài liệu tham khảo", "nguồn tham chiếu", "citation", "citations", "references"},
        {"chứng minh", "luận chứng", "lập luận", "proof", "verification"},
        {"giả thuyết", "giả định", "tiên đề", "hypothesis", "assumption"},
        {"phương trình", "hàm số", "công thức", "biểu thức", "equation", "formula", "function"},
        {"đồ thị", "cây khung", "đỉnh", "cạnh", "graph", "vertex", "edge"},
        {"xác suất", "thống kê", "phân phối", "tần suất", "probability", "statistics", "distribution"},
        {"người dùng", "người sử dụng", "cá nhân", "người thực hiện", "users", "individual"},
        {"hạn chế", "nhược điểm", "tồn tại", "khiếm khuyết", "limitation", "limitations", "drawback"},
    ]

    STOPWORDS = {
        "của", "và", "các", "những", "cho", "trong", "với", "được", "bị", "bởi",
        "thông qua", "về", "đến", "từ", "tại", "theo", "đã", "đang", "sẽ",
        "nhằm", "để", "như", "một", "rất", "quá", "nhiều", "này", "đó", "kia",
        "có", "là", "thì", "mà", "ở", "nơi", "ra", "vào", "lại", "qua", "việc",
        "the", "and", "or", "for", "with", "in", "on", "of", "to", "a", "an", "is", "are", "was", "were", "by", "as", "that", "this",
    }

    def __init__(self):
        self.word_to_concept_id: Dict[str, int] = {}
        for idx, synset in enumerate(self.SEMANTIC_SYNSETS):
            for term in synset:
                self.word_to_concept_id[term.lower().strip()] = idx

    def clean_text(self, text: str) -> str:
        text = text.lower()
        text = re.sub(r"[^\w\s]", " ", text)
        return re.sub(r"\s+", " ", text).strip()

    def extract_semantic_tokens(self, text: str) -> List[str]:
        cleaned = self.clean_text(text)
        words = cleaned.split()
        tokens: List[str] = []
        i = 0
        n = len(words)

        while i < n:
            matched = False
            for gram in (6, 5, 4, 3, 2):
                if i + gram <= n:
                    phrase = " ".join(words[i:i + gram])
                    if phrase in self.word_to_concept_id:
                        tokens.append(f"__CONCEPT_{self.word_to_concept_id[phrase]}__")
                        i += gram
                        matched = True
                        break

            if not matched:
                w = words[i]
                if w in self.word_to_concept_id:
                    tokens.append(f"__CONCEPT_{self.word_to_concept_id[w]}__")
                elif w not in self.STOPWORDS and len(w) > 1:
                    tokens.append(w)
                i += 1

        return tokens

    def compute_subword_char_ngrams(self, text: str, n: int = 3) -> Set[str]:
        cleaned = self.clean_text(text).replace(" ", "_")
        if len(cleaned) < n:
            return {cleaned}
        return {cleaned[i:i + n] for i in range(len(cleaned) - n + 1)}

    def evaluate_sentence_pair(self, s1: str, s2: str) -> Dict[str, Any]:
        c1 = self.clean_text(s1)
        c2 = self.clean_text(s2)
        w1 = set(c1.split())
        w2 = set(c2.split())

        if min(len(w1), len(w2)) < 6:
            return {
                "lexical_similarity": 0.0,
                "semantic_similarity": 0.0,
                "combined_score": 0.0,
                "is_match": False,
                "match_type": "none",
                "technique": "none",
                "confidence": 0.0,
            }

        lexical_inter = w1.intersection(w2)
        lexical_sim = len(lexical_inter) / max(len(w1.union(w2)), 1)

        sem1 = self.extract_semantic_tokens(s1)
        sem2 = self.extract_semantic_tokens(s2)
        sem_set1 = set(sem1)
        sem_set2 = set(sem2)
        sem_inter = sem_set1.intersection(sem_set2)
        sem_union = sem_set1.union(sem_set2)
        semantic_sim = len(sem_inter) / max(len(sem_union), 1)

        char_ngrams1 = self.compute_subword_char_ngrams(s1)
        char_ngrams2 = self.compute_subword_char_ngrams(s2)
        char_inter = char_ngrams1.intersection(char_ngrams2)
        char_sim = len(char_inter) / max(len(char_ngrams1.union(char_ngrams2)), 1)

        if _HAS_RAPIDFUZZ:
            rf_token_set = _rf_fuzz.token_set_ratio(c1, c2) / 100.0
            combined_score = (0.20 * lexical_sim) + (0.45 * semantic_sim) + (0.20 * char_sim) + (0.15 * rf_token_set)
        else:
            combined_score = (0.25 * lexical_sim) + (0.50 * semantic_sim) + (0.25 * char_sim)

        is_exact = lexical_sim >= 0.75
        is_semantic = (not is_exact) and (semantic_sim >= 0.48 or combined_score >= 0.48)

        technique = "none"
        confidence = 0.0
        if is_exact:
            technique = "exact_copy"
            confidence = lexical_sim
        elif is_semantic:
            technique = "ai_semantic_paraphrase"
            confidence = max(semantic_sim, combined_score)

        return {
            "lexical_similarity": round(lexical_sim * 100, 1),
            "semantic_similarity": round(semantic_sim * 100, 1),
            "combined_score": round(combined_score * 100, 1),
            "is_match": is_exact or is_semantic,
            "match_type": "exact" if is_exact else ("semantic_paraphrase" if is_semantic else "none"),
            "technique": technique,
            "confidence": round(confidence * 100, 1),
        }
