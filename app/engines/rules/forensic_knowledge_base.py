"""
FORENSIC KNOWLEDGE BASE & CLEAN DATA REGISTRY
Hệ thống lưu trữ và bảo tồn quy tắc giám định pháp y học thuật chuẩn (Golden Ruleset).
Đảm bảo tính bất biến của các tập dữ liệu sạch, ngăn chặn triệt để tình trạng hồi quy (regression)
qua mỗi phiên bản cập nhật. Tuân thủ nghiêm ngặt chuẩn biên dịch Regex của Python 3.11+.
"""

from __future__ import annotations
from typing import List, Tuple, Dict, Any

# 1. DANH MỤC DẤU ẤN CON NGƯỜI (HUMAN FINGERPRINTS)
# Các lỗi gõ phím, thói quen Telex, văn phong khẩu ngữ tự sự chứng minh tác giả con người tự soạn thảo
HUMAN_TYPO_PATTERNS: List[Tuple[str, str]] = [
    (r"\bsever\b", "Lỗi gõ phím từ mượn 'sever' (thiếu chữ 'r' -> 'server')"),
    (r"\bchi sẻ\b", "Lỗi gõ phím 'chi sẻ' (gõ thiếu âm 'a' -> 'chia sẻ')"),
    (r"\btrướcc\b", "Lỗi gõ phím Telex dư ký tự 'trướcc'"),
    (r"\bđầu dọc\b", "Lỗi gõ nhầm âm vị 'đầu dọc' (thực chất là 'đầu độc bảng định tuyến')"),
    (r"\bphiên bản đăng nhập\b", "Diễn đạt nhầm 'phiên bản đăng nhập' (đúng là 'phiên đăng nhập')"),
    (r"\b(wifi|wi-fi)\s+công cộng\b", "Chủ đề trải nghiệm mạng công cộng đời thường"),
    (r"^(một ngày đẹp trời|khi bạn|hãy tưởng tượng|thử nghĩ xem|nói một cách đơn giản)", "Văn phong khẩu ngữ, tự sự đời thường mang tính cá nhân"),
    (r"\s+\?", "Lỗi định dạng dấu câu của người gõ (đặt dấu cách trước dấu hỏi)"),
    (r",\s*\.\.\.", "Lỗi định dạng dấu câu tự do (dấu ba chấm liền sau dấu phẩy)")
]

# 2. KHUNG TIÊU ĐỀ CHỨNG MINH TOÁN HỌC & BẤT BIẾN HÌNH THỨC (FORMAL PROOF HEADERS)
# CHỈ áp dụng cho TIÊU ĐỀ BƯỚC CHỨNG MINH ở đầu câu (Proof Step Header) để không bị phạt nhầm là danh sách LLM.
# LƯU Ý: Không dùng inline flag (?i) bên trong chuỗi để tương thích tuyệt đối với Python 3.11+ re._parser;
# truyền cờ re.IGNORECASE khi gọi re.compile().
FORMAL_PROOF_HEADER_REGEX: str = r"^(phát biểu\s+bất biến(\s+vòng lặp)?(\s+trong)?\s+(pin|pout|inv|bound)\s*\([^\)]*\)|(khởi tạo(\s+[a-zA-Z0-9_\s=<>≤≥\(\),\+\-]+)?|duy trì(\s+[a-zA-Z0-9_\s=<>≤≥\(\),\+\-]+)?|kết thúc(\s+[a-zA-Z0-9_\s=<>≤≥\(\),\+\-]+)?|bảo toàn(\s+phần tử)?|hoán vị|đã sắp xếp|giá trị chặn|hàm giảm|bước lặp|điều kiện dừng|điều kiện lặp|đặt biến( phụ)?|gán( biến)?|so sánh|đổi chỗ)|(định lý|định lí|bổ đề|hệ quả|mệnh đề|tiên đề|định nghĩa|quy tắc|công thức|phương trình)(\s+[0-9A-Z\.]+)?|(chứng minh|lời giải|giải pháp|chứng minh quy nạp|chứng minh phản chứng|bước cơ sở|bước quy nạp|giả thiết quy nạp)|(trường hợp|bước|lần xử lý|lần lặp|pass|iteration)\s*[0-9a-zA-Z_\s\(\)=<>≤≥,\+\-]+|(điều kiện cần|điều kiện đủ|điều kiện cần và đủ)|(đầu vào|đầu ra|input|output|precondition|postcondition|tiền điều kiện|hậu điều kiện))\s*:"

# 2b. DANH MỤC MIỄN TRỪ CẤU TRÚC KHOA HỌC MÁY TÍNH & GIẢI THUẬT (CLRS ALGORITHM & CS EXEMPTIONS)
# Khắc phục triệt để lỗi False Positive gắn cờ nhầm các cấu trúc phân tích thuật toán, mã giả chuẩn mực
# (như "Ghi chú:", "Phép toán đổi chỗ:", "Điều kiện xảy ra Best Case:", "Khởi tạo (Initialization):", "Lần xử lý 1 (i=0):", v.v.)
CS_ALGORITHM_EXEMPTION_PATTERNS: List[str] = [
    r"^(ghi chú|lưu ý|chú ý|note)\s*:",
    r"^(phép toán|phép toán đổi chỗ|phép gán|phép so sánh|thao tác đổi chỗ|thao tác gán|hoán vị|đổi chỗ|gán|gán biến|đặt biến|đặt biến phụ)\s*([0-9a-zA-Z\s_\(\)=<>≤≥,\+\-]+)?\s*:",
    r"^(điều kiện|điều kiện dừng|điều kiện lặp|điều kiện xảy ra|điều kiện biên|điều kiện kiểm tra)\s*([0-9a-zA-Z\s_\(\)=<>≤≥,\+\-]+)?\s*:",
    r"^(khởi tạo|initialization|thiết lập ban đầu)\s*([0-9a-zA-Z\s_\(\)=<>≤≥,\+\-]+)?\s*:",
    r"^(duy trì|maintenance|bảo toàn|invariance)\s*([0-9a-zA-Z\s_\(\)=<>≤≥,\+\-]+)?\s*:",
    r"^(kết thúc|termination|hoàn tất|dừng)\s*([0-9a-zA-Z\s_\(\)=<>≤≥,\+\-]+)?\s*:",
    r"^(trường hợp tốt nhất|best\s*case|trường hợp xấu nhất|worst\s*case|trường hợp trung bình|average\s*case)\s*(\([^\)]*\))?\s*:",
    r"^(độ phức tạp|độ phức tạp thời gian|độ phức tạp không gian|time complexity|space complexity)\s*(\([^\)]*\))?\s*:",
    r"^(bất biến vòng lặp|loop invariant|bất biến giải thuật)\s*(\([^\)]*\))?\s*:",
    r"^(mã giả|pseudocode|thuật toán|algorithm|giải thuật|phương pháp thực thi)\s*(\([^\)]*\))?\s*:",
    r"^(bước cơ sở|base case|bước quy nạp|inductive step|giả thiết quy nạp|inductive hypothesis)\s*(\([^\)]*\))?\s*:",
    r"^(đầu vào|đầu ra|input|output|precondition|postcondition)\s*(\([^\)]*\))?\s*:",
    r"^(lần xử lý|lần lặp|bước lặp|bước|vòng lặp|vòng lặp ngoài|vòng lặp trong|iteration|pass)\s*([0-9a-zA-Z\s_\(\)=<>≤≥,\+\-]+)?\s*:",
    r"^(mảng|danh sách|ngăn xếp|hàng đợi|cây nhị phân|đồ thị|array|list|stack|queue|tree|graph)\s*([0-9a-zA-Z\s_\[\]\(\)=<>≤≥,\+\-]+)?\s*:"
]

# 2c. DẤU HIỆU CÂU TRUY VẾT GIẢI THUẬT & MÃ GIẢ (ALGORITHM EXECUTION TRACE PATTERNS)
# Phát hiện các câu mô tả từng bước thực thi thuật toán (gán biến, đổi chỗ, chỉ số mảng A[j]) để miễn trừ AI hoàn toàn
ALGORITHM_EXECUTION_TRACE_PATTERNS: List[str] = [
    r"\b(temp\s*=\s*[A-Za-z0-9_\[\]]+|[A-Za-z0-9_\[\]]+\s*=\s*temp|swap\([a-zA-Z0-9_,\s\[\]\+\-]+\))\b",
    r"\b(hoán vị|đổi chỗ)\s+([a-zA-Z0-9_\[\]]+)\s+(và|với)\s+([a-zA-Z0-9_\[\]]+)",
    r"\b(đặt biến phụ|gán biến)\s+([a-zA-Z0-9_]+)\s*=",
    r"\b(lần xử lý|bước lặp|lần lặp|pass)\s+\d+\s*\([a-zA-Z0-9_\s=<>≤≥,\+\-]+\)",
    r"\b(kết thúc|khởi tạo)\s+[a-zA-Z0-9_]+\s*=\s*\d+",
    r"(\$|\\\(|\\\[)?[A-Za-z]\[[a-zA-Z0-9_\+\-]+\](\$|\\\)|\\\])?\s*([=<>≤≥]|hoán vị|so sánh)",
    r"(?:\\Theta|Θ|\\Omega|Ω|\bO)\s*\([a-zA-Z0-9_\^\s\+\-\*\/\.]+\)"
]

# Biểu thức Toán học / Phương trình thuần túy (Pure Equations)
# Ví dụ: a_n = 1 nếu n = 0, a_n = 6a_{n-1} - 9a_{n-2}, F(n) = O(n log n)
PURE_EQUATION_PATTERNS: List[str] = [
    r"^\s*([a-zA-Z]\s*\[[^\]]+\]|[a-zA-Z]\([a-zA-Z0-9_,\s\+\-]*\))\s*=",
    r"^\s*[a-zA-Z]_[a-zA-Z0-9]+\s*=\s*[^,;]+(\s+nếu\s+.*)?$",
    r"^\s*(\$|\\\(|\\\[).+(\$|\\\)|\\\])\s*$",
    r"^[0-9a-zA-Z\s\(\)\[\]\+\-\*\/\^=<>≤≥,]{3,}\s*(nếu|với|khi)\s+[0-9a-zA-Z\s=<>≤≥,]+$"
]

# 3. NGOẠI LỆ KỸ THUẬT & THUẬT NGỮ CHUYÊN NGÀNH (TECHNICAL ACRONYMS)
TECHNICAL_ACRONYMS: List[str] = [
    r"CVE-\d{4}-\d+",
    r"SYN\s*[-–—>|]+\s*SYN/?ACK\s*[-–—>|]+\s*ACK",
    r"\b(SQLi|XSS|CSRF|SSRF|MitM|DDoS|DoS|ARP|DNS|ICMP|TCP|UDP|HTTP|HTTPS|SSH|RDP)\b",
    r"\b(Elasticsearch|MongoDB|Redis|MySQL|PostgreSQL|Kafka|RabbitMQ)\b",
    r"169\.254\.169\.254",
    r"\b(BERT|GPT|Transformer|ResNet|LSTM|RNN|CNN|Diffusion)\b",
    r"\b(Docker|Kubernetes|CI/CD|DevOps|Microservices|Terraform)\b"
]

# 4. MẪU CÚ PHÁP ĐẶC TRƯNG CỦA MÔ HÌNH NGÔN NGỮ LỚN (GENUINE LLM HALLMARKS - ĐA NGỮ VIỆT & ANH)
GENUINE_LLM_SYNTACTIC_PATTERNS: List[Tuple[str, float, str]] = [
    # Cặp liên từ song hành đối xứng nhân tạo (Tiếng Việt & Tiếng Anh)
    (
        r"không chỉ\b.{3,140}\bmà còn\b",
        0.38,
        "Cấu trúc song hành đối xứng 'không chỉ... mà còn...' tạo nhịp điệu nhân tạo điển hình của LLM"
    ),
    (
        r"\bnot (only|merely)\b.{3,160}\bbut also\b",
        0.42,
        "Cấu trúc song hành đối xứng tiếng Anh 'not only/merely... but also...' đặc trưng của văn bản sinh bởi LLM"
    ),
    (
        r"\bnói chung\s+(và|cùng)\b.{2,70}\bnói riêng\b",
        0.36,
        "Cấu trúc so sánh nhị phân khuôn mẫu 'nói chung... nói riêng' của mô hình ngôn ngữ"
    ),
    (
        r"\bin general\s+and\b.{2,60}\b(in particular|specifically)\b",
        0.36,
        "Cấu trúc đối xứng nhị phân 'in general and... specifically' điển hình của bản dịch AI"
    ),
    (
        r"vừa\b.{3,80}\bvừa\b",
        0.28,
        "Cấu trúc cân đối vế câu 'vừa... vừa...' mang tính liệt kê dàn trải"
    ),
    (
        r"ở cả\b.{3,60}\blẫn\b",
        0.28,
        "Cấu trúc đối xứng nhị phân 'ở cả... lẫn...'"
    ),

    # Mệnh đề mở đầu & chuyển tiếp công thức
    (
        r"dưới sự phát triển (không ngừng|mạnh mẽ|vượt bậc|chóng mặt)\b",
        0.38,
        "Lời mở đầu khuôn mẫu sáo rỗng ('Dưới sự phát triển không ngừng...') đặc trưng của ChatGPT/LLM"
    ),
    (
        r"^(bên cạnh đó|ngoài ra|mặt khác|hơn nữa|đồng thời|đáng chú ý là|ngược lại),?\s*",
        0.32,
        "Mở đầu câu bằng từ nối chuyển tiếp công thức, thiếu mạch lập luận tự nhiên"
    ),
    (
        r"\bcó thể thấy rằng\b",
        0.32,
        "Mệnh đề khẳng định mang tính áp đặt ('Có thể thấy rằng...')"
    ),
    (
        r"\bđược (coi|xem|đánh giá|nhận định) là (một trong những|[“\x22]dấu hiệu)\b",
        0.35,
        "Cấu trúc bị động hóa phỏng dịch ('is considered/regarded as') đặc trưng của AI"
    ),
    (
        r"\b(is regarded as|is considered to be|serves as building)\b",
        0.35,
        "Cấu trúc bị động học thuật khuôn mẫu trong tiếng Anh do LLM tạo sinh"
    ),
    (
        r"\b(tấm gương|primary mirror)\b.{1,35}\b(phản chiếu|reflecting|of endocrine)\b",
        0.34,
        "Ẩn dụ tu từ khuôn mẫu ('tấm gương phản chiếu / primary mirror') của mô hình ngôn ngữ"
    ),
    (
        r"\b(xây dựng một hàng rào phòng vệ|essential health defense barrier)\b",
        0.35,
        "Cụm ẩn dụ công thức ('hàng rào phòng vệ / defense barrier') sinh bởi AI"
    ),

    # Cấu trúc trả lời câu hỏi nghiên cứu (Prompt-Response Echoing & Academic Synthesis)
    (
        r"\bhoàn toàn có khả năng giải quyết bài toán\b",
        0.38,
        "Mệnh đề khẳng định dập khuôn dạng trả lời Prompt ('hoàn toàn có khả năng giải quyết bài toán')"
    ),
    (
        r"\bvới điều kiện phải áp dụng (kỹ thuật|cơ chế|phương pháp)\b",
        0.34,
        "Cấu trúc rào đón điều kiện chuẩn hóa của LLM ('với điều kiện phải áp dụng...')"
    ),
    (
        r"\bgiải quyết căn bản hạn chế của\b",
        0.38,
        "Mẫu câu luận giải mở đầu đoạn văn đặc trưng của LLM ('giải quyết căn bản hạn chế của...')"
    ),
    (
        r"\bbằng cách chuyển dịch từ\b.{3,90}\bsang\b",
        0.36,
        "Cấu trúc đối lập khái niệm 'bằng cách chuyển dịch từ... sang...' mang dấu ấn tổng hợp của AI"
    ),
    (
        r"\b(thông qua \d+ trụ cột|có \d+ khoảng trống nghiên cứu)\b",
        0.36,
        "Cấu trúc đóng khung số lượng luận điểm ('thông qua N trụ cột / N khoảng trống') điển hình của GPT/Claude"
    ),
    (
        r"\b(phân định ranh giới trách nhiệm thuật toán|loại bỏ rủi ro suy diễn lan man)\b",
        0.35,
        "Cụm thuật ngữ khái niệm hóa do LLM biên dịch từ mẫu kiến trúc hệ thống"
    ),
    (
        r"\blà cầu nối giúp\b.{3,80}\b(đưa ra các nhận định|chính xác và kịp thời)\b",
        0.35,
        "Ẩn dụ công thức 'là cầu nối giúp... chính xác và kịp thời' thường gặp trong văn bản AI"
    ),
    (
        r"\bsự bất cân xứng về\b.{3,50}\bvà giá trị nhận lại\b",
        0.34,
        "Cấu trúc danh từ hóa đối xứng ('sự bất cân xứng về... và giá trị nhận lại')"
    ),
    (
        r"\b(fosters beneficial changes|healthy habit-forming solution)\b",
        0.34,
        "Cụm từ vựng tiếng Anh tổng hợp mang phong cách diễn đạt đặc trưng của LLM"
    ),

    # Mẫu câu sáo rỗng & Danh từ hóa cực độ (Extreme Nominalization)
    (
        r"\bđóng (một )?vai trò (vô cùng |hết sức |rất |như một )?(quan trọng|then chốt|cốt lõi|tiên quyết|bằng chứng)\b",
        0.35,
        "Tuyên bố khuôn mẫu về vai trò ('đóng vai trò quan trọng/then chốt/như một bằng chứng')"
    ),
    (
        r"\bkhông thể (phủ nhận|bác bỏ) rằng\b",
        0.35,
        "Lập luận áp đặt công thức ('There is no denying that')"
    ),
    (
        r"\bmở ra (những )?(triển vọng|chân trời|tiềm năng) mới\b",
        0.40,
        "Ẩn dụ sáo rỗng mang phong cách tổng kết của AI"
    ),
    (
        r"\btóm lại, có thể khẳng định rằng\b",
        0.35,
        "Mô thức kết luận rập khuôn của mô hình ngôn ngữ lớn"
    ),
    (
        r"\b(việc|quá trình)\s+(thu thập|xử lý|phân loại|tích hợp|đối chiếu|đánh giá|trích xuất)\s+và\s+(phân tích|triển khai|giám sát|tối ưu hóa|chuẩn hóa)\b",
        0.32,
        "Lạm dụng danh từ hóa chuỗi kép (Extreme Nominalization) làm giảm tính tác động của câu"
    ),
    (
        r"\bmang lại (nhiều )?(lợi ích|giá trị) (thiết thực|thực tế)\b",
        0.32,
        "Khẳng định định tính sáo rỗng, thiếu dẫn chứng thực nghiệm"
    ),
    (
        r"\bcần có sự kết hợp (hài hòa|chặt chẽ) giữa\b",
        0.32,
        "Lời khuyên chung chung mang tính công thức của LLM"
    ),
    (
        r"\bvấn đề đặt ra ở đây là\b",
        0.32,
        "Cụm từ tạo dẫn dắt giả định điển hình trong văn bản dịch tự động"
    ),
    # --- CÁC MẪU VĂN PHONG AI TIẾNG ANH & PARAPHRASE TIẾNG VIỆT (UPGRADE) ---
    (
        r"\b(in today'?s|in the) (rapidly evolving|ever-evolving|modern digital) (landscape|world|era)\b",
        0.48,
        "Mở đầu sáo rỗng đặc trưng của mô hình ngôn ngữ lớn tiếng Anh (GPT/Claude)"
    ),
    (
        r"\bplays? a (crucial|pivotal|vital|essential|critical) role in\b",
        0.42,
        "Cụm động từ khuôn mẫu ('plays a crucial/pivotal role') đặc trưng của AI tiếng Anh"
    ),
    (
        r"\bnot only\b.{4,90}\bbut also\b",
        0.40,
        "Cấu trúc song hành cân đối nhân tạo ('not only ... but also')"
    ),
    (
        r"^\s*(furthermore|moreover|additionally|consequently|in conclusion),?\s+",
        0.36,
        "Liên từ chuyển tiếp đầu câu máy móc đặc trưng văn phong LLM tiếng Anh"
    ),
    (
        r"\bit is (important|worth|crucial|essential) to note that\b",
        0.42,
        "Cụm rào đón học thuật công thức ('it is important to note that') của AI"
    ),
    (
        r"\b(paves? the way for|leveraging (these )?cutting-edge|multifaceted challenge|delve into|testament to|paradigm shift)\b",
        0.44,
        "Từ vựng hoa mỹ/sáo rỗng tần suất cao trong văn bản tổng hợp bởi LLM tiếng Anh"
    ),
    (
        r"\bgiữ vị trí (cốt lõi|then chốt|trọng yếu|chủ đạo)\b",
        0.42,
        "Cụm từ đồng nghĩa thay thế cho 'đóng vai trò quan trọng' (dấu hiệu paraphrase AI)"
    ),
    (
        r"\bthay vì chỉ\b.{4,90}\bcòn (kiến tạo|mở ra|mang lại|góp phần)\b",
        0.40,
        "Cấu trúc đối xứng biến thể (paraphrase của 'không chỉ... mà còn...')"
    ),
    (
        r"^\s*đồng thời,?\s+.{5,80}\b(cần đối mặt với|nhiều trở ngại|thách thức|rủi ro)\b",
        0.36,
        "Cấu trúc chuyển tiếp tổng kết hai mặt biến thể (paraphrase AI)"
    )
]

# 5. DẤU HIỆU ĐỊNH NGHĨA DANH MỤC LLM (TEXTBOOK LISTICLE DEFINITION)
# Nhận diện cấu trúc "Thuật ngữ: Giải thích" của AI mà không nhầm lẫn với Tiêu đề Toán học
LISTICLE_TERM_REGEX: str = r"^([A-ZÀ-Ỹ0-9][^:]{2,45}):\s+([A-ZÀ-Ỹ0-9].{15,})"

LISTICLE_EXPLANATORY_TRIGGERS: List[str] = [
    r"^(là|kỹ thuật|phương pháp|quá trình|hệ thống|việc|cơ chế|công cụ|mô hình|giải pháp|hình thức|mô hình ngôn ngữ|công cụ chuỗi)\b",
    r"\b(nhằm mục đích|cho phép|được sử dụng để|giúp cho|đóng vai trò|hoàn toàn có khả năng|giải quyết căn bản)\b",
    r"^(a technique|a method|an approach|a mechanism|refers to|is defined as)\b"
]

# 6. DẤU HIỆU ĐỊNH DANH HỌ MÔ HÌNH LLM (MODEL ATTRIBUTION FINGERPRINTS)
# Đo lường xác suất thiên hướng văn phong của các họ mô hình trí tuệ nhân tạo lớn
LLM_MODEL_FINGERPRINT_SIGNATURES: Dict[str, Dict[str, Any]] = {
    "gpt4o": {
        "name": "OpenAI GPT-4o / ChatGPT Family",
        "patterns": [
            r"\bđóng (một )?vai trò (vô cùng |hết sức |rất )?(quan trọng|then chốt|cốt lõi)\b",
            r"\bkhông chỉ\b.{3,120}\bmà còn\b",
            r"\bnhìn chung\b",
            r"\btóm lại, có thể (thấy|khẳng định) rằng\b",
            r"\bđáng chú ý là\b",
            r"\bmở ra (những )?(tiềm năng|triển vọng|chân trời) mới\b",
            r"\b(thông qua \d+ trụ cột|có \d+ khoảng trống)\b"
        ],
        "weight": 1.2
    },
    "claude35": {
        "name": "Anthropic Claude 3.5 Sonnet",
        "patterns": [
            r"\bcần lưu ý rằng\b",
            r"\bphân tích kỹ hơn\b",
            r"\bxét về tổng thể\b",
            r"\bmặt khác, khi xem xét\b",
            r"\bcần có cái nhìn đa chiều\b",
            r"\btuy nhiên, điều này không đồng nghĩa\b",
            r"\bkhía cạnh đáng quan tâm ở đây\b"
        ],
        "weight": 1.1
    },
    "gemini": {
        "name": "Google Gemini Family",
        "patterns": [
            r"\bdưới đây là\b",
            r"\bcụ thể như sau\b",
            r"\btóm tắt nhanh\b",
            r"\bbước tiếp theo là\b",
            r"\bcác điểm cốt lõi gồm\b",
            r"\btổng quan về\b"
        ],
        "weight": 1.0
    }
}
