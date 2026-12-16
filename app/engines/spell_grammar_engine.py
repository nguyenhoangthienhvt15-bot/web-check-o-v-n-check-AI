"""
SYNAPES ADVANCED DUAL-LINGUAL SPELL & GRAMMAR FORENSIC ENGINE (TIẾNG VIỆT & TIẾNG ANH)
Hệ thống rà soát và kiểm định lỗi chính tả, cấu trúc âm tiết, ngữ pháp và thể thức học thuật chuyên sâu 2 ngôn ngữ (VI - EN).
Đã loại bỏ hoàn toàn tiếng Trung Quốc theo quy chuẩn cập nhật mới.
Áp dụng tiêu chuẩn ngữ liệu học thuật Viện Ngôn ngữ học / Bộ GD&ĐT (NĐ 30/2020/NĐ-CP)
và tiêu chuẩn văn phong học thuật quốc tế IEEE / APA / Chicago Manual of Style.
Quét 100% toàn văn tài liệu người dùng tải lên.
"""

from __future__ import annotations

import re
import threading
import unicodedata
from typing import List, Dict, Any, Tuple, Set, Optional

try:
    from wordfreq import top_n_list as _wf_top_n_list
    _HAS_WORDFREQ = True
except ImportError:
    _HAS_WORDFREQ = False

try:
    from rapidfuzz import fuzz as _rf_fuzz, process as _rf_process
    _HAS_RAPIDFUZZ = True
except ImportError:
    _HAS_RAPIDFUZZ = False


class SpellGrammarEngine:
    def __init__(self):
        self._vocab_lock = threading.Lock()
        self._vocab_loaded = False
        self._en_vocab: Set[str] = set()
        self._vi_vocab: Set[str] = set()
        self._vi_ascii_vocab: Set[str] = set()
        self._vi_ascii_to_words: Dict[str, List[str]] = {}
        self._vi_buckets: Dict[int, List[str]] = {}
        self._en_buckets: Dict[int, List[str]] = {}
        self._init_vietnamese_rules()
        self._init_english_rules()
        self._init_phonotactic_patterns()

    def _init_vietnamese_rules(self):
        """
        Quy chuẩn đối soát chính tả, thuật ngữ Hán-Việt, ngữ pháp & văn phong Tiếng Việt học thuật.
        """
        self.vi_spelling_pairs: List[Tuple[str, str, str, str]] = [
            # 1. Phụ âm đầu s/x, ch/tr, d/gi/r, l/n & Phụ âm cuối c/t, n/ng, p/t
            (r'\bchuẩn\s+sát\b', 'chuẩn xác', 'Lỗi dùng sai phụ âm cuối t/c ("chuẩn xác" nghĩa là đúng đắn, chính xác)', 'HIGH'),
            (r'\bbổ\s+xung\b', 'bổ sung', 'Lỗi nhầm lẫn phụ âm đầu x/s ("bổ sung" nghĩa là thêm vào cho đầy đủ)', 'HIGH'),
            (r'\bsắp\s+sếp\b', 'sắp xếp', 'Lỗi nhầm lẫn phụ âm đầu s/x ("sắp xếp" theo trật tự, bố cục)', 'HIGH'),
            (r'\bxơ\s+sài\b', 'sơ sài', 'Lỗi nhầm lẫn phụ âm đầu x/s ("sơ sài" nghĩa là đơn giản, thiếu thấu đáo)', 'MEDIUM'),
            (r'\bcọ\s+sát\b', 'cọ xát', 'Lỗi nhầm lẫn phụ âm đầu s/x ("cọ xát" mang tính tương tác hoặc ma sát)', 'HIGH'),
            (r'\bxuất\s+xắc\b', 'xuất sắc', 'Lỗi nhầm lẫn phụ âm đầu x/s ("xuất sắc" nghĩa là vượt trội, ưu tú)', 'HIGH'),
            (r'\bchính\s+sác\b', 'chính xác', 'Lỗi nhầm lẫn phụ âm đầu s/x ("chính xác" là từ chuẩn)', 'HIGH'),
            (r'\bchia\s+xẻ\b', 'chia sẻ', 'Lỗi nhầm lẫn phụ âm đầu x/s ("chia sẻ" thông tin, dữ liệu)', 'HIGH'),
            (r'\bgiành\s+dật\b', 'giành giật', 'Lỗi nhầm lẫn phụ âm đầu d/gi ("giành giật")', 'MEDIUM'),
            (r'\bxăm\s+xoi\b', 'săm soi', 'Lỗi nhầm lẫn phụ âm đầu x/s ("săm soi")', 'MEDIUM'),
            (r'\bxơ\s+suất\b', 'sơ suất', 'Lỗi nhầm lẫn phụ âm đầu x/s ("sơ suất" trong quy trình thực nghiệm)', 'HIGH'),
            (r'\bđường\s+xá\b', 'đường sá', 'Lỗi nhầm lẫn phụ âm x/s trong từ ghép ("đường sá")', 'MEDIUM'),
            (r'\btrao\s+chuốt\b', 'trau chuốt', 'Lỗi nhầm lẫn nguyên âm ao/au ("trau chuốt" câu chữ)', 'MEDIUM'),
            (r'\bchăn\s+chở\b', 'trăn trở', 'Lỗi nhầm lẫn phụ âm đầu ch/tr ("trăn trở" về bài toán nghiên cứu)', 'HIGH'),
            (r'\bdè\s+xẻn\b', 'dè sẻn', 'Lỗi nhầm lẫn phụ âm x/s ("dè sẻn")', 'MEDIUM'),
            (r'\brút\s+cuộc\b', 'rốt cuộc', 'Lỗi biến âm phương ngữ ("rốt cuộc" là từ chuẩn biểu thị kết quả cuối cùng)', 'MEDIUM'),
            (r'\bdấu\s+diếm\b', 'giấu giếm', 'Lỗi nhầm lẫn phụ âm đầu d/gi ("giấu giếm")', 'HIGH'),
            (r'\blăng\s+xuất\b', 'năng suất', 'Lỗi nhầm lẫn phụ âm l/n và x/s ("năng suất")', 'HIGH'),
            (r'\bnăng\s+xuất\b', 'năng suất', 'Lỗi nhầm lẫn phụ âm x/s ("năng suất" nghĩa là hiệu quả tạo ra trên đơn vị)', 'HIGH'),
            (r'\bhiệu\s+xuất\b', 'hiệu suất', 'Lỗi nhầm lẫn phụ âm x/s ("hiệu suất" hệ thống)', 'HIGH'),
            (r'\btần\s+xuất\b', 'tần suất', 'Lỗi nhầm lẫn phụ âm x/s ("tần suất" xuất hiện)', 'HIGH'),
            (r'\bxác\s+xuất\b', 'xác suất', 'Lỗi nhầm lẫn phụ âm x/s ("xác suất" thống kê)', 'HIGH'),
            (r'\bsác\s+suất\b', 'xác suất', 'Lỗi nhầm lẫn phụ âm s/x ("xác suất" thống kê)', 'HIGH'),
            (r'\bsác\s+thực\b', 'xác thực', 'Lỗi nhầm lẫn phụ âm s/x ("xác thực" dữ liệu)', 'HIGH'),
            (r'\bsử\s+lý\b', 'xử lý', 'Lỗi nhầm lẫn phụ âm đầu s/x ("xử lý" dữ liệu/thông tin)', 'HIGH'),
            (r'\bxử\s+dụng\b', 'sử dụng', 'Lỗi nhầm lẫn phụ âm đầu x/s ("sử dụng" công cụ/phương pháp)', 'HIGH'),
            (r'\bxản\s+xuất\b', 'sản xuất', 'Lỗi nhầm lẫn phụ âm đầu x/s ("sản xuất")', 'HIGH'),
            (r'\bsản\s+suất\b', 'sản xuất', 'Lỗi nhầm lẫn phụ âm đầu s/x ("sản xuất")', 'HIGH'),
            (r'\bkiểm\s+xoát\b', 'kiểm soát', 'Lỗi nhầm lẫn phụ âm x/s ("kiểm soát" biến số)', 'HIGH'),
            (r'\bđối\s+xoát\b', 'đối soát', 'Lỗi nhầm lẫn phụ âm x/s ("đối soát" dữ liệu)', 'HIGH'),
            (r'\bkhảo\s+xát\b', 'khảo sát', 'Lỗi nhầm lẫn phụ âm x/s ("khảo sát" thực nghiệm)', 'HIGH'),
            (r'\bxâu\s+sắc\b', 'sâu sắc', 'Lỗi nhầm lẫn phụ âm đầu x/s ("sâu sắc")', 'HIGH'),
            (r'\bchung\s+thực\b', 'trung thực', 'Lỗi phụ âm đầu ch/tr ("trung thực" học thuật)', 'HIGH'),
            (r'\bchi\s+thức\b', 'tri thức', 'Lỗi phụ âm đầu ch/tr ("tri thức" khoa học)', 'HIGH'),
            (r'\bchình\s+bày\b', 'trình bày', 'Lỗi phụ âm đầu ch/tr ("trình bày" luận điểm)', 'HIGH'),
            (r'\bquá\s+chình\b', 'quá trình', 'Lỗi phụ âm đầu ch/tr ("quá trình" nghiên cứu)', 'HIGH'),
            (r'\bchương\s+chình\b', 'chương trình', 'Lỗi phụ âm ch/tr ("chương trình")', 'HIGH'),
            (r'\bphát\s+chiển\b', 'phát triển', 'Lỗi phụ âm ch/tr ("phát triển")', 'HIGH'),
            (r'\btriển\s+khai\b' if False else r'\bchiển\s+khai\b', 'triển khai', 'Lỗi phụ âm đầu ch/tr ("triển khai" mô hình)', 'HIGH'),
            (r'\bchích\s+dẫn\b', 'trích dẫn', 'Lỗi phụ âm đầu ch/tr ("trích dẫn" tài liệu tham khảo)', 'HIGH'),
            (r'\bchọng\s+tâm\b', 'trọng tâm', 'Lỗi phụ âm đầu ch/tr ("trọng tâm" nghiên cứu)', 'HIGH'),
            (r'\bchực\s+tiếp\b', 'trực tiếp', 'Lỗi phụ âm đầu ch/tr ("trực tiếp")', 'HIGH'),
            (r'\bchừu\s+tượng\b', 'trừu tượng', 'Lỗi phụ âm đầu ch/tr ("trừu tượng")', 'HIGH'),
            (r'\bnguồng\s+gốc\b', 'nguồn gốc', 'Lỗi phụ âm cuối ng/n ("nguồn gốc" dữ liệu)', 'HIGH'),
            (r'\bnghiên\s+kíu\b', 'nghiên cứu', 'Lỗi chính tả viết sai vần ("nghiên cứu" khoa học)', 'HIGH'),
            (r'\bnguyên\s+cứu\b', 'nghiên cứu', 'Lỗi nhầm âm đầu/vần ("nghiên cứu" thay vì "nguyên cứu")', 'HIGH'),
            (r'\bphương\s+fáp\b', 'phương pháp', 'Lỗi viết tắt không chuẩn mực ("phương pháp")', 'HIGH'),
            (r'\bthực\s+ngiệm\b', 'thực nghiệm', 'Lỗi quy tắc chính tả ngh/ng trước i/e/ê ("thực nghiệm")', 'HIGH'),
            (r'\bý\s+ngĩa\b', 'ý nghĩa', 'Lỗi quy tắc chính tả ngh/ng trước i/e/ê ("ý nghĩa")', 'HIGH'),
            (r'\bkhái\s+liệm\b', 'khái niệm', 'Lỗi nhầm lẫn phụ âm đầu l/n ("khái niệm")', 'HIGH'),
            (r'\blội\s+dung\b', 'nội dung', 'Lỗi nhầm lẫn phụ âm đầu l/n ("nội dung")', 'HIGH'),
            (r'\blăng\s+lực\b', 'năng lực', 'Lỗi nhầm lẫn phụ âm đầu l/n ("năng lực")', 'HIGH'),
            (r'\bkỹ\s+lăng\b', 'kỹ năng', 'Lỗi nhầm lẫn phụ âm l/n ("kỹ năng")', 'HIGH'),
            (r'\blền\s+tảng\b', 'nền tảng', 'Lỗi nhầm lẫn phụ âm đầu l/n ("nền tảng")', 'HIGH'),
            (r'\bgiữ\s+liệu\b', 'dữ liệu', 'Lỗi nhầm lẫn phụ âm đầu gi/d ("dữ liệu" nghiên cứu)', 'HIGH'),
            (r'\bdả\s+thuyết\b', 'giả thuyết', 'Lỗi nhầm lẫn phụ âm đầu d/gi ("giả thuyết" khoa học)', 'HIGH'),
            (r'\bdải\s+quyết\b', 'giải quyết', 'Lỗi nhầm lẫn phụ âm đầu d/gi ("giải quyết" vấn đề)', 'HIGH'),
            (r'\bbắt\s+buột\b', 'bắt buộc', 'Lỗi nhầm lẫn phụ âm cuối t/c ("bắt buộc")', 'HIGH'),
            (r'\bràng\s+buột\b', 'ràng buộc', 'Lỗi nhầm lẫn phụ âm cuối t/c ("ràng buộc")', 'HIGH'),
            (r'\bvược\s+trội\b', 'vượt trội', 'Lỗi nhầm lẫn phụ âm cuối c/t ("vượt trội")', 'HIGH'),
            (r'\bđặt\s+biệt\b', 'đặc biệt', 'Lỗi nhầm lẫn phụ âm cuối t/c ("đặc biệt")', 'HIGH'),
            (r'\bđặc\s+ra\b', 'đặt ra', 'Lỗi nhầm lẫn phụ âm cuối c/t ("đặt ra" vấn đề)', 'HIGH'),
            (r'\bmặc\s+khác\b', 'mặt khác', 'Lỗi nhầm lẫn phụ âm cuối c/t ("mặt khác")', 'HIGH'),
            (r'\bmặt\s+dù\b', 'mặc dù', 'Lỗi nhầm lẫn phụ âm cuối t/c ("mặc dù")', 'HIGH'),
            (r'\bthiếc\s+lập\b', 'thiết lập', 'Lỗi nhầm lẫn phụ âm cuối c/t ("thiết lập")', 'HIGH'),
            (r'\bchặc\s+chẽ\b', 'chặt chẽ', 'Lỗi nhầm lẫn phụ âm cuối c/t ("chặt chẽ")', 'HIGH'),
            (r'\bchặt\s+chẻ\b', 'chặt chẽ', 'Lỗi nhầm thanh hỏi/ngã ("chặt chẽ")', 'HIGH'),
            (r'\bkhuân\s+khổ\b', 'khuôn khổ', 'Lỗi nhầm vần uân/uôn ("khuôn khổ")', 'MEDIUM'),
            (r'\bkhuân\s+mẫu\b', 'khuôn mẫu', 'Lỗi nhầm vần uân/uôn ("khuôn mẫu")', 'MEDIUM'),

            # 2. Lỗi thanh Hỏi / Ngã trong văn bản học thuật
            (r'\bsữa\s+chữa\b', 'sửa chữa', 'Lỗi thanh điệu hỏi/ngã ("sửa chữa")', 'HIGH'),
            (r'\bchỉnh\s+sữa\b', 'chỉnh sửa', 'Lỗi thanh điệu hỏi/ngã ("chỉnh sửa")', 'HIGH'),
            (r'\bkỷ\s+thuật\b', 'kỹ thuật', 'Lỗi thanh điệu hỏi/ngã ("kỹ thuật" mang thanh ngã)', 'HIGH'),
            (r'\bkỉ\s+thuật\b', 'kỹ thuật', 'Lỗi thanh điệu hỏi/ngã ("kỹ thuật" mang thanh ngã)', 'HIGH'),
            (r'\bkỷ\s+năng\b', 'kỹ năng', 'Lỗi thanh điệu hỏi/ngã ("kỹ năng" mang thanh ngã)', 'HIGH'),
            (r'\bkỉ\s+năng\b', 'kỹ năng', 'Lỗi thanh điệu hỏi/ngã ("kỹ năng" mang thanh ngã)', 'HIGH'),
            (r'\bthực\s+tiển\b', 'thực tiễn', 'Lỗi thanh điệu hỏi/ngã ("thực tiễn" mang thanh ngã)', 'HIGH'),
            (r'\btiêu\s+chuẫn\b', 'tiêu chuẩn', 'Lỗi thanh điệu hỏi/ngã ("tiêu chuẩn" mang thanh hỏi)', 'HIGH'),
            (r'\bphỗ\s+biến\b', 'phổ biến', 'Lỗi thanh điệu hỏi/ngã ("phổ biến" mang thanh hỏi)', 'HIGH'),
            (r'\bbiễu\s+diễn\b', 'biểu diễn', 'Lỗi thanh điệu hỏi/ngã ("biểu diễn")', 'HIGH'),
            (r'\bbiểu\s+diển\b', 'biểu diễn', 'Lỗi thanh điệu hỏi/ngã ("biểu diễn")', 'HIGH'),
            (r'\bdiển\s+ra\b', 'diễn ra', 'Lỗi thanh điệu hỏi/ngã ("diễn ra")', 'HIGH'),
            (r'\bhổ\s+trợ\b', 'hỗ trợ', 'Lỗi thanh điệu hỏi/ngã ("hỗ trợ" mang thanh ngã)', 'HIGH'),
            (r'\bmẩu\s+thử\b', 'mẫu thử', 'Lỗi thanh điệu hỏi/ngã ("mẫu thử" nghiên cứu)', 'HIGH'),
            (r'\bdử\s+liệu\b', 'dữ liệu', 'Lỗi thanh điệu hỏi/ngã ("dữ liệu" mang thanh ngã)', 'HIGH'),
            (r'\blỉnh\s+vực\b', 'lĩnh vực', 'Lỗi thanh điệu hỏi/ngã ("lĩnh vực" mang thanh ngã)', 'HIGH'),
            (r'\bngử\s+nghĩa\b', 'ngữ nghĩa', 'Lỗi thanh điệu hỏi/ngã ("ngữ nghĩa")', 'HIGH'),
            (r'\bngử\s+pháp\b', 'ngữ pháp', 'Lỗi thanh điệu hỏi/ngã ("ngữ pháp")', 'HIGH'),
            (r'\bảnh\s+hưỡng\b', 'ảnh hưởng', 'Lỗi thanh điệu hỏi/ngã ("ảnh hưởng" mang thanh hỏi)', 'HIGH'),
            (r'\bbão\s+đảm\b', 'bảo đảm', 'Lỗi thanh điệu hỏi/ngã ("bảo đảm" mang thanh hỏi)', 'HIGH'),
            (r'\bquãn\s+lý\b', 'quản lý', 'Lỗi thanh điệu hỏi/ngã ("quản lý" mang thanh hỏi)', 'HIGH'),
            (r'\bxữ\s+lý\b', 'xử lý', 'Lỗi thanh điệu hỏi/ngã ("xử lý" mang thanh hỏi)', 'HIGH'),
            (r'\bthẫm\s+định\b', 'thẩm định', 'Lỗi thanh điệu hỏi/ngã ("thẩm định" mang thanh hỏi)', 'HIGH'),
            (r'\bkiễm\s+tra\b', 'kiểm tra', 'Lỗi thanh điệu hỏi/ngã ("kiểm tra" mang thanh hỏi)', 'HIGH'),
            (r'\bkiễm\s+định\b', 'kiểm định', 'Lỗi thanh điệu hỏi/ngã ("kiểm định" mang thanh hỏi)', 'HIGH'),
            (r'\bphãn\s+biện\b', 'phản biện', 'Lỗi thanh điệu hỏi/ngã ("phản biện" mang thanh hỏi)', 'HIGH'),
            (r'\btỗng\s+hợp\b', 'tổng hợp', 'Lỗi thanh điệu hỏi/ngã ("tổng hợp" mang thanh hỏi)', 'HIGH'),
            (r'\bcụ\s+thễ\b', 'cụ thể', 'Lỗi thanh điệu hỏi/ngã ("cụ thể" mang thanh hỏi)', 'HIGH'),
            (r'\bkết\s+quả\s+khã\s+quan\b', 'kết quả khả quan', 'Lỗi thanh điệu hỏi/ngã ("khả quan" mang thanh hỏi)', 'HIGH'),
            (r'\bkhã\s+năng\b', 'khả năng', 'Lỗi thanh điệu hỏi/ngã ("khả năng" mang thanh hỏi)', 'HIGH'),

            # 3. Thuật ngữ Hán - Việt & Ngữ nghĩa học thuật
            (r'\bvô\s+hình\s+chung\b', 'vô hình trung', 'Lỗi thành ngữ Hán-Việt ("vô hình trung" nghĩa là ngẫu nhiên biến thành)', 'HIGH'),
            (r'\bchuẩn\s+đoán\b', 'chẩn đoán', 'Lỗi thuật ngữ chuyên ngành ("chẩn đoán" mới là từ chuẩn xác)', 'HIGH'),
            (r'\bthăm\s+quan\b', 'tham quan', 'Lỗi từ Hán-Việt ("tham quan" nghĩa là đi xem tận mắt, "thăm quan" là sai)', 'HIGH'),
            (r'\bsáng\s+lạng\b', 'xán lạn', 'Lỗi biến âm ("xán lạn" nghĩa là rạng rỡ, tươi sáng)', 'HIGH'),
            (r'\bchắp\s+bút\b', 'chấp bút', 'Lỗi thuật ngữ ("chấp bút" nghĩa là khởi thảo văn bản)', 'HIGH'),
            (r'\bsát\s+nhập\b', 'sáp nhập', 'Lỗi thuật ngữ hành chính/pháp lý ("sáp nhập" mới là từ chuẩn)', 'HIGH'),
            (r'\btựu\s+chung\b', 'tựu trung', 'Lỗi thành ngữ học thuật ("tựu trung" nghĩa là tóm lại, cốt lõi là)', 'HIGH'),
            (r'\bkhuyến\s+mãi\b' if False else r'\bkhuyến\s+mại\s+cho\s+người\s+tiêu\s+dùng\b', 'khuyến mãi cho người tiêu dùng', 'Lỗi thuật ngữ thương mại ("khuyến mãi" hướng tới người mua, "khuyến mại" hướng tới đại lý)', 'LOW'),
            (r'\bđề\s+cập\s+đến\s+vấn\s+đề\s+này\s+một\s+cách\s+tương\s+đối\s+hoàn\s+toàn\b', 'đề cập toàn diện đến vấn đề này', 'Lỗi mâu thuẫn ngữ nghĩa ("tương đối" đối lập với "hoàn toàn")', 'MEDIUM'),

            # 4. Lỗi Ngữ pháp, Trùng lặp Liên từ & Văn phong Khoa học (Bộ GD&ĐT)
            (r'\bnghiên\s+cứu\s+này\s+nhằm\s+mục\s+đích\s+nhằm\b', 'nghiên cứu này nhằm mục đích', 'Lỗi lặp từ liên tiếp ("nhằm... nhằm")', 'HIGH'),
            (r'\bmặc\s+dù\s+[\w\s,]{2,40}\s+nhưng\s+mà\s+lại\b', 'mặc dù... nhưng...', 'Lỗi ngữ pháp rườm rà (Thừa cụm liên từ "mà lại")', 'MEDIUM'),
            (r'\btuy\s+nhiên\s+nhưng\b', 'tuy nhiên (hoặc: nhưng)', 'Lỗi trùng lặp liên từ tương phản (Chỉ dùng một trong hai)', 'HIGH'),
            (r'\bnhưng\s+tuy\s+nhiên\b', 'tuy nhiên (hoặc: nhưng)', 'Lỗi trùng lặp liên từ tương phản (Chỉ dùng một trong hai)', 'HIGH'),
            (r'\bdo\s+vì\b', 'do (hoặc: vì)', 'Lỗi trùng lặp liên từ chỉ nguyên nhân (Chỉ dùng "do" hoặc "vì")', 'HIGH'),
            (r'\bbởi\s+vì\s+do\b', 'bởi vì (hoặc: do)', 'Lỗi trùng lặp liên từ chỉ nguyên nhân', 'HIGH'),
            (r'\bđể\s+nhằm\b', 'nhằm (hoặc: để)', 'Lỗi trùng lặp liên từ chỉ mục đích (Chỉ dùng "để" hoặc "nhằm")', 'MEDIUM'),
            (r'\bnhằm\s+để\b', 'nhằm (hoặc: để)', 'Lỗi trùng lặp liên từ chỉ mục đích (Chỉ dùng "nhằm" hoặc "để")', 'MEDIUM'),
            (r'\bngoài\s+ra\s+thêm\s+vào\s+đó\b', 'ngoài ra (hoặc: thêm vào đó)', 'Lỗi trùng lặp cụm chuyển tiếp câu trong văn phong học thuật', 'MEDIUM'),
            (r'\bqua\s+đó\s+từ\s+đó\b', 'qua đó (hoặc: từ đó)', 'Lỗi trùng lặp liên từ kết luận', 'MEDIUM'),
            (r'\bcực\s+kỳ\b', 'đáng kể / ở mức độ cao', 'Lỗi văn phong: Từ "cực kỳ" mang tính khẩu ngữ, nên thay bằng từ học thuật trung tính', 'MEDIUM'),
            (r'\bcực\s+kì\b', 'đáng kể / ở mức độ cao', 'Lỗi văn phong: Từ "cực kì" mang tính khẩu ngữ, nên thay bằng từ học thuật trung tính', 'MEDIUM'),
            (r'\brất\s+là\b', 'rất / đáng kể', 'Lỗi văn phong: Cụm "rất là" mang tính văn nói, không phù hợp văn bản khoa học', 'MEDIUM'),
            (r'\bnói\s+chung\s+là\b', 'nhìn chung / tổng quan lại', 'Lỗi văn phong: Cụm "nói chung là" mang tính khẩu ngữ, nên dùng "nhìn chung"', 'MEDIUM'),
            (r'\bthì\s+là\s+mà\b', 'do đó / cụ thể là', 'Lỗi văn phong khẩu ngữ trong bài viết học thuật', 'HIGH'),

            # 5. Lỗi sai dấu thanh, mất dấu & nhầm lẫn học thuật Tiếng Việt phổ biến
            (r'\bchỉnh\s+tả\b', 'chính tả', 'Lỗi sai dấu thanh sắc/hỏi ("chính tả" mới đúng, không phải "chỉnh tả")', 'HIGH'),
            (r'\bđấng\s+kể\b', 'đáng kể', 'Lỗi nhầm thanh sắc / chữ a-â ("đáng kể", không phải "đấng kể")', 'HIGH'),
            (r'\bhệ\s+thóng\b', 'hệ thống', 'Lỗi mất mũ ô trong "hệ thống"', 'HIGH'),
            (r'\bđọc\s+lõi\b', 'đọc lỗi', 'Lỗi nhầm thanh hỏi/ngã ("lỗi", không phải "lõi")', 'HIGH'),
            (r'\blõi\s+chính\s+tả\b', 'lỗi chính tả', 'Lỗi nhầm thanh hỏi/ngã ("lỗi chính tả", không phải "lõi")', 'HIGH'),
            (r'\bphát\s+hiện\s+lõi\b', 'phát hiện lỗi', 'Lỗi nhầm thanh hỏi/ngã ("lỗi", không phải "lõi")', 'HIGH'),
            (r'\bnhận\s+diện\s+lõi\b', 'nhận diện lỗi', 'Lỗi nhầm thanh hỏi/ngã ("lỗi", không phải "lõi")', 'HIGH'),
            (r'\bsửa\s+lõi\b', 'sửa lỗi', 'Lỗi nhầm thanh hỏi/ngã ("sửa lỗi", không phải "sửa lõi")', 'HIGH'),
            (r'\bnhận\s+diên\b', 'nhận diện', 'Lỗi thiếu dấu nặng ("nhận diện")', 'HIGH'),
            (r'\btài\s+liêu\b', 'tài liệu', 'Lỗi thiếu dấu nặng ("tài liệu")', 'HIGH'),
            (r'\bkêt\s+quả\b', 'kết quả', 'Lỗi thiếu dấu sắc ("kết quả")', 'HIGH'),
            (r'\bphân\s+tich\b', 'phân tích', 'Lỗi thiếu dấu sắc ("phân tích")', 'HIGH'),
            (r'\bđánh\s+gia\b', 'đánh giá', 'Lỗi thiếu dấu sắc ("đánh giá")', 'HIGH'),
            (r'\btrình\s+bay\b', 'trình bày', 'Lỗi thiếu dấu huyền ("trình bày")', 'HIGH'),
            (r'\bphát\s+triên\b', 'phát triển', 'Lỗi thiếu dấu hỏi ("phát triển")', 'HIGH'),
            (r'\bứng\s+dung\b', 'ứng dụng', 'Lỗi thiếu dấu nặng ("ứng dụng")', 'HIGH'),
            (r'\bthực\s+hiên\b', 'thực hiện', 'Lỗi thiếu dấu nặng ("thực hiện")', 'HIGH'),
            (r'\bthiết\s+kê\b', 'thiết kế', 'Lỗi thiếu dấu sắc ("thiết kế")', 'HIGH'),
            (r'\bchất\s+lương\b', 'chất lượng', 'Lỗi thiếu dấu nặng ("chất lượng")', 'HIGH'),
            (r'\bmô\s+hinh\b', 'mô hình', 'Lỗi thiếu dấu huyền ("mô hình")', 'HIGH'),
            (r'\bthuật\s+toan\b', 'thuật toán', 'Lỗi thiếu dấu sắc ("thuật toán")', 'HIGH'),
            (r'\bnghiên\s+cuu\b', 'nghiên cứu', 'Lỗi thiếu dấu sắc/mũ ("nghiên cứu")', 'HIGH'),
            (r'\bsử\s+dung\b', 'sử dụng', 'Lỗi thiếu dấu nặng ("sử dụng")', 'HIGH'),
            (r'\bxây\s+dưng\b', 'xây dựng', 'Lỗi thiếu dấu nặng ("xây dựng")', 'HIGH'),
            (r'\bkết\s+luân\b', 'kết luận', 'Lỗi thiếu dấu nặng ("kết luận")', 'HIGH'),
            (r'\bgiải\s+phap\b', 'giải pháp', 'Lỗi thiếu dấu sắc ("giải pháp")', 'HIGH'),
            (r'\bvấn\s+đê\b', 'vấn đề', 'Lỗi thiếu dấu huyền ("vấn đề")', 'HIGH'),
            (r'\bphương\s+phap\b', 'phương pháp', 'Lỗi thiếu dấu sắc ("phương pháp")', 'HIGH'),
            (r'\bkhả\s+nang\b', 'khả năng', 'Lỗi thiếu mũ ă ("khả năng")', 'HIGH'),
            (r'\bcơ\s+sơ\b', 'cơ sở', 'Lỗi thiếu dấu hỏi ("cơ sở")', 'HIGH'),
            (r'\btrực\s+tiêp\b', 'trực tiếp', 'Lỗi thiếu dấu sắc ("trực tiếp")', 'HIGH'),
            (r'\btương\s+tư\b', 'tương tự', 'Lỗi thiếu dấu nặng ("tương tự")', 'HIGH'),
            (r'\bkiểm\s+chưng\b', 'kiểm chứng', 'Lỗi thiếu dấu sắc ("kiểm chứng")', 'HIGH'),
            (r'\bchính\s+xac\b', 'chính xác', 'Lỗi thiếu dấu sắc ("chính xác")', 'HIGH'),
            (r'\bchính\s+xát\b', 'chính xác', 'Lỗi phụ âm cuối c/t ("chính xác")', 'HIGH'),
            (r'\btrách\s+nhiêm\b', 'trách nhiệm', 'Lỗi thiếu dấu nặng ("trách nhiệm")', 'HIGH'),
            (r'\bđộc\s+lâp\b', 'độc lập', 'Lỗi thiếu dấu nặng ("độc lập")', 'HIGH'),
            (r'\bđịnh\s+lương\b', 'định lượng', 'Lỗi thiếu dấu nặng ("định lượng")', 'HIGH'),
            (r'\btổng\s+thê\b', 'tổng thể', 'Lỗi thiếu dấu hỏi ("tổng thể")', 'HIGH'),
            (r'\bcâu\s+truc\b', 'cấu trúc', 'Lỗi thiếu dấu sắc ("cấu trúc")', 'HIGH'),
            (r'\bsố\s+liêu\b', 'số liệu', 'Lỗi thiếu dấu nặng ("số liệu")', 'HIGH'),
            (r'\btự\s+đông\b', 'tự động', 'Lỗi thiếu dấu nặng ("tự động")', 'HIGH'),
            (r'\bmục\s+đich\b', 'mục đích', 'Lỗi thiếu dấu sắc ("mục đích")', 'HIGH'),
            (r'\bbáo\s+cao\b', 'báo cáo', 'Lỗi thiếu dấu sắc ("báo cáo")', 'HIGH'),
            (r'\bluận\s+van\b', 'luận văn', 'Lỗi thiếu mũ ă ("luận văn")', 'HIGH'),
            (r'\bsinh\s+vien\b', 'sinh viên', 'Lỗi thiếu mũ ê ("sinh viên")', 'HIGH'),
            (r'\bhọc\s+thuât\b', 'học thuật', 'Lỗi thiếu dấu nặng ("học thuật")', 'HIGH'),
            (r'\bkhái\s+quat\b', 'khái quát', 'Lỗi thiếu dấu sắc ("khái quát")', 'HIGH'),
            (r'\btiêu\s+chi\b', 'tiêu chí', 'Lỗi thiếu dấu sắc ("tiêu chí")', 'HIGH'),
            (r'\bđề\s+tai\b', 'đề tài', 'Lỗi thiếu dấu huyền ("đề tài")', 'HIGH'),
            (r'\bnâng\s+cap\b', 'nâng cấp', 'Lỗi thiếu mũ â và dấu sắc ("nâng cấp")', 'HIGH'),
            (r'\bcải\s+tiên\b', 'cải tiến', 'Lỗi thiếu dấu sắc ("cải tiến")', 'HIGH'),
            (r'\bhiển\s+thi\b', 'hiển thị', 'Lỗi thiếu dấu nặng ("hiển thị")', 'HIGH'),
            (r'\bcông\s+cu\b', 'công cụ', 'Lỗi thiếu dấu nặng ("công cụ")', 'HIGH'),
            (r'\bnhư\s+vây\b', 'như vậy', 'Lỗi thiếu dấu nặng ("như vậy")', 'HIGH'),
            (r'\btuy\s+nhien\b', 'tuy nhiên', 'Lỗi thiếu mũ ê ("tuy nhiên")', 'HIGH'),
            (r'\bđặc\s+biêt\b', 'đặc biệt', 'Lỗi thiếu dấu nặng ("đặc biệt")', 'HIGH'),
            (r'\bquan\s+trong\b', 'quan trọng', 'Lỗi thiếu dấu nặng ("quan trọng")', 'HIGH'),
            (r'\bhiệu\s+qua\b', 'hiệu quả', 'Lỗi thiếu dấu hỏi ("hiệu quả")', 'HIGH'),
            (r'\btôi\s+ưu\b', 'tối ưu', 'Lỗi thiếu dấu sắc ("tối ưu")', 'HIGH'),
            (r'\bxác\s+đinh\b', 'xác định', 'Lỗi thiếu dấu nặng ("xác định")', 'HIGH'),
            (r'\bhoàn\s+thiên\b', 'hoàn thiện', 'Lỗi thiếu dấu nặng ("hoàn thiện")', 'HIGH'),
            (r'\bcập\s+nhât\b', 'cập nhật', 'Lỗi thiếu dấu nặng ("cập nhật")', 'HIGH'),
            (r'\bbảo\s+mât\b', 'bảo mật', 'Lỗi thiếu dấu nặng ("bảo mật")', 'HIGH'),
            (r'\btích\s+hơp\b', 'tích hợp', 'Lỗi thiếu dấu nặng ("tích hợp")', 'HIGH'),
            (r'\bkiêm\s+tra\b', 'kiểm tra', 'Lỗi thiếu dấu hỏi ("kiểm tra")', 'HIGH'),
            # 6. Nhầm lẫn ngữ cảnh & thiếu dấu thanh phổ biến (v4.4)
            (r'\b(?:để|cần|nên|phải|sẽ|được)\s+giành\s+(?:cho|thời\s+gian|sự|nguồn|phần)\b', 'dành', 'Nhầm lẫn từ vựng "giành" (tranh đoạt) và "dành" (trao tặng/bố trí)', 'HIGH'),
            (r'\bdành\s+(?:giải|chiến\s+thắng|huy\s+chương|học\s+bổng|vị\s+trí|quyền)\b', 'giành', 'Nhầm lẫn từ vựng "dành" với "giành" (đạt được/tranh lấy)', 'HIGH'),
            (r'\bchuẩn\s+bì\b', 'chuẩn bị', 'Lỗi thanh điệu/chính tả ("chuẩn bị")', 'HIGH'),
            (r'\blam\s+việc\b', 'làm việc', 'Lỗi thiếu dấu huyền ("làm việc")', 'HIGH'),
            (r'\bchỉnh\s+tả\b', 'chính tả', 'Lỗi chính tả ("chính tả", không phải "chỉnh tả")', 'HIGH'),
            (r'\bđáng\s+kê\b', 'đáng kể', 'Lỗi thiếu dấu hỏi ("đáng kể")', 'HIGH'),
            (r'\bxuất\s+xắc\b', 'xuất sắc', 'Lỗi phụ âm đầu "x/s": Chuẩn chính tả là "xuất sắc"', 'HIGH'),
            (r'\bchân\s+trọng\b', 'trân trọng', 'Lỗi phụ âm đầu "ch/tr": Chuẩn chính tả là "trân trọng"', 'HIGH'),
            (r'\bchương\s+trinh\b', 'chương trình', 'Lỗi thiếu dấu huyền ("chương trình")', 'HIGH'),
            (r'\bphương\s+phap\b', 'phương pháp', 'Lỗi thiếu dấu sắc ("phương pháp")', 'HIGH'),
            (r'\bnghiên\s+cưu\b', 'nghiên cứu', 'Lỗi thiếu dấu sắc ("nghiên cứu")', 'HIGH'),
            (r'\bđánh\s+gia\b', 'đánh giá', 'Lỗi thiếu dấu sắc ("đánh giá")', 'HIGH'),
            (r'\bchất\s+lương\b', 'chất lượng', 'Lỗi thiếu dấu nặng ("chất lượng")', 'HIGH'),
            (r'\bdữ\s+liêu\b', 'dữ liệu', 'Lỗi thiếu dấu nặng ("dữ liệu")', 'HIGH'),
            (r'\bmô\s+hinh\b', 'mô hình', 'Lỗi thiếu dấu huyền ("mô hình")', 'HIGH'),
            (r'\bthuật\s+toan\b', 'thuật toán', 'Lỗi thiếu dấu sắc ("thuật toán")', 'HIGH'),
        ]

        # Quy tắc viết hoa danh từ riêng & cơ quan nhà nước (quét phân biệt hoa/thường với flags=0)
        self.vi_case_sensitive_rules: List[Tuple[str, str, str, str]] = [
            (r'\b(?:việt\s+nam|Việt\s+nam|việt\s+Nam)\b', 'Việt Nam', 'Quy tắc viết hoa (NĐ 30/2020/NĐ-CP): Tên quốc gia "Việt Nam" phải viết hoa chữ cái đầu mỗi tiếng', 'HIGH'),
            (r'\b(?:hà\s+nội|Hà\s+nội|hà\s+Nội)\b', 'Hà Nội', 'Quy tắc viết hoa địa danh hành chính: "Hà Nội" phải viết hoa cả hai tiếng', 'HIGH'),
            (r'\b(?:hồ\s+chí\s+minh|Hồ\s+chí\s+minh|Hồ\s+Chí\s+minh|hồ\s+Chí\s+Minh)\b', 'Hồ Chí Minh', 'Quy tắc viết hoa tên riêng/địa danh: "Hồ Chí Minh" phải viết hoa chữ cái đầu tất cả các tiếng', 'HIGH'),
            (r'\b(?:đà\s+nẵng|Đà\s+nẵng|đà\s+Nẵng)\b', 'Đà Nẵng', 'Quy tắc viết hoa địa danh: "Đà Nẵng" phải viết hoa cả hai tiếng', 'HIGH'),
            (r'\b(?:cộng\s+hòa\s+xã\s+hội\s+chủ\s+nghĩa|Cộng\s+hòa\s+xã\s+hội\s+chủ\s+nghĩa)\b', 'Cộng hòa Xã hội Chủ nghĩa', 'Quy tắc viết hoa quốc hiệu theo NĐ 30/2020/NĐ-CP', 'MEDIUM'),
            (r'\bchính\s+phủ\s+(?:việt\s+nam|Việt\s+Nam)\b', 'Chính phủ Việt Nam', 'Quy tắc viết hoa tên cơ quan nhà nước theo NĐ 30/2020/NĐ-CP', 'MEDIUM'),
            (r'\bbộ\s+giáo\s+dục\s+và\s+đào\s+tạo\b', 'Bộ Giáo dục và Đào tạo', 'Quy tắc viết hoa tên cơ quan bộ ngành theo NĐ 30/2020/NĐ-CP', 'MEDIUM'),
            (r'\b(?:đại\s+học\s+quốc\s+gia|Đại\s+học\s+quốc\s+gia)\b', 'Đại học Quốc gia', 'Quy tắc viết hoa tên cơ sở giáo dục đại học theo NĐ 30/2020/NĐ-CP', 'LOW'),
        ]

    def _init_english_rules(self):
        """
        Quy chuẩn đối soát chính tả, ngữ pháp & văn phong Tiếng Anh học thuật (IEEE / APA / Chicago).
        """
        self.en_spelling_pairs: List[Tuple[str, str, str, str]] = [
            # 1. Academic & Technical Misspellings
            (r'\babberation\b', 'aberration', 'Misspelling: "aberration" has one "b" and double "r"', 'HIGH'),
            (r'\babscence\b', 'absence', 'Misspelling: "absence" is spelled with "s", not "sc"', 'HIGH'),
            (r'\baccomodate\b', 'accommodate', 'Misspelling: "accommodate" requires double "c" and double "m"', 'HIGH'),
            (r'\baccomodation\b', 'accommodation', 'Misspelling: "accommodation" requires double "c" and double "m"', 'HIGH'),
            (r'\bachive\b', 'achieve', 'Misspelling: "achieve" requires "i" before "e"', 'HIGH'),
            (r'\bachievment\b', 'achievement', 'Misspelling: "achievement" retains the "e" after "v"', 'HIGH'),
            (r'\backnowlege\b', 'acknowledge', 'Misspelling: Missing "d" in "acknowledge"', 'HIGH'),
            (r'\backnowlegement\b', 'acknowledgement', 'Misspelling: Missing "d" in "acknowledgement"', 'HIGH'),
            (r'\baquire\b', 'acquire', 'Misspelling: "acquire" requires "cq"', 'HIGH'),
            (r'\balgoritm\b', 'algorithm', 'Misspelling: "algorithm" requires "th"', 'HIGH'),
            (r'\banalize\b', 'analyze', 'Misspelling: "analyze" (US) or "analyse" (UK) is standard academic spelling', 'HIGH'),
            (r'\baparent\b', 'apparent', 'Misspelling: "apparent" requires double "p"', 'HIGH'),
            (r'\baproximate\b', 'approximate', 'Misspelling: "approximate" requires double "p"', 'HIGH'),
            (r'\bapproximatly\b', 'approximately', 'Misspelling: Missing "e" in "approximately"', 'HIGH'),
            (r'\barguement\b', 'argument', 'Misspelling: "argument" drops the "e" from "argue"', 'HIGH'),
            (r'\bartifical\b', 'artificial', 'Misspelling: Missing "i" in "artificial"', 'HIGH'),
            (r'\bassymetry\b', 'asymmetry', 'Misspelling: "asymmetry" has one "s" and double "m"', 'HIGH'),
            (r'\bbeleive\b', 'believe', 'Misspelling: "believe" requires "i" before "e"', 'HIGH'),
            (r'\bcalender\b', 'calendar', 'Misspelling: "calendar" ends with "-ar"', 'HIGH'),
            (r'\bcatagory\b', 'category', 'Misspelling: "category" has an "e", not an "a", after "t"', 'HIGH'),
            (r'\bcollegue\b', 'colleague', 'Misspelling: "colleague" requires "-eague"', 'HIGH'),
            (r'\bcommited\b', 'committed', 'Misspelling: "committed" requires double "m" and double "t"', 'HIGH'),
            (r'\bcommitee\b', 'committee', 'Misspelling: "committee" requires double "m", double "t", and double "e"', 'HIGH'),
            (r'\bcomparision\b', 'comparison', 'Misspelling: "comparison" does not have an "i" after "r"', 'HIGH'),
            (r'\bcompatable\b', 'compatible', 'Misspelling: "compatible" ends with "-ible"', 'HIGH'),
            (r'\bconcieve\b', 'conceive', 'Rule: "e" before "i" after "c" ("conceive")', 'HIGH'),
            (r'\bconcious\b', 'conscious', 'Misspelling: "conscious" requires "sc"', 'HIGH'),
            (r'\bconscensus\b', 'consensus', 'Misspelling: "consensus" is spelled with "s", not "sc"', 'HIGH'),
            (r'\bconsistant\b', 'consistent', 'Misspelling: "consistent" ends with "-ent"', 'HIGH'),
            (r'\binconsistant\b', 'inconsistent', 'Misspelling: "inconsistent" ends with "-ent"', 'HIGH'),
            (r'\bcontraversy\b', 'controversy', 'Misspelling: "controversy" has an "o" after "tr"', 'HIGH'),
            (r'\bcorrellation\b', 'correlation', 'Misspelling: "correlation" has double "r" and single "l"', 'HIGH'),
            (r'\bcorelation\b', 'correlation', 'Misspelling: "correlation" requires double "r"', 'HIGH'),
            (r'\bcritisism\b', 'criticism', 'Misspelling: "criticism" is spelled with "c", not "s"', 'HIGH'),
            (r'\bcurricullum\b', 'curriculum', 'Misspelling: "curriculum" has a single "l"', 'HIGH'),
            (r'\bdecieve\b', 'deceive', 'Rule: "e" before "i" after "c" ("deceive")', 'HIGH'),
            (r'\bdefinately\b', 'definitely', 'Misspelling: "definitely" is spelled with "-ite-", not "-ate-"', 'HIGH'),
            (r'\bdefinitly\b', 'definitely', 'Misspelling: Missing "e" in "definitely"', 'HIGH'),
            (r'\bdependance\b', 'dependence', 'Misspelling: "dependence" ends with "-ence"', 'HIGH'),
            (r'\bdevelopement\b', 'development', 'Misspelling: "development" has no "e" after "p"', 'HIGH'),
            (r'\bdiffrence\b', 'difference', 'Misspelling: Missing "e" in "difference"', 'HIGH'),
            (r'\bdilema\b', 'dilemma', 'Misspelling: "dilemma" requires double "m"', 'HIGH'),
            (r'\bdisapear\b', 'disappear', 'Misspelling: "disappear" requires single "s" and double "p"', 'HIGH'),
            (r'\bdisapoint\b', 'disappoint', 'Misspelling: "disappoint" requires double "p"', 'HIGH'),
            (r'\bdiscrepency\b', 'discrepancy', 'Misspelling: "discrepancy" ends with "-ancy"', 'HIGH'),
            (r'\befficent\b', 'efficient', 'Misspelling: "efficient" requires "-icient"', 'HIGH'),
            (r'\bembarass\b', 'embarrass', 'Misspelling: "embarrass" has double "r" and double "s"', 'HIGH'),
            (r'\bempahsis\b', 'emphasis', 'Misspelling: "emphasis" is the correct spelling', 'HIGH'),
            (r'\benviroment\b', 'environment', 'Misspelling: Missing "n" before "m" in "environment"', 'HIGH'),
            (r'\benviromental\b', 'environmental', 'Misspelling: Missing "n" before "m" in "environmental"', 'HIGH'),
            (r'\bequiptment\b', 'equipment', 'Misspelling: "equipment" has no "t" after "p"', 'HIGH'),
            (r'\bexagerate\b', 'exaggerate', 'Misspelling: "exaggerate" requires double "g"', 'HIGH'),
            (r'\bexcellance\b', 'excellence', 'Misspelling: "excellence" ends with "-ence"', 'HIGH'),
            (r'\bexistance\b', 'existence', 'Misspelling: "existence" ends with "-ence"', 'HIGH'),
            (r'\bexperiance\b', 'experience', 'Misspelling: "experience" ends with "-ence"', 'HIGH'),
            (r'\bfascilitate\b', 'facilitate', 'Misspelling: "facilitate" is spelled with "c", not "sc"', 'HIGH'),
            (r'\bfeasable\b', 'feasible', 'Misspelling: "feasible" ends with "-ible"', 'HIGH'),
            (r'\bforiegn\b', 'foreign', 'Misspelling: "foreign" is spelled "-ei-"', 'HIGH'),
            (r'\bfourty\b', 'forty', 'Misspelling: "forty" drops the "u"', 'MEDIUM'),
            (r'\bfundemental\b', 'fundamental', 'Misspelling: "fundamental" has an "a" after "d"', 'HIGH'),
            (r'\bgeneraly\b', 'generally', 'Misspelling: "generally" requires double "l"', 'MEDIUM'),
            (r'\bgoverment\b', 'government', 'Misspelling: Missing "n" in "government"', 'HIGH'),
            (r'\bgrammer\b', 'grammar', 'Misspelling: "grammar" ends with "-ar"', 'HIGH'),
            (r'\bguarentee\b', 'guarantee', 'Misspelling: "guarantee" is spelled "guar-"', 'HIGH'),
            (r'\bharrass\b', 'harass', 'Misspelling: "harass" has one "r" and double "s"', 'HIGH'),
            (r'\bhiearchy\b', 'hierarchy', 'Misspelling: Missing "r" after "e" in "hierarchy"', 'HIGH'),
            (r'\bimmediatly\b', 'immediately', 'Misspelling: Missing "e" before "-ly" in "immediately"', 'HIGH'),
            (r'\bimplementaion\b', 'implementation', 'Misspelling: Missing "t" in "implementation"', 'HIGH'),
            (r'\bindependant\b', 'independent', 'Misspelling: "independent" ends with "-ent"', 'HIGH'),
            (r'\bindependantly\b', 'independently', 'Misspelling: "independently" ends with "-ently"', 'HIGH'),
            (r'\bindispensible\b', 'indispensable', 'Misspelling: "indispensable" ends with "-able"', 'HIGH'),
            (r'\binfluencial\b', 'influential', 'Misspelling: "influential" is spelled with "t", not "c"', 'HIGH'),
            (r'\binitally\b', 'initially', 'Misspelling: Missing "i" before "-ally" in "initially"', 'HIGH'),
            (r'\bintelegence\b', 'intelligence', 'Misspelling: "intelligence" requires double "l" and "-igence"', 'HIGH'),
            (r'\binteligence\b', 'intelligence', 'Misspelling: "intelligence" requires double "l"', 'HIGH'),
            (r'\bintergrate\b', 'integrate', 'Misspelling: "integrate" has no "r" before "g"', 'HIGH'),
            (r'\bintergration\b', 'integration', 'Misspelling: "integration" has no "r" before "g"', 'HIGH'),
            (r'\binterupt\b', 'interrupt', 'Misspelling: "interrupt" requires double "r"', 'HIGH'),
            (r'\birrelevent\b', 'irrelevant', 'Misspelling: "irrelevant" ends with "-ant"', 'HIGH'),
            (r'\bknowlege\b', 'knowledge', 'Misspelling: Missing "d" in "knowledge"', 'HIGH'),
            (r'\blabratory\b', 'laboratory', 'Misspelling: Missing "o" in "laboratory"', 'HIGH'),
            (r'\blibary\b', 'library', 'Misspelling: Missing first "r" in "library"', 'HIGH'),
            (r'\bmaintainance\b', 'maintenance', 'Misspelling: "maintenance" is spelled "-ten-"', 'HIGH'),
            (r'\bmanagment\b', 'management', 'Misspelling: Missing "e" after "g" in "management"', 'HIGH'),
            (r'\bmathmatics\b', 'mathematics', 'Misspelling: Missing "e" in "mathematics"', 'HIGH'),
            (r'\bmeasurment\b', 'measurement', 'Misspelling: Missing "e" after "r" in "measurement"', 'HIGH'),
            (r'\bmethodolgy\b', 'methodology', 'Misspelling: Missing "o" in "methodology"', 'HIGH'),
            (r'\bmispell\b', 'misspell', 'Misspelling: "misspell" requires double "s"', 'MEDIUM'),
            (r'\bneccessary\b', 'necessary', 'Misspelling: "necessary" has one "c" and double "s"', 'HIGH'),
            (r'\bunneccessary\b', 'unnecessary', 'Misspelling: "unnecessary" has one "c" and double "s"', 'HIGH'),
            (r'\bnoticable\b', 'noticeable', 'Misspelling: "noticeable" retains the "e"', 'MEDIUM'),
            (r'\boccurance\b', 'occurrence', 'Misspelling: "occurrence" requires double "r" and "-ence"', 'HIGH'),
            (r'\boccured\b', 'occurred', 'Misspelling: Past tense of "occur" doubles the "r" ("occurred")', 'HIGH'),
            (r'\bomision\b', 'omission', 'Misspelling: "omission" requires double "s"', 'HIGH'),
            (r'\bommision\b', 'omission', 'Misspelling: "omission" has one "m" and double "s"', 'HIGH'),
            (r'\boptimze\b', 'optimize', 'Misspelling: Missing "i" in "optimize"', 'HIGH'),
            (r'\borigional\b', 'original', 'Misspelling: "original" has no "o" after "i"', 'HIGH'),
            (r'\bpercieve\b', 'perceive', 'Rule: "e" before "i" after "c" ("perceive")', 'HIGH'),
            (r'\bperfromance\b', 'performance', 'Misspelling: Typo in "performance"', 'HIGH'),
            (r'\bperformence\b', 'performance', 'Misspelling: "performance" ends with "-ance"', 'HIGH'),
            (r'\bpermenant\b', 'permanent', 'Misspelling: "permanent" has an "a" after "m"', 'HIGH'),
            (r'\bpersistant\b', 'persistent', 'Misspelling: "persistent" ends with "-ent"', 'HIGH'),
            (r'\bphenomenom\b', 'phenomenon', 'Misspelling: Singular is "phenomenon" (ends with "n")', 'HIGH'),
            (r'\bplagarism\b', 'plagiarism', 'Misspelling: Missing "i" in "plagiarism"', 'HIGH'),
            (r'\bposession\b', 'possession', 'Misspelling: "possession" requires double "s" twice', 'HIGH'),
            (r'\bpreceed\b', 'precede', 'Misspelling: "precede" is spelled "-cede"', 'HIGH'),
            (r'\bpresense\b', 'presence', 'Misspelling: "presence" ends with "-ence"', 'HIGH'),
            (r'\bpriviledge\b', 'privilege', 'Misspelling: "privilege" has no "d"', 'HIGH'),
            (r'\bprobablity\b', 'probability', 'Misspelling: Missing "i" in "probability"', 'HIGH'),
            (r'\bpronounciation\b', 'pronunciation', 'Misspelling: "pronunciation" is spelled "-nun-", not "-noun-"', 'HIGH'),
            (r'\bpsuedo\b', 'pseudo', 'Misspelling: "pseudo" starts with "ps-eu-"', 'HIGH'),
            (r'\bpublically\b', 'publicly', 'Misspelling: "publicly" is standard academic English', 'MEDIUM'),
            (r'\bquestionaire\b', 'questionnaire', 'Misspelling: "questionnaire" requires double "n"', 'HIGH'),
            (r'\brecieve\b', 'receive', 'Rule: "e" before "i" after "c" ("receive")', 'HIGH'),
            (r'\brecieved\b', 'received', 'Rule: "e" before "i" after "c" ("received")', 'HIGH'),
            (r'\breccommend\b', 'recommend', 'Misspelling: "recommend" has one "c" and double "m"', 'HIGH'),
            (r'\brecomend\b', 'recommend', 'Misspelling: "recommend" requires double "m"', 'HIGH'),
            (r'\breferance\b', 'reference', 'Misspelling: "reference" ends with "-ence"', 'HIGH'),
            (r'\brefered\b', 'referred', 'Misspelling: "referred" doubles the "r"', 'HIGH'),
            (r'\brelevent\b', 'relevant', 'Misspelling: "relevant" ends with "-ant"', 'HIGH'),
            (r'\brepitition\b', 'repetition', 'Misspelling: "repetition" has an "e" after "p"', 'HIGH'),
            (r'\bresistence\b', 'resistance', 'Misspelling: "resistance" ends with "-ance"', 'HIGH'),
            (r'\brythm\b', 'rhythm', 'Misspelling: "rhythm" requires "h" after "r"', 'HIGH'),
            (r'\bseperate\b', 'separate', 'Misspelling: "separate" has an "a" in the middle, not an "e"', 'HIGH'),
            (r'\bseperately\b', 'separately', 'Misspelling: "separately" has an "a" after "p"', 'HIGH'),
            (r'\bsignificient\b', 'significant', 'Misspelling: "significant" ends with "-cant"', 'HIGH'),
            (r'\bsimiliar\b', 'similar', 'Misspelling: "similar" has no "i" after "l"', 'HIGH'),
            (r'\bstatisitcs\b', 'statistics', 'Misspelling: Typo in "statistics"', 'HIGH'),
            (r'\bsubsequant\b', 'subsequent', 'Misspelling: "subsequent" ends with "-ent"', 'HIGH'),
            (r'\bsuccesful\b', 'successful', 'Misspelling: "successful" requires double "c" and double "s"', 'HIGH'),
            (r'\bsuccessfull\b', 'successful', 'Misspelling: "successful" ends with a single "l"', 'HIGH'),
            (r'\bsucessful\b', 'successful', 'Misspelling: "successful" requires double "c"', 'HIGH'),
            (r'\bsufficent\b', 'sufficient', 'Misspelling: Missing "i" after "c" in "sufficient"', 'HIGH'),
            (r'\bsupercede\b', 'supersede', 'Misspelling: "supersede" is spelled with "s", not "c"', 'HIGH'),
            (r'\bsupress\b', 'suppress', 'Misspelling: "suppress" requires double "p"', 'HIGH'),
            (r'\bsuprise\b', 'surprise', 'Misspelling: Missing first "r" in "surprise"', 'HIGH'),
            (r'\btechnichal\b', 'technical', 'Misspelling: "technical" has no "h" after "c"', 'HIGH'),
            (r'\btemperture\b', 'temperature', 'Misspelling: Missing "a" in "temperature"', 'HIGH'),
            (r'\btendancy\b', 'tendency', 'Misspelling: "tendency" ends with "-ency"', 'HIGH'),
            (r'\btherefor\b', 'therefore', 'Misspelling: "therefore" ends with an "e"', 'HIGH'),
            (r'\bthreshhold\b', 'threshold', 'Misspelling: "threshold" has only one "h" in the middle', 'MEDIUM'),
            (r'\btransfered\b', 'transferred', 'Misspelling: "transferred" doubles the final "r"', 'HIGH'),
            (r'\btruely\b', 'truly', 'Misspelling: "truly" drops the "e"', 'MEDIUM'),
            (r'\bunforseen\b', 'unforeseen', 'Misspelling: Missing "e" after "r" in "unforeseen"', 'HIGH'),
            (r'\bunfortunatly\b', 'unfortunately', 'Misspelling: Missing "e" in "unfortunately"', 'HIGH'),
            (r'\buntill\b', 'until', 'Misspelling: "until" ends with a single "l"', 'MEDIUM'),
            (r'\bvarience\b', 'variance', 'Misspelling: "variance" ends with "-ance"', 'HIGH'),
            (r'\bvisable\b', 'visible', 'Misspelling: "visible" ends with "-ible"', 'HIGH'),
            (r'\bwether\b', 'whether', 'Misspelling: Missing "h" in "whether"', 'HIGH'),
            (r'\bwithold\b', 'withhold', 'Misspelling: "withhold" requires double "h"', 'HIGH'),
            (r'\bteh\b', 'the', 'Common typo: "teh" -> "the"', 'HIGH'),
            (r'\bhte\b', 'the', 'Common typo: "hte" -> "the"', 'HIGH'),
            (r'\badn\b', 'and', 'Common typo: "adn" -> "and"', 'HIGH'),
            (r'\btaht\b', 'that', 'Common typo: "taht" -> "that"', 'HIGH'),
            (r'\bwiht\b', 'with', 'Common typo: "wiht" -> "with"', 'HIGH'),
            (r'\brecive\b', 'receive', 'Misspelling: "receive" has "ei" after "c"', 'HIGH'),
            (r'\boccuring\b', 'occurring', 'Misspelling: "occurring" doubles the "r"', 'HIGH'),
            (r'\bseperated\b', 'separated', 'Misspelling: "separated" has "-par-"', 'HIGH'),
            (r'\bparamter\b', 'parameter', 'Misspelling: Missing "e" in "parameter"', 'HIGH'),
            (r'\balgoritms\b', 'algorithms', 'Misspelling: "algorithms" requires "th"', 'HIGH'),
            (r'\bproccess\b', 'process', 'Misspelling: "process" has a single "c"', 'HIGH'),
            (r'\bdatset\b', 'dataset', 'Misspelling: Missing "a" in "dataset"', 'HIGH'),
            (r'\breuslt\b', 'result', 'Typo: "reuslt" -> "result"', 'HIGH'),
            (r'\breuslts\b', 'results', 'Typo: "reuslts" -> "results"', 'HIGH'),
            (r'\banalysys\b', 'analysis', 'Misspelling: "analysis" ends with "-sis"', 'HIGH'),
            (r'\bevlauation\b', 'evaluation', 'Typo: "evlauation" -> "evaluation"', 'HIGH'),
            (r'\bacuracy\b', 'accuracy', 'Misspelling: "accuracy" requires double "c"', 'HIGH'),
            (r'\bprecison\b', 'precision', 'Misspelling: Missing "i" before "o" in "precision"', 'HIGH'),

            # 2. Academic English Grammar, Uncountable Nouns & Subject-Verb Agreement (IEEE / APA)
            (r'\binformations\b', 'information', 'Grammar error: "information" is an uncountable noun in English and cannot be pluralized', 'HIGH'),
            (r'\bresearches\b', 'research / studies', 'Academic grammar: "research" is uncountable; use "research" or "studies"', 'HIGH'),
            (r'\bequipments\b', 'equipment', 'Grammar error: "equipment" is an uncountable noun and has no plural form', 'HIGH'),
            (r'\bevidences\b', 'evidence', 'Academic grammar: "evidence" is uncountable in standard academic prose', 'HIGH'),
            (r'\bknowledges\b', 'knowledge', 'Grammar error: "knowledge" is an uncountable noun', 'HIGH'),
            (r'\bsoftwares\b', 'software', 'Grammar error: "software" is uncountable; use "software" or "software packages"', 'HIGH'),
            (r'\bhardwares\b', 'hardware', 'Grammar error: "hardware" is an uncountable noun', 'HIGH'),
            (r'\bfeedbacks\b', 'feedback', 'Grammar error: "feedback" is an uncountable noun', 'HIGH'),
            (r'\badvices\b', 'advice', 'Grammar error: "advice" is an uncountable noun', 'HIGH'),
            (r'\ba\s+hour\b', 'an hour', 'Article grammar error: Use "an" before silent "h" in "hour"', 'HIGH'),
            (r'\ba\s+honest\b', 'an honest', 'Article grammar error: Use "an" before silent "h" in "honest"', 'HIGH'),
            (r'\ba\s+honor\b', 'an honor', 'Article grammar error: Use "an" before silent "h" in "honor"', 'HIGH'),
            (r'\ban\s+university\b', 'a university', 'Article grammar error: "university" begins with consonant sound /ju:/', 'HIGH'),
            (r'\ban\s+european\b', 'a European', 'Article grammar error: "European" begins with consonant sound /ju:/', 'HIGH'),
            (r'\ban\s+unique\b', 'a unique', 'Article grammar error: "unique" begins with consonant sound /ju:/', 'HIGH'),
            (r'\ban\s+useful\b', 'a useful', 'Article grammar error: "useful" begins with consonant sound /ju:/', 'HIGH'),
            (r'\bmore\s+better\b', 'better / much better', 'Grammar redundancy: Double comparative ("more better")', 'HIGH'),
            (r'\bmore\s+easier\b', 'easier', 'Grammar redundancy: Double comparative ("more easier")', 'HIGH'),
            (r'\bmore\s+faster\b', 'faster', 'Grammar redundancy: Double comparative ("more faster")', 'HIGH'),
            (r'\bmore\s+higher\b', 'higher', 'Grammar redundancy: Double comparative ("more higher")', 'HIGH'),
            (r'\bmore\s+accurate\s+than\s+more\b', 'more accurate than', 'Grammar redundancy in comparative clause', 'MEDIUM'),
            (r'\birregardless\b', 'regardless', 'Non-standard word: Use "regardless" in academic writing', 'HIGH'),
            (r'\bcould\s+of\b', 'could have', 'Grammar error: Use modal auxiliary "could have", not "could of"', 'HIGH'),
            (r'\bshould\s+of\b', 'should have', 'Grammar error: Use modal auxiliary "should have", not "should of"', 'HIGH'),
            (r'\bwould\s+of\b', 'would have', 'Grammar error: Use modal auxiliary "would have", not "would of"', 'HIGH'),
            (r'\bmust\s+of\b', 'must have', 'Grammar error: Use modal auxiliary "must have", not "must of"', 'HIGH'),
            (r'\bthis\s+(?:results|findings|methods|models|experiments|studies|approaches|parameters|factors|values)\b', 'these + plural noun', 'Determiner-noun number disagreement: "this" (singular) used before plural noun', 'HIGH'),
            (r'\bthese\s+(?:result|finding|method|model|experiment|study|approach|parameter|factor)\b', 'this + singular noun', 'Determiner-noun number disagreement: "these" (plural) used before singular noun', 'HIGH'),
            (r'\bmany\s+(?:information|research|evidence|equipment|knowledge|literature)\b', 'much / a large amount of', 'Quantifier error: "many" cannot modify uncountable nouns', 'HIGH'),
            (r'\bdepend\s+in\b', 'depend on', 'Preposition collocation error: Standard academic usage is "depend on"', 'HIGH'),
            (r'\bfocus\s+in\b', 'focus on', 'Preposition collocation error: Standard usage is "focus on"', 'MEDIUM'),
            (r'\baccording\s+with\b', 'according to / in accordance with', 'Preposition collocation error: Use "according to" or "in accordance with"', 'HIGH'),
            (r'\bdifferent\s+than\b', 'different from', 'Academic style (APA/IEEE): Prefer "different from" over "different than"', 'MEDIUM'),
            (r'\bsuperior\s+than\b', 'superior to', 'Comparative collocation error: "superior" takes preposition "to", not "than"', 'HIGH'),
            (r'\binferior\s+than\b', 'inferior to', 'Comparative collocation error: "inferior" takes preposition "to", not "than"', 'HIGH'),
            (r'\bprior\s+than\b', 'prior to', 'Preposition collocation error: "prior" takes "to", not "than"', 'HIGH'),
            (r'\bcapable\s+to\s+\w+\b', 'capable of + V-ing', 'Collocation error: Use "capable of [gerund]" instead of "capable to"', 'HIGH'),
            (r'\bto\s+loose\s+(?:data|accuracy|information|weight|control|precision)\b', 'to lose', 'Word confusion: "loose" (adjective) vs "lose" (verb)', 'HIGH'),
            (r'\bhave\s+an\s+affect\s+on\b', 'have an effect on', 'Word confusion: "effect" is the noun, "affect" is the verb', 'HIGH'),
            # 3. Additional Generic Academic Grammar Rules (v4.4)
            (r'\bdoes\s+not\s+(?:works|shows|supports|uses|achieves|provides|demonstrates|indicates|requires|improves)\b', 'does not + base verb', 'Subject-verb agreement error: Auxiliary "does not" takes bare infinitive without "-s"', 'HIGH'),
            (r'\bdid\s+not\s+(?:found|showed|used|achieved|proposed|evaluated|tested|implemented|developed)\b', 'did not + base verb', 'Verb tense error: Auxiliary "did not" takes bare infinitive, not past tense', 'HIGH'),
            (r'\ban\s+(?:hypothesis|historical|heuristic|hierarchical)\b', 'a + /h/ noun/adj', 'Article grammar error: Use "a" before aspirated initial /h/', 'MEDIUM'),
            (r'\ba\s+(?:algorithm|approach|analysis|experiment|architecture|evaluation|implementation|optimal|accuracy)\b', 'an + vowel-initial word', 'Article grammar error: Use "an" before vowel sound', 'HIGH'),
            (r'\b(?:was|were|is|are)\s+(?:propose|implement|evaluate|develop|conduct|design|analyze|compare|validate)\b', 'be + past participle (-ed)', 'Passive voice morphology error: Missing past participle ending "-ed/-d"', 'HIGH'),
            (r'\bthe\s+(?:results|findings|experiments|authors|models)\s+(?:shows|demonstrates|indicates|suggests|proves|confirms)\b', 'plural subject + base verb', 'Subject-verb agreement error: Plural noun requires plural verb without "-s"', 'HIGH'),
            (r'\bthe\s+(?:result|study|paper|model|method|algorithm|experiment|system)\s+(?:show|demonstrate|indicate|suggest|prove|confirm)\b', 'singular subject + verb(-s)', 'Subject-verb agreement error: Third-person singular subject requires "-s"', 'HIGH'),
        ]

    def _init_phonotactic_patterns(self):
        """
        Khởi tạo bộ quy tắc kiểm tra hình thái âm tiết Tiếng Việt (Vietnamese Phonotactics),
        lỗi bộ gõ Telex/VNI, lỗi lặp từ liền kề và quy chuẩn dấu câu học thuật.
        """
        self.vi_accented_chars = set(
            "àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩị"
            "òóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ"
            "ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊ"
            "ÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴĐ"
        )
        # Các nguyên âm mang thanh Huyền, Hỏi, Ngã (không bao giờ đứng trước -c, -ch, -p, -t trong tiếng Việt)
        self.non_checked_tone_vowels = set(
            "àảãằẳẵầẩẫèẻẽềểễìỉĩòỏõồổỗờởỡùủũừửữỳỷỹ"
            "ÀẢÃẰẲẴẦẨẪÈẺẼỀỂỄÌỈĨÒỎÕỒỔỖỜỞỠÙỦŨỪỬỮỲỶỸ"
        )
        # Tập âm cuối hợp lệ trong tiếng Việt
        self.valid_vi_endings = (
            'a', 'à', 'á', 'ả', 'ã', 'ạ',
            'ă', 'ằ', 'ắ', 'ẳ', 'ẵ', 'ặ',
            'â', 'ầ', 'ấ', 'ẩ', 'ẫ', 'ậ',
            'e', 'è', 'é', 'ẻ', 'ẽ', 'ẹ',
            'ê', 'ề', 'ế', 'ể', 'ễ', 'ệ',
            'i', 'ì', 'í', 'ỉ', 'ĩ', 'ị',
            'o', 'ò', 'ó', 'ỏ', 'õ', 'ọ',
            'ô', 'ồ', 'ố', 'ổ', 'ỗ', 'ộ',
            'ơ', 'ờ', 'ớ', 'ở', 'ỡ', 'ợ',
            'u', 'ù', 'ú', 'ủ', 'ũ', 'ụ',
            'ư', 'ừ', 'ứ', 'ử', 'ữ', 'ự',
            'y', 'ỳ', 'ý', 'ỷ', 'ỹ', 'ỵ',
            'c', 'ch', 'm', 'n', 'ng', 'nh', 'p', 't'
        )
        # Các từ mượn học thuật & thuật ngữ chuyên ngành hợp lệ
        self.loanword_whitelist: Set[str] = {
            "internet", "logic", "kilo", "mét", "axit", "bazơ", "oxit", "protein", "vitamin",
            "enzyme", "radar", "laser", "pixel", "module", "vector", "tensor", "matrix",
            "algorithm", "dataset", "framework", "pipeline", "benchmark", "transformer",
            "binoculars", "perplexity", "burstiness", "minhash", "jaccard", "openalex",
            "crossref", "arxiv", "scopus", "ieee", "springer", "elsevier", "microbiome",
            "microservices", "blockchain", "cybersecurity", "phishing", "malware",
            "tokenization", "stylometry", "embedding", "embeddings", "unigram", "ngram",
            "corpus", "syntactic", "paraphrase", "paraphrasing", "quantized", "typst",
            "fastapi", "sqlite", "unicode", "latex", "markdown", "boolean", "euler",
            "hamilton", "dijkstra", "shannon", "turing", "newton", "gauss", "laplace",
        }

    def _check_vietnamese_syllable_validity(self, word: str) -> Tuple[bool, str, str]:
        """
        Kiểm tra 1 từ có chứa ký tự dấu tiếng Việt xem có vi phạm quy tắc âm tiết tiếng Việt hay không.
        Trả về: (is_error, suggestion, rule_explanation)
        """
        lower_w = word.lower()
        if lower_w in self.loanword_whitelist or len(lower_w) < 2 or len(lower_w) > 10:
            return False, "", ""

        # Kiểm tra tàn dư gõ Telex rõ ràng ngay cả khi từ chưa bỏ dấu hoặc sai thanh (vd: aw, ow, uw, dd đầu từ)
        if re.match(r'^dd[a-zà-ỹ]{1,7}$', lower_w):
            return True, ('Đ' if word[0].isupper() else 'đ') + word[2:], "Lỗi tàn dư bộ gõ Telex ('dd' đầu âm tiết thay vì 'đ')"
        if any(ch in self.vi_accented_chars for ch in word):
            if re.search(r'(?:aw|ow|uw|ee)(?=[a-zà-ỹ]*$)', lower_w) and lower_w not in ("xoong", "boong"):
                return True, word, "Lỗi tàn dư phím bộ gõ Telex ('aw/ow/uw/ee') trong âm tiết Tiếng Việt"

        # Chỉ kiểm tra sâu các từ thực sự có ký tự dấu Tiếng Việt
        if not any(ch in self.vi_accented_chars for ch in word):
            return False, "", ""

        # Nếu chứa chữ số bên trong từ có dấu tiếng Việt (lỗi gõ VNI/dính số)
        if any(ch.isdigit() for ch in word):
            cleaned = re.sub(r'\d+', '', word)
            return True, cleaned, "Lỗi gõ xen chữ số (VNI/Telex) vào giữa âm tiết Tiếng Việt"

        # Quy tắc dấu trên chữ q (chỉ đứng trước u, và không đặt dấu lên u thay vì nguyên âm chính nếu có 2 nguyên âm)
        if lower_w.startswith('q') and len(lower_w) >= 2 and lower_w[1] not in ('u', 'ù', 'ú', 'ủ', 'ũ', 'ụ'):
            return True, word, "Quy tắc chính tả Tiếng Việt: Phụ âm 'q' bắt buộc đi kèm 'u' (qu-)"
        if re.match(r'^q[ùúủũụ][aăâeêiyoôơ]', lower_w):
            return True, word, "Lỗi đặt sai vị trí dấu thanh trên cụm vần 'qu-' (phải đặt dấu vào nguyên âm chính sau u)"

        # Kiểm tra phụ âm lặp cuối từ do gõ đúp phím (ví dụ: họcj, nghiênn, trườngg, phápp)
        if len(lower_w) >= 3 and lower_w[-1] == lower_w[-2] and lower_w[-1] in "bcdfghjklmnpqrstvwxz":
            fixed = word[:-1]
            return True, fixed, f"Lỗi gõ đúp phụ âm cuối ('{word[-2:]}') trong âm tiết Tiếng Việt"

        # Kiểm tra âm cuối không tồn tại trong hệ thống âm vị Tiếng Việt
        if not lower_w.endswith(self.valid_vi_endings):
            if lower_w[-1] in ('f', 's', 'r', 'x', 'j', 'w') and len(word) >= 3:
                return True, word[:-1], f"Lỗi dư phím gõ dấu Telex ('{word[-1]}') ở cuối âm tiết Tiếng Việt"
            return True, word[:-1], f"Cấu trúc âm cuối không hợp lệ trong chuẩn chính tả Tiếng Việt ('{word}')"

        # Nguyên âm ngắn ă/â không bao giờ đứng cuối âm tiết mở (phải có âm cuối -c/-m/-n/-ng/-p/-t/-u/-i/-o/-y)
        if lower_w[-1] in "ăằắẳẵặâầấẩẫậ":
            return True, word, f"Nguyên âm ngắn '{lower_w[-1]}' không thể kết thúc âm tiết mở (thiếu âm cuối)"

        # Nguyên âm đôi iê/yê/uô/ươ không kết thúc âm tiết mở (phải có âm cuối theo sau)
        if re.search(r'(?:i[êềếểễệ]|y[êềếểễệ]|u[ôồốổỗộ]|ư[ơờớởỡợ])$', lower_w):
            return True, word, f"Nguyên âm đôi trong '{word}' không được đứng mở ở cuối âm tiết (thiếu phụ âm/bán âm cuối)"

        # Kiểm tra quy tắc C/K, G/GH, NG/NGH đầu âm tiết
        if re.match(r'^c[ieêìíỉĩịèéẻẽẹềếểễệ]', lower_w):
            fixed = ('K' if word[0].isupper() else 'k') + word[1:]
            return True, fixed, "Quy tắc chính tả Tiếng Việt: Trước nguyên âm i, e, ê phải viết bằng 'k' thay vì 'c'"
        if re.match(r'^k[aăâoôơuưàáảãạằắẳẵặầấẩẫậòóỏõọồốổỗộờớởỡợùúủũụừứửữự]', lower_w):
            fixed = ('C' if word[0].isupper() else 'c') + word[1:]
            return True, fixed, "Quy tắc chính tả Tiếng Việt: Trước nguyên âm a, ă, â, o, ô, ơ, u, ư phải viết bằng 'c' thay vì 'k'"
        if re.match(r'^ng[ieêìíỉĩịèéẻẽẹềếểễệ]', lower_w):
            fixed = word[:2] + 'h' + word[2:]
            return True, fixed, "Quy tắc chính tả Tiếng Việt: Trước nguyên âm i, e, ê phải viết là 'ngh' thay vì 'ng'"
        if re.match(r'^ngh[aăâoôơuưàáảãạằắẳẵặầấẩẫậòóỏõọồốổỗộờớởỡợùúủũụừứửữự]', lower_w):
            fixed = word[:2] + word[3:]
            return True, fixed, "Quy tắc chính tả Tiếng Việt: Trước nguyên âm a, o, ô, ơ, u, ư phải viết là 'ng' thay vì 'ngh'"
        if re.match(r'^gh[aăâoôơuưàáảãạằắẳẵặầấẩẫậòóỏõọồốổỗộờớởỡợùúủũụừứửữự]', lower_w):
            fixed = word[0] + word[2:]
            return True, fixed, "Quy tắc chính tả Tiếng Việt: Trước nguyên âm a, o, ô, ơ, u, ư phải viết là 'g' thay vì 'gh'"

        # Kiểm tra quy tắc thanh điệu trên âm tiết khép (-c, -ch, -p, -t chỉ đi với thanh Sắc hoặc Nặng)
        if lower_w.endswith(('c', 'ch', 'p', 't')):
            if any(ch in self.non_checked_tone_vowels for ch in lower_w):
                return True, word, "Lỗi thanh điệu âm tiết khép: Vần kết thúc bằng -c, -ch, -p, -t chỉ kết hợp với thanh Sắc hoặc Nặng"

        return False, "", ""

    def _strip_vi_diacritics(self, word: str) -> str:
        return "".join(
            c for c in unicodedata.normalize("NFD", word.replace("đ", "d").replace("Đ", "D"))
            if unicodedata.category(c) != "Mn"
        ).lower()

    def _ensure_corpus_vocab(self) -> None:
        if self._vocab_loaded:
            return
        with self._vocab_lock:
            if self._vocab_loaded:
                return
            if _HAS_WORDFREQ:
                try:
                    en_words = _wf_top_n_list("en", 80000)
                    vi_words = _wf_top_n_list("vi", 50000)
                    self._en_vocab = set(en_words) | self.loanword_whitelist
                    self._vi_vocab = set(vi_words)
                    ascii_set: Set[str] = set()
                    ascii_map: Dict[str, List[str]] = {}
                    vi_buckets: Dict[int, List[str]] = {}
                    for vw in vi_words:
                        vw_l = vw.lower()
                        if vw_l.isalpha():
                            vi_buckets.setdefault(len(vw_l), []).append(vw_l)
                        stripped = self._strip_vi_diacritics(vw_l)
                        if stripped.isalpha():
                            ascii_set.add(stripped)
                            bucket = ascii_map.setdefault(stripped, [])
                            if len(bucket) < 5:
                                bucket.append(vw_l)
                    self._vi_ascii_vocab = ascii_set
                    self._vi_ascii_to_words = ascii_map
                    self._vi_buckets = vi_buckets

                    buckets: Dict[int, List[str]] = {}
                    for ew in en_words[:45000]:
                        if ew.isascii() and ew.isalpha() and len(ew) >= 4:
                            buckets.setdefault(len(ew), []).append(ew)
                    self._en_buckets = buckets
                except Exception:
                    self._en_vocab = set(self.loanword_whitelist)
            self._vocab_loaded = True

    def _masked_non_prose_spans(self, text: str) -> List[Tuple[int, int]]:
        """Trả về danh sách vùng không chạy spellcheck từ điển (URL, DOI, email, LaTeX math)."""
        spans: List[Tuple[int, int]] = []
        for pat in (
            r'https?://\S+',
            r'\b10\.\d{4,9}/\S+',
            r'[\w.+-]+@[\w-]+\.[\w.-]+',
            r'\$\$[^\$]+?\$\$',
            r'\$[^\$\n]+?\$',
        ):
            for m in re.finditer(pat, text):
                spans.append((m.start(), m.end()))
        return spans

    def _audit_consistency(
        self,
        text: str,
        masked_spans: List[Tuple[int, int]],
        _add_error: Any,
    ) -> None:
        """
        TẦNG 7: KIỂM TRA NHẤT QUÁN TOÀN VĂN & VI LỖI CHẾ BẢN (v4.4).
        Kiểm tra tính thống nhất bỏ dấu (cũ/mới, i/y), Unicode tổ hợp/dựng sẵn,
        dấu thập phân, dấu ngoặc kép, cân bằng ngoặc đơn và quy chuẩn đơn vị/%/elip.
        """
        def _in_masked(s: int, e: int) -> bool:
            return any(a <= s < b or a < e <= b for a, b in masked_spans)

        # 7a. Nhất quán quy tắc bỏ dấu thanh (kiểu cũ oà/uỷ vs kiểu mới òa/ủy)
        old_tone_matches = [
            m for m in re.finditer(
                r'\b[a-zà-ỹ]{0,4}(?:oà|oá|oả|oã|oạ|oè|oé|oẻ|oẽ|oẹ|uỳ|uý|uỷ|uỹ|uỵ)\b',
                text,
                flags=re.IGNORECASE | re.UNICODE,
            )
            if not _in_masked(m.start(), m.end())
        ]
        new_tone_matches = [
            m for m in re.finditer(
                r'\b[a-zà-ỹ]{0,4}(?:òa|óa|ỏa|õa|ọa|òe|óe|ỏe|õe|ọe|ùy|úy|ủy|ũy|ụy)\b',
                text,
                flags=re.IGNORECASE | re.UNICODE,
            )
            if not _in_masked(m.start(), m.end())
        ]
        if old_tone_matches and new_tone_matches:
            minority = old_tone_matches if len(old_tone_matches) <= len(new_tone_matches) else new_tone_matches
            pref_desc = "kiểu mới (hòa, thủy, hóa)" if len(new_tone_matches) >= len(old_tone_matches) else "kiểu cũ (hoà, thuỷ, hoá)"
            for m in minority[:6]:
                _add_error(
                    lang="vi",
                    lang_label="Tiếng Việt",
                    err_type="Lỗi nhất quán chính tả",
                    error_text=m.group(0),
                    suggestion=f"Thống nhất {pref_desc}",
                    m_start=m.start(),
                    m_end=m.end(),
                    rule=f"Tài liệu đang trộn lẫn hai quy tắc đặt dấu thanh (kiểu cũ và kiểu mới); cần thống nhất dùng {pref_desc}.",
                    severity="MEDIUM",
                )

        # 7a-bis. Nhất quán cặp i/y cùng từ gốc (kĩ/kỹ, tỉ/tỷ, kì/kỳ, mĩ/mỹ)
        for i_pat, y_pat, i_lbl, y_lbl in (
            (r'\bk[ĩ]\b', r'\bk[ỹ]\b', 'kĩ', 'kỹ'),
            (r'\bt[ỉ]\b', r'\bt[ỷ]\b', 'tỉ', 'tỷ'),
            (r'\bk[ì]\b', r'\bk[ỳ]\b', 'kì', 'kỳ'),
            (r'\bm[ĩ]\b', r'\bm[ỹ]\b', 'mĩ', 'mỹ'),
        ):
            i_ms = [m for m in re.finditer(i_pat, text, flags=re.IGNORECASE | re.UNICODE) if not _in_masked(m.start(), m.end())]
            y_ms = [m for m in re.finditer(y_pat, text, flags=re.IGNORECASE | re.UNICODE) if not _in_masked(m.start(), m.end())]
            if i_ms and y_ms:
                minority = i_ms if len(i_ms) <= len(y_ms) else y_ms
                target_lbl = y_lbl if len(y_ms) >= len(i_ms) else i_lbl
                for m in minority[:4]:
                    _add_error(
                        lang="vi",
                        lang_label="Tiếng Việt",
                        err_type="Lỗi nhất quán chính tả",
                        error_text=m.group(0),
                        suggestion=target_lbl,
                        m_start=m.start(),
                        m_end=m.end(),
                        rule=f"Trộn lẫn biến thể i/y ('{i_lbl}' và '{y_lbl}') trong cùng văn bản; nên thống nhất '{target_lbl}'.",
                        severity="LOW",
                    )

        # 7b. Unicode NFD tổ hợp rời dấu (decomposed Unicode)
        nfd_hits = 0
        for m in re.finditer(r'[^\s.,;:!?()\[\]"{}]+', text):
            tok = m.group(0)
            if not any('\u0300' <= ch <= '\u036f' for ch in tok):
                continue
            nfc = unicodedata.normalize("NFC", tok)
            if nfc != tok and not _in_masked(m.start(), m.end()):
                _add_error(
                    lang="vi",
                    lang_label="Tiếng Việt",
                    err_type="Lỗi mã hóa Unicode",
                    error_text=tok,
                    suggestion=nfc,
                    m_start=m.start(),
                    m_end=m.end(),
                    rule="Phát hiện ký tự Unicode NFD tổ hợp rời dấu (dễ gây lỗi font/tìm kiếm); cần chuyển về chuẩn dựng sẵn NFC.",
                    severity="MEDIUM",
                )
                nfd_hits += 1
                if nfd_hits >= 8:
                    break

        # 7c. Trộn lẫn dấu thập phân (dấu phẩy ',' vs dấu chấm '.' trước đơn vị/% trong cùng tài liệu)
        comma_dec = [
            m for m in re.finditer(
                r'(?<![.\d])\d+,\d+(?=[ \t]*(?:%|kg|mg|km|cm|mm|ml|gb|mb|kb|giờ|năm|triệu|tỷ|người)\b|%)',
                text,
                flags=re.IGNORECASE,
            )
            if not _in_masked(m.start(), m.end())
        ]
        dot_dec = [
            m for m in re.finditer(
                r'(?<![.\d])\d+\.\d+(?=[ \t]*(?:%|kg|mg|km|cm|mm|ml|gb|mb|kb|giờ|năm|triệu|tỷ|người)\b|%)',
                text,
                flags=re.IGNORECASE,
            )
            if not _in_masked(m.start(), m.end())
        ]
        if comma_dec and dot_dec:
            minority = dot_dec if len(dot_dec) <= len(comma_dec) else comma_dec
            use_comma = len(comma_dec) >= len(dot_dec)
            for m in minority[:5]:
                raw = m.group(0)
                sugg = raw.replace(".", ",") if use_comma else raw.replace(",", ".")
                _add_error(
                    lang="vi" if use_comma else "en",
                    lang_label="Tiếng Việt" if use_comma else "Tiếng Anh",
                    err_type="Lỗi nhất quán số liệu",
                    error_text=raw,
                    suggestion=sugg,
                    m_start=m.start(),
                    m_end=m.end(),
                    rule="Tài liệu trộn lẫn dấu thập phân (',' và '.'); cần thống nhất một chuẩn số liệu duy nhất.",
                    severity="MEDIUM",
                )

        # 7d. Trộn lẫn dấu ngoặc kép thẳng ("...") và cong (“...”)
        straight_q = [m for m in re.finditer(r'"[^"\n]{2,80}"', text) if not _in_masked(m.start(), m.end())]
        curly_q = [m for m in re.finditer(r'“[^”\n]{2,80}”', text) if not _in_masked(m.start(), m.end())]
        if straight_q and curly_q:
            minority = straight_q if len(straight_q) <= len(curly_q) else curly_q
            pref_q = "ngoặc kép cong (“...”)" if len(curly_q) >= len(straight_q) else "ngoặc kép thẳng (\"...\")"
            for m in minority[:5]:
                raw = m.group(0)
                sugg = f"“{raw[1:-1]}”" if len(curly_q) >= len(straight_q) else f"\"{raw[1:-1]}\""
                _add_error(
                    lang="vi",
                    lang_label="Tiếng Việt",
                    err_type="Lỗi nhất quán dấu ngoặc",
                    error_text=raw[:40],
                    suggestion=sugg[:40],
                    m_start=m.start(),
                    m_end=m.end(),
                    rule=f"Tài liệu trộn lẫn dấu ngoặc kép thẳng và cong; nên thống nhất sử dụng {pref_q}.",
                    severity="LOW",
                )

        # 7e. Mất cân bằng đóng mở ngoặc đơn () hoặc ngoặc kép cong “” trong từng đoạn
        for pm in re.finditer(r'[^\n]+', text):
            p_txt = pm.group(0)
            p_start = pm.start()
            if len(p_txt.strip()) < 16 or _in_masked(p_start, pm.end()):
                continue
            # Quét cân bằng ngoặc đơn trái -> phải (bỏ qua đầu mục liệt kê '1)' hoặc 'a)' khi depth == 0)
            depth = 0
            last_open_idx = -1
            extra_close_idx = -1
            for ch_i, ch_c in enumerate(p_txt):
                if ch_c == "(":
                    depth += 1
                    last_open_idx = ch_i
                elif ch_c == ")":
                    if depth > 0:
                        depth -= 1
                    else:
                        prefix_slice = p_txt[:ch_i]
                        if not re.search(r'(?:^|\s)(?:\d{1,2}|[a-zA-Z])$', prefix_slice):
                            if extra_close_idx < 0:
                                extra_close_idx = ch_i
            if depth > 0 or extra_close_idx >= 0:
                idx = last_open_idx if depth > 0 else extra_close_idx
                if idx >= 0:
                    abs_s = p_start + idx
                    _add_error(
                        lang="vi",
                        lang_label="Tiếng Việt",
                        err_type="Lỗi đóng mở ngoặc",
                        error_text=p_txt[max(0, idx - 12):min(len(p_txt), idx + 20)].strip(),
                        suggestion="Bổ sung/đóng cặp ngoặc '()'",
                        m_start=abs_s,
                        m_end=min(len(text), abs_s + 1),
                        rule="Mất cân bằng cặp dấu ngoặc đơn '()' trong đoạn văn bản.",
                        severity="MEDIUM",
                    )
            open_cq = p_txt.count("“")
            close_cq = p_txt.count("”")
            if open_cq != close_cq:
                sym = "“" if open_cq > close_cq else "”"
                idx = p_txt.find(sym)
                if idx >= 0:
                    abs_s = p_start + idx
                    _add_error(
                        lang="vi",
                        lang_label="Tiếng Việt",
                        err_type="Lỗi đóng mở ngoặc",
                        error_text=p_txt[max(0, idx - 10):min(len(p_txt), idx + 24)].strip(),
                        suggestion="Đóng/mở đủ cặp “...”",
                        m_start=abs_s,
                        m_end=min(len(text), abs_s + 1),
                        rule="Dấu ngoặc kép cong (“...”) bị thiếu dấu mở hoặc dấu đóng tương ứng trong đoạn.",
                        severity="MEDIUM",
                    )

        # 7f. Dính đơn vị đo lường (vd: '10kg' -> '10 kg')
        for m in re.finditer(
            r'(?<![A-Za-zÀ-ỹ])\b(\d+(?:[.,]\d+)?)(kg|mg|km|cm|mm|ml|gb|mb|kb|tb|hz|khz|mhz|ghz|kwh|ms|ns)\b',
            text,
            flags=re.IGNORECASE,
        ):
            if _in_masked(m.start(), m.end()):
                continue
            num_part, unit_part = m.group(1), m.group(2)
            _add_error(
                lang="vi",
                lang_label="Tiếng Việt",
                err_type="Lỗi quy chuẩn đơn vị",
                error_text=m.group(0),
                suggestion=f"{num_part} {unit_part}",
                m_start=m.start(),
                m_end=m.end(),
                rule="Quy chuẩn chế bản SI/NĐ 30: Cần có 01 khoảng trắng giữa trị số và đơn vị đo lường.",
                severity="LOW",
            )

        # 7g. Khoảng trắng thừa trước ký hiệu '%' (vd: '50 %' -> '50%')
        for m in re.finditer(r'(\d)([ \t]+)(%)', text):
            if _in_masked(m.start(), m.end()):
                continue
            _add_error(
                lang="vi",
                lang_label="Tiếng Việt",
                err_type="Thể thức dấu câu",
                error_text=m.group(0),
                suggestion=f"{m.group(1)}%",
                m_start=m.start(),
                m_end=m.end(),
                rule="Quy chuẩn chế bản: Viết liền ký hiệu '%' ngay sau chữ số (vd: '50%').",
                severity="LOW",
            )

        # 7h. Dấu chấm lửng sai chuẩn ('..' hoặc '....', bỏ qua dòng dẫn mục lục .......)
        for m in re.finditer(r'(?<!\.)(?:\.{4,5}|\.\.)(?!\.)', text):
            if _in_masked(m.start(), m.end()):
                continue
            _add_error(
                lang="vi",
                lang_label="Tiếng Việt",
                err_type="Thể thức dấu câu",
                error_text=m.group(0),
                suggestion="...",
                m_start=m.start(),
                m_end=m.end(),
                rule="Dấu chấm lửng chuẩn học thuật chỉ gồm đúng 03 dấu chấm ('...').",
                severity="LOW",
            )

    def audit_document(self, text: str) -> Dict[str, Any]:
        """
        Rà soát toàn diện 100% văn bản đã tải lên.
        Chỉ kiểm định 2 ngôn ngữ: Tiếng Việt (VI) và Tiếng Anh (EN).
        Trả về thống kê chi tiết và danh mục lỗi phục vụ gạch chân trực tiếp + xuất báo cáo Pháp y PDF.
        """
        if not text or not text.strip():
            return {
                "total_errors": 0,
                "vi_errors_count": 0,
                "en_errors_count": 0,
                "details": [],
                "summary_label": "Chưa phát hiện lỗi chính tả hoặc ngữ pháp trong văn bản."
            }

        details: List[Dict[str, Any]] = []
        seen_spans: List[Tuple[int, int]] = []

        def _is_overlapping(s: int, e: int) -> bool:
            for a, b in seen_spans:
                if not (e <= a or s >= b):
                    return True
            return False

        def _add_error(
            lang: str,
            lang_label: str,
            err_type: str,
            error_text: str,
            suggestion: str,
            m_start: int,
            m_end: int,
            rule: str,
            severity: str = "HIGH"
        ):
            if _is_overlapping(m_start, m_end):
                return
            seen_spans.append((m_start, m_end))
            c_start = max(0, m_start - 38)
            c_end = min(len(text), m_end + 38)
            context = re.sub(r'\s+', ' ', text[c_start:c_end]).strip()
            details.append({
                "id": len(details) + 1,
                "lang": lang,
                "language": lang,
                "lang_label": lang_label,
                "type": err_type,
                "error_text": error_text,
                "suggestion": suggestion,
                "context": f"...{context}...",
                "rule": rule,
                "rule_description": rule,
                "severity": severity,
                "char_start": m_start,
                "char_end": m_end
            })

        # -----------------------------------------------------------------
        # TẦNG 1: RÀ SOÁT CẶP TỪ CHÍNH TẢ, HÁN-VIỆT & VĂN PHONG TIẾNG VIỆT
        # -----------------------------------------------------------------
        for pattern, replacement, explanation, severity in self.vi_spelling_pairs:
            for match in re.finditer(pattern, text, flags=re.IGNORECASE | re.UNICODE):
                _add_error(
                    lang="vi",
                    lang_label="Tiếng Việt",
                    err_type="Chính tả & Thuật ngữ",
                    error_text=match.group(0),
                    suggestion=replacement,
                    m_start=match.start(),
                    m_end=match.end(),
                    rule=explanation,
                    severity=severity
                )

        # -----------------------------------------------------------------
        # TẦNG 1B: QUY TẮC VIẾT HOA DANH TỪ RIÊNG & TỔ CHỨC (PHÂN BIỆT HOA/THƯỜNG)
        # -----------------------------------------------------------------
        for pattern, replacement, explanation, severity in self.vi_case_sensitive_rules:
            for match in re.finditer(pattern, text, flags=0):
                _add_error(
                    lang="vi",
                    lang_label="Tiếng Việt",
                    err_type="Viết hoa danh từ riêng",
                    error_text=match.group(0),
                    suggestion=replacement,
                    m_start=match.start(),
                    m_end=match.end(),
                    rule=explanation,
                    severity=severity
                )
        # -----------------------------------------------------------------
        for pattern, replacement, explanation, severity in self.en_spelling_pairs:
            for match in re.finditer(pattern, text, flags=re.IGNORECASE | re.UNICODE):
                _add_error(
                    lang="en",
                    lang_label="Tiếng Anh",
                    err_type="Spelling & Grammar",
                    error_text=match.group(0),
                    suggestion=replacement,
                    m_start=match.start(),
                    m_end=match.end(),
                    rule=explanation,
                    severity=severity
                )

        # -----------------------------------------------------------------
        # TẦNG 2B: RÀ SOÁT TỪ VỰNG TIẾNG ANH QUA NGỮ LIỆU WORDFREQ + RAPIDFUZZ
        # -----------------------------------------------------------------
        self._ensure_corpus_vocab()
        masked_spans = self._masked_non_prose_spans(text)
        if _HAS_WORDFREQ and _HAS_RAPIDFUZZ and self._en_buckets:
            for match in re.finditer(r'(?<![A-Za-zÀ-ỹ0-9_-])([A-Za-z]{4,22})(?![A-Za-zÀ-ỹ0-9_-])', text):
                orig_w = match.group(1)
                if orig_w.isupper():
                    continue
                # Bỏ qua danh từ riêng viết hoa giữa câu
                m_start, m_end = match.start(), match.end()
                before_nonspace = text[max(0, m_start - 3):m_start]
                if orig_w[0].isupper() and m_start > 0 and not re.search(r'[.!?]\s+$|\n\s*$', before_nonspace):
                    continue
                w = orig_w.lower()
                if _is_overlapping(m_start, m_end):
                    continue
                if any(a <= m_start < b or a < m_end <= b for a, b in masked_spans):
                    continue
                if w in self._en_vocab or w in self._vi_vocab or w in self._vi_ascii_vocab:
                    continue
                local_win = text[max(0, m_start - 120):min(len(text), m_end + 120)].lower()
                if not re.search(r'\b(the|and|of|in|to|for|with|is|are|was|were|that|this|these|those|from|by|on|as|can|could|may|should|data|model|system|study|method|results|analysis|paper|research|table|figure|using|based|approach)\b', local_win):
                    continue
                candidates: List[str] = []
                for ln in (len(w) - 1, len(w), len(w) + 1):
                    candidates.extend(self._en_buckets.get(ln, []))
                if not candidates:
                    continue
                best = _rf_process.extractOne(w, candidates, scorer=_rf_fuzz.ratio, score_cutoff=84)
                if best and best[0] != w:
                    _add_error(
                        lang="en",
                        lang_label="Tiếng Anh",
                        err_type="Corpus Spelling",
                        error_text=orig_w,
                        suggestion=best[0],
                        m_start=m_start,
                        m_end=m_end,
                        rule=f"Possible English misspelling detected via corpus dictionary (closest academic term: '{best[0]}')",
                        severity="MEDIUM"
                    )

        # -----------------------------------------------------------------
        # TẦNG 3: PHÂN TÍCH HÌNH THÁI ÂM TIẾT & TỪ ĐIỂN NGỮ LIỆU TIẾNG VIỆT (100% TEXT)
        # -----------------------------------------------------------------
        for match in re.finditer(r'\b[^\W_]+\b', text, flags=re.UNICODE):
            word = match.group(0)
            m_start, m_end = match.start(), match.end()
            if _is_overlapping(m_start, m_end):
                continue
            if any(a <= m_start < b or a < m_end <= b for a, b in masked_spans):
                continue

            is_err, sugg, rule_desc = self._check_vietnamese_syllable_validity(word)
            if is_err:
                _add_error(
                    lang="vi",
                    lang_label="Tiếng Việt",
                    err_type="Cấu trúc âm tiết",
                    error_text=word,
                    suggestion=sugg,
                    m_start=m_start,
                    m_end=m_end,
                    rule=rule_desc,
                    severity="HIGH"
                )
                continue

            # TẦNG 3B: Đối chiếu từ có dấu Tiếng Việt viết thường với từ điển 50k từ Tiếng Việt
            if (
                word.islower()
                and word.isalpha()
                and 2 <= len(word) <= 8
                and any(ch in self.vi_accented_chars for ch in word)
                and word not in self.loanword_whitelist
                and self._vi_vocab
                and word not in self._vi_vocab
            ):
                skel = self._strip_vi_diacritics(word)
                same_skel = [cand for cand in self._vi_ascii_to_words.get(skel, []) if cand != word]
                if same_skel:
                    sugg_vi = " / ".join(same_skel[:2])
                    _add_error(
                        lang="vi",
                        lang_label="Tiếng Việt",
                        err_type="Chính tả Tiếng Việt",
                        error_text=word,
                        suggestion=sugg_vi,
                        m_start=m_start,
                        m_end=m_end,
                        rule=f"Từ '{word}' không xuất hiện trong ngữ liệu Tiếng Việt chuẩn (khả năng sai dấu thanh/mũ, gợi ý: '{sugg_vi}')",
                        severity="HIGH"
                    )
                elif _HAS_RAPIDFUZZ and self._vi_buckets:
                    vi_cands: List[str] = []
                    for ln in (len(word) - 1, len(word), len(word) + 1):
                        vi_cands.extend(self._vi_buckets.get(ln, []))
                    if vi_cands:
                        best_vi = _rf_process.extractOne(word, vi_cands, scorer=_rf_fuzz.ratio, score_cutoff=84)
                        if best_vi and best_vi[0] != word:
                            _add_error(
                                lang="vi",
                                lang_label="Tiếng Việt",
                                err_type="Chính tả Tiếng Việt",
                                error_text=word,
                                suggestion=best_vi[0],
                                m_start=m_start,
                                m_end=m_end,
                                rule=f"Từ Tiếng Việt hiếm/lệch chính tả theo ngữ liệu (từ gần nhất: '{best_vi[0]}')",
                                severity="MEDIUM"
                            )

        # -----------------------------------------------------------------
        # TẦNG 4: PHÁT HIỆN LỖI LẶP TỪ LIỀN KỀ (TIẾNG VIỆT & TIẾNG ANH)
        # -----------------------------------------------------------------
        vi_redup_whitelist = {
            "xa", "dần", "từ", "ngay", "nhỏ", "nhẹ", "đều", "luôn", "lần",
            "ngày", "từng", "nhanh", "chậm", "cao", "thấp", "lớn", "lâu", "gần",
        }
        for match in re.finditer(r'\b([A-Za-zÀ-ỹ]{2,14})\s+\1\b', text, flags=re.IGNORECASE | re.UNICODE):
            w = match.group(1)
            w_low = w.lower()
            if w_low in vi_redup_whitelist:
                continue
            m_start, m_end = match.start(), match.end()
            if any(a <= m_start < b or a < m_end <= b for a, b in masked_spans):
                continue
            is_vi_tok = any(ch in self.vi_accented_chars for ch in w_low) or w_low in self._vi_vocab
            _add_error(
                lang="vi" if is_vi_tok else "en",
                lang_label="Tiếng Việt" if is_vi_tok else "Tiếng Anh",
                err_type="Lỗi lặp từ" if is_vi_tok else "Word Repetition",
                error_text=match.group(0),
                suggestion=w,
                m_start=m_start,
                m_end=m_end,
                rule=f"Lỗi lặp 2 từ giống hệt nhau liên tiếp ('{match.group(0)}')",
                severity="MEDIUM"
            )

        # -----------------------------------------------------------------
        # TẦNG 5: DẠNG VIẾT TẮT KHẨU NGỮ TIẾNG ANH TRONG VĂN BẢN HỌC THUẬT
        # -----------------------------------------------------------------
        contraction_map = {
            "don't": "do not",
            "doesn't": "does not",
            "didn't": "did not",
            "can't": "cannot",
            "won't": "will not",
            "wouldn't": "would not",
            "shouldn't": "should not",
            "couldn't": "could not",
            "isn't": "is not",
            "aren't": "are not",
            "wasn't": "was not",
            "weren't": "were not",
            "hasn't": "has not",
            "haven't": "have not",
        }
        for c_word, full_form in contraction_map.items():
            for match in re.finditer(r'\b' + re.escape(c_word) + r'\b', text, flags=re.IGNORECASE):
                _add_error(
                    lang="en",
                    lang_label="Tiếng Anh",
                    err_type="Academic Style",
                    error_text=match.group(0),
                    suggestion=full_form,
                    m_start=match.start(),
                    m_end=match.end(),
                    rule=f"IEEE/APA Academic Style: Avoid informal contraction '{match.group(0)}'; use full form '{full_form}'",
                    severity="LOW"
                )

        # -----------------------------------------------------------------
        # TẦNG 6: QUY CHUẨN THỂ THỨC DẤU CÂU & CHẾ BẢN (NĐ 30/2020/NĐ-CP)
        # -----------------------------------------------------------------
        # 6a. Khoảng trắng thừa trước dấu phẩy / chấm / chấm phẩy / hai chấm / chấm hỏi / chấm than
        for match in re.finditer(r'([A-Za-zÀ-ỹ0-9\)\]”"])(\s+)([,.;:?!])(?!\.\.)', text):
            sp_start = match.start(2)
            sp_end = match.end(3)
            if any(a <= sp_start < b or a < sp_end <= b for a, b in masked_spans):
                continue
            punct_part = match.group(3)
            _add_error(
                lang="vi",
                lang_label="Tiếng Việt",
                err_type="Thể thức dấu câu",
                error_text=match.group(2) + punct_part,
                suggestion=punct_part,
                m_start=sp_start,
                m_end=sp_end,
                rule="Lỗi thể thức văn bản (NĐ 30/2020/NĐ-CP): Không để khoảng trắng thừa phía trước dấu câu",
                severity="LOW"
            )

        # 6b. Thiếu khoảng trắng sau dấu phẩy / chấm phẩy / hai chấm giữa hai từ chữ cái
        for match in re.finditer(r'([A-Za-zÀ-ỹ]{2,})([,;:])([A-Za-zÀ-ỹ]{1,})', text):
            if any(a <= match.start() < b or a < match.end() <= b for a, b in masked_spans):
                continue
            w1, punc, w2 = match.group(1), match.group(2), match.group(3)
            _add_error(
                lang="vi" if any(c in self.vi_accented_chars for c in match.group(0)) else "en",
                lang_label="Tiếng Việt" if any(c in self.vi_accented_chars for c in match.group(0)) else "Tiếng Anh",
                err_type="Thể thức dấu câu",
                error_text=match.group(0),
                suggestion=f"{w1}{punc} {w2}",
                m_start=match.start(),
                m_end=match.end(),
                rule=f"Lỗi quy chuẩn chế bản: Cần có 01 khoảng trắng sau dấu '{punc}'",
                severity="LOW"
            )

        # 6c. Dính chữ qua dấu chấm kết câu (vd: 'câu.Hệ thống') trừ URL/DOI/viết tắt
        for match in re.finditer(r'([A-Za-zÀ-ỹ]{2,})\.([A-ZÀ-Ỹ][a-zà-ỹ]{1,})', text):
            if any(a <= match.start() < b or a < match.end() <= b for a, b in masked_spans):
                continue
            w1, w2 = match.group(1), match.group(2)
            _add_error(
                lang="vi" if any(c in self.vi_accented_chars for c in match.group(0)) else "en",
                lang_label="Tiếng Việt" if any(c in self.vi_accented_chars for c in match.group(0)) else "Tiếng Anh",
                err_type="Thể thức dấu câu",
                error_text=match.group(0),
                suggestion=f"{w1}. {w2}",
                m_start=match.start(),
                m_end=match.end(),
                rule="Lỗi dính câu qua dấu chấm: Thiếu 01 khoảng trắng sau dấu chấm kết câu",
                severity="MEDIUM"
            )

        # 6d. Khoảng trắng kép trở lên nằm giữa các từ trên cùng một dòng văn bản
        for match in re.finditer(r'([A-Za-zÀ-ỹ0-9,;:])([ \t]{2,})([A-Za-zÀ-ỹ0-9])', text):
            if any(a <= match.start() < b or a < match.end() <= b for a, b in masked_spans):
                continue
            _add_error(
                lang="vi",
                lang_label="Tiếng Việt",
                err_type="Thể thức văn bản",
                error_text=match.group(0),
                suggestion=f"{match.group(1)} {match.group(3)}",
                m_start=match.start(),
                m_end=match.end(),
                rule="Lỗi khoảng trắng kép liên tiếp giữa các từ trong văn bản",
                severity="LOW"
            )

        # 6e. Thiếu viết hoa chữ cái đầu câu ngay sau dấu kết câu (. ? !)
        for match in re.finditer(r'(?<!\b[A-Za-z])([a-zà-ỹ]{2,}[.!?])\s+([a-zà-ỹ]{2,})', text):
            if any(a <= match.start() < b or a < match.end() <= b for a, b in masked_spans):
                continue
            prev_tok = match.group(1).lower()
            if prev_tok in ("e.g.", "i.e.", "al.", "vs.", "fig.", "no.", "vol.", "pp.", "tr.", "ts.", "ths.", "p."):
                continue
            nxt = match.group(2)
            _add_error(
                lang="vi" if any(c in self.vi_accented_chars for c in nxt) else "en",
                lang_label="Tiếng Việt" if any(c in self.vi_accented_chars for c in nxt) else "Tiếng Anh",
                err_type="Quy tắc viết hoa",
                error_text=match.group(0),
                suggestion=f"{match.group(1)} {nxt[0].upper() + nxt[1:]}",
                m_start=match.start(),
                m_end=match.end(),
                rule="Lỗi thể thức: Chữ cái đầu câu ngay sau dấu kết câu phải được viết hoa",
                severity="LOW"
            )

        # -----------------------------------------------------------------
        # TẦNG 7: KIỂM TRA NHẤT QUÁN TOÀN VĂN & VI LỖI CHẾ BẢN (v4.4)
        # -----------------------------------------------------------------
        self._audit_consistency(text, masked_spans, _add_error)

        # Sắp xếp toàn bộ lỗi theo đúng thứ tự xuất hiện từ đầu đến cuối tài liệu
        details.sort(key=lambda d: d.get("char_start", 0))
        for idx, d in enumerate(details):
            d["id"] = idx + 1

        vi_count = sum(1 for d in details if d["lang"] == "vi")
        en_count = sum(1 for d in details if d["lang"] == "en")
        spelling_count = sum(
            1 for d in details
            if d["type"] in ("Chính tả & Thuật ngữ", "Chính tả Tiếng Việt", "Cấu trúc âm tiết", "Spelling & Grammar", "Corpus Spelling")
        )
        typography_count = sum(
            1 for d in details
            if d["type"] in ("Thể thức dấu câu", "Thể thức văn bản", "Quy tắc viết hoa", "Viết hoa danh từ riêng", "Lỗi quy chuẩn đơn vị")
        )
        consistency_count = sum(
            1 for d in details
            if d["type"] in ("Lỗi nhất quán chính tả", "Lỗi mã hóa Unicode", "Lỗi nhất quán số liệu", "Lỗi nhất quán dấu ngoặc", "Lỗi đóng mở ngoặc")
        )
        grammar_style_count = max(0, len(details) - spelling_count - typography_count - consistency_count)
        total_errors = len(details)

        summary_label = (
            f"Phát hiện {total_errors} điểm nghi vấn (Chính tả: {spelling_count}, Thể thức: {typography_count}, Nhất quán: {consistency_count}, Văn phong: {grammar_style_count})"
            if total_errors > 0
            else "Chưa phát hiện lỗi chính tả hoặc sai lệch ngữ pháp trong văn bản (100% Đạt chuẩn)."
        )

        return {
            "total_errors": total_errors,
            "vi_errors_count": vi_count,
            "en_errors_count": en_count,
            "spelling_count": spelling_count,
            "typography_count": typography_count,
            "consistency_count": consistency_count,
            "grammar_style_count": grammar_style_count,
            "details": details[:250],
            "summary_label": summary_label
        }


spell_grammar_engine = SpellGrammarEngine()
