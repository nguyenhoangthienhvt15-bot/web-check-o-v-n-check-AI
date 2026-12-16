"""
AUTOMATED REGRESSION TEST HARNESS & SELF-HEALING ENGINE (SYNAPES AUDIT v4.0)
Chịu trách nhiệm tự động kiểm thử toàn diện hệ thống phân tích học thuật.
"""

import sys
import xml.etree.ElementTree as ET
from typing import Any, Dict


class ForensicRegressionHarness:
    """Harness tự động chạy bộ chuẩn đối sánh (Golden Benchmark Test Suite v4.0)."""

    def __init__(self):
        from app.engines.ai_detector import DeepForensicAcademicAIDetector
        self.detector = DeepForensicAcademicAIDetector()

    def run_all_benchmarks(self) -> Dict[str, Any]:
        tests = [
            ("Test 1: Hybrid Cybersecurity Document (Phát hiện AI nửa sau)", self._test_hybrid_cybersecurity),
            ("Test 2: Algorithm Report with AI content (Báo cáo giải thuật có AI)", self._test_algorithm_report_with_ai),
            ("Test 3: Formal Math Loop Invariants (Bất biến Toán không bị phạt nhầm)", self._test_formal_math_invariants),
            ("Test 4: Pure Human with Telex Typos (Con người tự viết có lỗi phím)", self._test_pure_human_typos),
            ("Test 5: Dynamic Burstiness & Perplexity (B & PPL tính động, độc lập ai_ratio)", self._test_dynamic_stylometrics),
            ("Test 6: Regex Compilation & Python 3.11+ Safety (Không có inline flag)", self._test_regex_compilation),
            ("Test 7: Bilingual Biomedical Proposal (Đề cương Y sinh song ngữ có AI)", self._test_biomedical_hybrid_proposal),
            ("Test 8: Paragraph Break Preservation (Bảo toàn xuống dòng khi xử lý Toán)", self._test_paragraph_preservation),
            ("Test 9: Semantic AI Paraphrase & SQLite Verification Integrity", self._test_semantic_paraphrase_and_verification),
            ("Test 10: OMML Sum & Product Conversion (Không biến thành tích phân)", self._test_omml_sum_prod_accuracy),
            ("Test 11: Real Net Similarity Exclusion (Loại trừ thực trích dẫn ngoặc kép)", self._test_real_net_similarity_quotes),
            ("Test 12: Honest Source Verifier & Citation Range [1-4]", self._test_honest_source_and_range_expansion),
            ("Test 13: Zero Examiner Titles & Valid Typst Vector PDF", self._test_zero_examiner_titles_and_pdf),
            ("Test 14: Deep VI-EN Spelling & Typography Punctuation Detection", self._test_deep_vi_en_spelling_typography),
            ("Test 15: Binary DOCX & Structural Presentation Formatting Auditor", self._test_formatting_presentation_auditor),
            ("Test 16: 5-Dimension Academic Evaluation Rubric Engine (0-100)", self._test_five_axis_academic_evaluator),
            ("Test 17: Vietnamese Consistency & Proper Noun Rules (v4.4)", self._test_vietnamese_consistency_and_proper_noun_rules),
            ("Test 18: Binary DOCX Deep Presentation Checks (v4.4)", self._test_docx_binary_deep_presentation_checks),
            ("Test 19: AI Discourse Analyzer 6-Axis Gate (v4.4)", self._test_ai_discourse_analyzer_multiaxes),
        ]

        results = {
            "all_passed": True,
            "total_tests": len(tests),
            "passed_tests": 0,
            "failed_tests": 0,
            "details": [],
        }

        for name, test_fn in tests:
            try:
                test_fn()
                results["passed_tests"] += 1
                results["details"].append({"name": name, "status": "PASSED", "error": None})
            except Exception as e:
                results["all_passed"] = False
                results["failed_tests"] += 1
                results["details"].append({"name": name, "status": "FAILED", "error": str(e)})

        return results

    def _test_hybrid_cybersecurity(self):
        text = """
HỌC VIỆN CÔNG NGHỆ BƯU CHÍNH VIỄN THÔNG
CÁC KỸ THUẬT TẤN CÔNG MẠNG PHỔ BIẾN

Một ngày đẹp trời khi bạn kết nối wifi công cộng ở quán cafe, dữ liệu cá nhân có nguy cơ bị lộ.
Tôi tự làm bài khảo sát này dựa trên kinh nghiệm cấu hình sever và chi sẻ với các bạn trong lab.
Kẻ tấn công có thể sử dụng kỹ thuật đầu dọc bảng định tuyến arp để chiếm phiên đăng nhập ?

CÁC KỸ THUẬT NÂNG CAO

Stateless SYN Scanning: Kỹ thuật quét cổng gửi gói tin SYN mà không hoàn tất bắt tay ba bước nhằm phát hiện các dịch vụ đang mở một cách nhanh chóng.
Banner Grabbing: Phương pháp kết nối tới cổng dịch vụ để thu thập thông tin phiên bản phần mềm máy chủ mục tiêu.
Shadow IT: Việc các bộ phận tự ý triển khai phần mềm không qua kiểm duyệt đóng vai trò vô cùng quan trọng trong việc gia tăng bề mặt tấn công.
Không chỉ dừng lại ở đó, kỹ thuật này còn mở ra những chân trời mới cho việc khai thác lỗ hổng bảo mật.
        """.strip()

        res = self.detector.analyze_full_document(text)
        assert res["ai_percentage"] >= 20.0, f"Expected AI >= 20%, got {res['ai_percentage']}%"
        assert res["ai_sentence_count"] >= 2, f"Expected >= 2 AI sentences, got {res['ai_sentence_count']}"

    def _test_algorithm_report_with_ai(self):
        text = """
BÁO CÁO BÀI TẬP LỚN MÔN PHÂN TÍCH VÀ THIẾT KẾ THUẬT TOÁN
PHẦN 1: MÔ TẢ BÀI TOÁN

Bài toán yêu cầu giải quyết hệ thức truy hồi tuyến tính bậc hai với các điều kiện sau:
a_n = 1 nếu n = 0
a_n = 6 nếu n = 1
a_n = 6a_{n-1} - 9a_{n-2} nếu n > 1

Thuật toán này không chỉ đóng một vai trò vô cùng quan trọng mà còn mở ra những tiềm năng mới trong việc xử lý dữ liệu lớn.
Có thể thấy rằng dưới sự phát triển mạnh mẽ của khoa học máy tính, việc tối ưu hóa giải thuật mang lại nhiều lợi ích thiết thực.
        """.strip()

        res = self.detector.analyze_full_document(text)
        assert res["ai_percentage"] >= 15.0, f"Expected AI >= 15%, got {res['ai_percentage']}%"
        eq_sent = next((s for s in res["sentences"] if "a_n = 1" in s["text"]), None)
        if eq_sent:
            assert eq_sent["risk_level"] == "human", f"Equation must be human, got {eq_sent['risk_level']}"

    def _test_formal_math_invariants(self):
        text = """
Phát biểu Bất biến vòng lặp trong Pin(j): Mảng con A[1..j-1] luôn luôn được sắp xếp theo thứ tự tăng dần.
Khởi tạo: Trước khi vòng lặp bắt đầu với j = 2, mảng con chỉ gồm 1 phần tử nên hiển nhiên đã sắp xếp.
Duy trì: Giả sử bất biến đúng trước bước j, ta chèn phần tử key vào đúng vị trí để mảng A[1..j] có thứ tự tăng dần.
Kết thúc: Khi j > n, vòng lặp dừng lại và mảng A[1..n] gồm toàn bộ các phần tử ban đầu đã được sắp xếp hoàn chỉnh.
        """.strip()

        res = self.detector.analyze_full_document(text)
        for s in res["sentences"]:
            if not s["is_header"]:
                assert s["risk_level"] == "human", f"Proof step '{s['text'][:30]}' must be human, got {s['risk_level']}"
                diags = s["diagnostics"]
                assert len(diags) == len(set(diags)), f"Duplicate diagnostics in: {diags}"

    def _test_pure_human_typos(self):
        text = """
Hôm nay tôi tự viết bài báo cáo thí nghiệm mạng này sau khi ngồi ở quán cafe cả buổi sáng.
Trong quá trình cấu hình sever thử nghiệm, tôi đã phát hiện lỗi gõ phím trướcc khi nộp bài và chi sẻ cho cả nhóm cùng xem .
        """.strip()

        res = self.detector.analyze_full_document(text)
        assert res["ai_percentage"] <= 15.0, f"Expected human text AI <= 15%, got {res['ai_percentage']}%"

    def _test_dynamic_stylometrics(self):
        text1 = "Câu này rất ngắn. Tiếp tục ngắn. Lại ngắn nữa. Rất nhanh. Xong một câu."
        text2 = "Trong khuôn khổ khảo sát thực nghiệm chuyên sâu về an toàn không gian mạng và phân tích các giao thức truyền tải, nhóm tác giả đã tiến hành đối chiếu toàn diện các tham số đo đạc trên môi trường giả lập nhằm lượng hóa nguy cơ tiềm ẩn với độ tin cậy thống kê cao."

        res1 = self.detector.analyze_full_document(text1)
        res2 = self.detector.analyze_full_document(text2)
        assert res1["burstiness"] != 0.65 or res2["burstiness"] != 0.65, "Burstiness must not be hardcoded!"
        assert res1["perplexity"] > 0 and res2["perplexity"] > 0, "PPL must be computed"
        assert res1["p_value"] is None, "Misleading H0=0.5 p_value must be removed (None)"

    def _test_regex_compilation(self):
        import re
        from app.engines.rules.forensic_knowledge_base import (
            HUMAN_TYPO_PATTERNS, FORMAL_PROOF_HEADER_REGEX, PURE_EQUATION_PATTERNS,
            TECHNICAL_ACRONYMS, GENUINE_LLM_SYNTACTIC_PATTERNS
        )

        assert "(?i)" not in FORMAL_PROOF_HEADER_REGEX
        re.compile(FORMAL_PROOF_HEADER_REGEX, re.IGNORECASE)
        for pat, _ in HUMAN_TYPO_PATTERNS:
            assert "(?i)" not in pat
            re.compile(pat, re.IGNORECASE)
        for eq in PURE_EQUATION_PATTERNS:
            assert "(?i)" not in eq
            re.compile(eq, re.IGNORECASE)
        for tech in TECHNICAL_ACRONYMS:
            assert "(?i)" not in tech
            re.compile(tech)
        for pat, _, _ in GENUINE_LLM_SYNTACTIC_PATTERNS:
            assert "(?i)" not in pat
            re.compile(pat, re.IGNORECASE)

    def _test_biomedical_hybrid_proposal(self):
        text = """
LỜI MỞ ĐẦU
Dưới sự phát triển không ngừng cùng sự tiến bộ của khoa học kĩ thuật hiện hành ở trên thế giới nói chung và nước ta nói riêng - rất nhiều các nghiên cứu mang tính hỗ trợ cộng đồng đã ra đời.
Chu kỳ kinh nguyệt được coi là “dấu hiệu sinh tồn thứ 5” của cơ thể nữ giới, không chỉ phản ánh khả năng sinh sản mà còn là “tấm gương” phản chiếu rõ nhất về sức khỏe nội tiết.
The ability to tailor lifestyle practices to the tracked cycle via the biomedical system not only maintains stable circadian and biological rhythms, but also fosters beneficial changes in endocrine and mental health.
Mô hình ngôn ngữ nhỏ chạy cục bộ (On-device TinyLM 1B–2B) hoàn toàn có khả năng giải quyết bài toán trích xuất thực thể y sinh với điều kiện phải áp dụng kỹ thuật tinh chỉnh tập trung (Task-specific Fine-tuning) kết hợp cùng cơ chế kiểm soát cấu trúc đầu ra (Constrained/Grammar-based Decoding).
        """.strip()

        res = self.detector.analyze_full_document(text)
        assert res["ai_percentage"] >= 35.0, f"Expected Biomedical Proposal AI >= 35%, got {res['ai_percentage']}%"
        assert res["ai_sentence_count"] >= 3, f"Expected >= 3 AI sentences, got {res['ai_sentence_count']}"

    def _test_paragraph_preservation(self):
        from app.utils.omml_latex import enhance_plain_text_math
        sample = "PHẦN 1: MỞ ĐẦU\n\nCâu văn thứ nhất của đoạn một.\n\nPHẦN 2: NỘI DUNG\n\nCâu văn thứ hai với x = 5."
        processed = enhance_plain_text_math(sample)
        assert "\n" in processed
        lines = [l.strip() for l in processed.split("\n") if l.strip()]
        assert len(lines) == 4, f"Expected 4 preserved lines, got {len(lines)}"

    def _test_semantic_paraphrase_and_verification(self):
        from app.engines.semantic_paraphrase_engine import SemanticParaphraseEngine
        from app.services.verification_service import verification_service

        engine = SemanticParaphraseEngine()
        s1 = "Trí tuệ nhân tạo và học máy đang làm thay đổi căn bản các phương pháp nghiên cứu khoa học."
        s2 = "Mô hình học máy và AI đang biến đổi sâu sắc các phương pháp thực nghiệm khoa học."
        eval_res = engine.evaluate_sentence_pair(s1, s2)
        assert eval_res["is_match"], "Phải phát hiện được đạo văn ngữ nghĩa"
        assert eval_res["match_type"] == "semantic_paraphrase"

        cert = verification_service.register_certificate(
            cert_id="TEST-CERT-01",
            filename="Test_Doc.docx",
            text="Nội dung kiểm thử chứng thư pháp lý",
            ai_percentage=0.0,
            plag_percentage=0.0,
            orig_percentage=100.0,
            ppl=95.0,
            burstiness=0.65,
            report_date_vn="ngày 16 tháng 12 năm 2026",
            report_datetime="20:00:00 16/12/2026",
        )
        assert cert["status"] == "VALID_AUTHENTIC"
        assert "examiner_1" not in cert and "examiner_2" not in cert
        retrieved = verification_service.get_certificate(cert_id="TEST-CERT-01")
        assert retrieved is not None and retrieved["cert_id"] == "TEST-CERT-01"

    def _test_omml_sum_prod_accuracy(self):
        from app.utils.omml_latex import omml_to_latex
        sum_xml = (
            '<m:oMath xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">'
            '<m:nary><m:naryPr><m:chr m:val="∑"/></m:naryPr>'
            '<m:sub><m:r><m:t>i=1</m:t></m:r></m:sub>'
            '<m:sup><m:r><m:t>n</m:t></m:r></m:sup>'
            '<m:e><m:r><m:t>x_i</m:t></m:r></m:e>'
            '</m:nary></m:oMath>'
        )
        prod_xml = sum_xml.replace("∑", "∏")
        sum_latex = omml_to_latex(ET.fromstring(sum_xml))
        prod_latex = omml_to_latex(ET.fromstring(prod_xml))
        assert r"\sum" in sum_latex and r"\int" not in sum_latex, f"Got {sum_latex}"
        assert r"\prod" in prod_latex and r"\int" not in prod_latex, f"Got {prod_latex}"

    def _test_real_net_similarity_quotes(self):
        from app.engines.plagiarism import PlagiarismEngine
        eng = PlagiarismEngine()
        # Trích dẫn nguyên văn Seed trong ngoặc kép + 2 câu hoàn toàn mới ở ngoài
        doc = (
            '"Trí tuệ nhân tạo và học máy đang làm thay đổi căn bản các phương pháp nghiên cứu khoa học." '
            "Nhóm phát triển thiết kế bộ kiểm thử độc lập hoàn toàn cho ứng dụng thực tế tại phòng máy.\n"
            "Các số liệu đo lường độ trễ phản hồi cho thấy hệ thống ổn định ở mức dưới hai trăm mili giây."
        )
        res = eng.analyze_multi_tier_plagiarism(doc, enable_live_search=False)
        assert res["raw_similarity_percentage"] > 0.0, f"Quoted sentence should appear in Raw Similarity, got {res}"
        assert res["net_similarity_percentage"] == 0.0, f"Quoted sentence must be excluded from Net Similarity, got {res['net_similarity_percentage']}"

    def _test_honest_source_and_range_expansion(self):
        from app.engines.source_verifier import AcademicSourceVerificationEngine
        sv = AcademicSourceVerificationEngine()
        text = (
            "Thử nghiệm hệ thống cho thấy kết quả tốt đối với xử lý dữ liệu học thuật [1-3].\n\n"
            "TÀI LIỆU THAM KHẢO\n"
            "[1] Author A, Paper One, 2022.\n"
            "[2] Author B, Paper Two, 2023.\n"
            "[3] Author C, Paper Three, 2024.\n"
        )
        cit = sv.audit_citation_integrity(text)
        assert cit["total_in_text_citations"] == 3, f"Expected [1-3] expanded to 3 citations, got {cit['total_in_text_citations']}"
        assert cit["citation_matching_ratio"] == 100.0
        src = sv.verify_sources(text, [{"id": 1, "text": text.splitlines()[0], "is_header": False, "is_ai": False, "ai_confidence": 5}])
        assert len(src["type1_unverified"]) == 0, "Must NOT fabricate unverified social media sources when none exist in text!"

    def _test_zero_examiner_titles_and_pdf(self):
        from app.services.pdf_report_service import compile_vector_pdf
        from app.services.verification_service import verification_service

        cert = verification_service.register_certificate(
            cert_id="SYN-TEST-PDF",
            filename="Kiem_thu_bao_cao.docx",
            text="Nội dung văn bản kiểm thử xuất báo cáo PDF $x_1 + y_2$.",
            ai_percentage=12.5,
            plag_percentage=0.0,
            orig_percentage=87.5,
            ppl=92.4,
            burstiness=0.61,
            report_date_vn="ngày 16 tháng 12 năm 2026",
            report_datetime="20:30:00 16/12/2026",
        )
        for forbidden in ("Giám định viên", "Lê Quang Dũng", "examiner_1", "examiner_2", "Trưởng ban Chuyển đổi số"):
            assert forbidden.lower() not in str(cert).lower(), f"Forbidden title found in cert: {forbidden}"

        sample_audit = {
            "cert_id": "SYN-TEST-PDF",
            "filename": "Kiem_thu_bao_cao.docx",
            "doc_hash": cert["doc_hash"],
            "report_date_vn": "ngày 16 tháng 12 năm 2026",
            "report_datetime": "20:30:00 16/12/2026",
            "total_words": 50,
            "total_sentences": 3,
            "total_characters": 300,
            "verification": cert,
            "ai_detection": {
                "ai_percentage": 12.5, "perplexity": 92.4, "burstiness": 0.61, "yule_k": 85.0,
                "ci_95_low": 3.0, "ci_95_high": 31.0, "reliability_level": "THẤP",
                "academic_verdict": "AN TOÀN HỌC THUẬT", "stylometric_consistency": "Tự nhiên",
                "actual_sections": ["Mở đầu"], "section_distribution": [12.5],
                "model_attribution": {"primary_model": "Văn phong Tác giả Tự nhiên"},
            },
            "plagiarism": {"net_similarity_percentage": 0.0, "raw_similarity_percentage": 0.0, "highest_single_source": {"similarity": 0.0}, "longest_matching_sequence": 0, "quotes_excluded_count": 0, "verdict": "Đạt chuẩn"},
            "citation_integrity": {"citation_matching_ratio": None, "verdict": "Không có trích dẫn"},
            "spell_grammar_audit": {"summary_label": "0 lỗi", "details": []},
            "sources_verification": {"type1_unverified": [], "type2_academic": [], "type3_comprehensive": []},
            "sentences": [{"id": 1, "text": "Thử nghiệm công thức $\\sum_{i=1}^n x_i$.", "is_header": False, "risk_level": "human", "ai_confidence": 5.0, "diagnostics": ["Tự nhiên"]}],
        }
        pdf_bytes = compile_vector_pdf("main", sample_audit)
        assert pdf_bytes.startswith(b"%PDF-") and len(pdf_bytes) > 5000

    def _test_deep_vi_en_spelling_typography(self):
        from app.engines.spell_grammar_engine import spell_grammar_engine
        sample = (
            "Khả năng đọc lõi và chỉnh tả của hệ thóng này chưa nâng cấp đấng kể. "
            "Báo cáo nghiên cuu cần kiểm tra kêt quả , tuy nhiên lỗi dính câu.Hệ thống phải nhận diện accomodate."
        )
        res = spell_grammar_engine.audit_document(sample)
        err_texts = " | ".join(d["error_text"].lower() for d in res["details"])
        assert res["total_errors"] >= 6, res
        for expected in ("chỉnh tả", "đấng kể", "hệ thóng", "nghiên cuu", "kêt quả", "accomodate"):
            assert expected in err_texts, f"Missed '{expected}' in: {err_texts}"
        assert res["typography_count"] >= 2, res

    def _test_formatting_presentation_auditor(self):
        import io
        from docx import Document
        from docx.shared import Pt
        from app.engines.formatting_auditor import formatting_auditor

        doc = Document()
        p1 = doc.add_paragraph()
        r1 = p1.add_run("1.1 Giới thiệu bài toán nghiên cứu")
        r1.font.name = "Times New Roman"
        r1.font.size = Pt(12)
        p2 = doc.add_paragraph()
        r2 = p2.add_run("1.3 Phương pháp phân tích chi tiết mô hình thực nghiệm trong nghiên cứu.")
        r2.font.name = "Arial"
        r2.font.size = Pt(12)
        p3 = doc.add_paragraph("Hình 1: Kiến trúc tổng quan tham khảo tại https://example.com/raw-link")
        buf = io.BytesIO()
        doc.save(buf)

        raw_txt = "\n".join(p.text for p in doc.paragraphs)
        res = formatting_auditor.audit_formatting(raw_txt, filename="sample.docx", file_bytes=buf.getvalue())
        cats = " | ".join(x["category"] for x in res["issues"])
        assert res["total_issues"] >= 3, res
        assert "Phông chữ" in cats, cats
        assert "Đánh số đề mục" in cats, cats
        assert "Trình bày liên kết" in cats or "Tham chiếu Hình/Bảng" in cats, cats

    def _test_five_axis_academic_evaluator(self):
        from app.engines.academic_evaluator import academic_evaluator
        eval_res = academic_evaluator.evaluate_document(
            text="Nghiên cứu đánh giá 120 mẫu thực nghiệm đạt 94.5% độ chính xác [1].",
            sentences=[{"id": 1, "text": "Nghiên cứu đánh giá 120 mẫu thực nghiệm đạt 94.5% độ chính xác [1].", "is_header": False}],
            ai_result={"ai_percentage": 5.0, "perplexity": 72.0, "burstiness": 0.58, "cliche_count": 0},
            plag_audit={"net_similarity_percentage": 4.0, "highest_single_source": {"similarity": 3.0}},
            citation_audit={"hallucinated_citations_count": 0, "citation_matching_ratio": 100.0},
            sources_audit={"summary": {"unverified_count": 0}},
            spell_audit={"total_errors": 1, "spelling_count": 1, "typography_count": 0, "details": [{"severity": "HIGH"}]},
            formatting_audit={"formatting_score": 88.0, "total_issues": 1, "high_count": 0, "layout_metrics": {"detected_sections": ["Phương pháp", "Kết quả"]}},
        )
        assert 0.0 <= eval_res["overall_score"] <= 100.0
        dims = eval_res["dimensions"]
        assert len(dims) == 5
        assert sum(d["max_score"] for d in dims) == 100
        assert eval_res["grade"] in ("A+", "A", "B+", "B", "C+", "C", "D")
        assert len(eval_res["action_plan"]) >= 1

    def _test_vietnamese_consistency_and_proper_noun_rules(self):
        from app.engines.spell_grammar_engine import spell_grammar_engine
        bad_text = (
            "Người dân việt nam cần chuẩn bì kỹ cho dự án tại hà nội để giành cho thế hệ sau. "
            "Báo cáo ghi nhận hoà bình và hòa giải tăng 12,5% nhưng tỷ lệ khác là 14.5%, khối lượng 10kg đạt 50 % (xem bảng 1."
        )
        res = spell_grammar_engine.audit_document(bad_text)
        err_types = " | ".join(d["type"] for d in res["details"])
        assert res["consistency_count"] >= 3, res
        assert "Viết hoa danh từ riêng" in err_types, err_types
        assert "Lỗi nhất quán" in err_types or "Lỗi đóng mở ngoặc" in err_types, err_types
        assert "Lỗi quy chuẩn đơn vị" in err_types, err_types

        clean_text = (
            "Tại Việt Nam và thành phố Hà Nội, hệ thống đạt hòa giải bền vững với tỷ lệ 12,5% trên mẫu 10 kg (Bảng 1)."
        )
        clean_res = spell_grammar_engine.audit_document(clean_text)
        assert clean_res["consistency_count"] == 0, clean_res

    def _test_docx_binary_deep_presentation_checks(self):
        import io
        from docx import Document
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.shared import Pt
        from app.engines.formatting_auditor import formatting_auditor

        doc = Document()
        for h_txt in ("1. Mở đầu nghiên cứu khoa học", "2. Phương pháp đánh giá mô hình"):
            hp = doc.add_paragraph()
            hr = hp.add_run(h_txt)
            hr.bold = True
            hr.font.name = "Times New Roman"
            hr.font.size = Pt(13)
            for idx in range(2):
                bp = doc.add_paragraph(
                    f"Đoạn văn thứ {idx + 1} trình bày cơ sở lý thuyết, giả thuyết mô hình hóa và dữ liệu khảo sát học thuật dài."
                )
                bp.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY if idx == 0 else WD_ALIGN_PARAGRAPH.LEFT
                for r in bp.runs:
                    r.font.name = "Times New Roman"
                    r.font.size = Pt(12)

        tbl = doc.add_table(rows=1, cols=2)
        tbl.cell(0, 0).text = "Chỉ tiêu"
        tbl.cell(0, 1).text = "Giá trị"
        doc.add_paragraph("Bảng 1: Tổng hợp số liệu đo lường đặt sai xuống dưới bảng.")

        buf = io.BytesIO()
        doc.save(buf)
        raw_txt = "\n".join(p.text for p in doc.paragraphs)
        res = formatting_auditor.audit_formatting(raw_txt, filename="deep.docx", file_bytes=buf.getvalue())
        cats = " | ".join(x["category"] for x in res["issues"])
        assert "Định dạng đề mục (Heading)" in cats, cats
        assert "Căn lề đoạn văn" in cats, cats
        assert "Vị trí chú thích Bảng/Hình" in cats, cats

    def _test_ai_discourse_analyzer_multiaxes(self):
        from app.engines.ai_detector import DeepForensicAcademicAIDetector
        from app.engines.discourse_analyzer import discourse_analyzer

        det = DeepForensicAcademicAIDetector()
        ai_prose = (
            "## Tổng quan về chuyển đổi số\n\n"
            "Trong bối cảnh hiện nay, không thể phủ nhận rằng chuyển đổi số đóng vai trò then chốt trong việc nâng cao năng lực cạnh tranh — mở ra nhiều triển vọng mới. "
            "Bên cạnh đó, cần lưu ý rằng việc tối ưu hóa quy trình giúp tạo động lực mạnh mẽ cho sự phát triển bền vững và toàn diện.\n\n"
            "Thứ nhất, hệ thống tích hợp **Hiệu suất cao**: Nâng cao tốc độ xử lý dữ liệu trong mọi tình huống doanh nghiệp.\n"
            "Thứ hai, giải pháp đảm bảo **Tính linh hoạt**: Cho phép thích ứng nhanh chóng với biến động của thị trường hiện đại.\n"
            "Thứ ba, công nghệ thúc đẩy **Khả năng mở rộng**: Mang lại những giá trị thiết thực cho tổ chức quy mô lớn.\n"
            "Cuối cùng, nền tảng củng cố **Quản trị thông minh**: Đáp ứng ngày càng tốt hơn nhu cầu vận hành số hóa.\n\n"
            "Tóm lại, nhìn một cách toàn diện, đây là nền tảng vững chắc để phát triển bền vững và toàn diện."
        )
        ai_res = det.analyze_full_document(ai_prose)
        disc_ai = discourse_analyzer.analyze(ai_prose, ai_res["sentences"], ai_res)
        assert disc_ai["discourse_ai_score"] >= 50.0, disc_ai

        human_prose = (
            "Nhóm nghiên cứu tiến hành đo đạc độ trễ gói tin trên 42 thiết bị cảm biến LoRaWAN đặt tại tầng hầm tòa nhà B1 trong 14 ngày liên tục [1]. "
            "Khi tăng tải phát từ 10 byte lên 64 byte, tỷ lệ mất gói tăng từ 2,4% lên 11,8% tại nút xa nhất (p < 0,01). "
            "Riêng cảm biến số 07 bị nhiễu nguồn pin nên chúng tôi phải hàn lại tụ lọc 100 uF vào ngày thứ ba trước khi thu tiếp dữ liệu thô."
        )
        hum_res = det.analyze_full_document(human_prose)
        disc_hum = discourse_analyzer.analyze(human_prose, hum_res["sentences"], hum_res)
        assert disc_hum["discourse_ai_score"] < 35.0, disc_hum


if __name__ == "__main__":
    harness = ForensicRegressionHarness()
    res = harness.run_all_benchmarks()
    print(f"Benchmarks passed: {res['passed_tests']}/{res['total_tests']}")
    for d in res["details"]:
        print(f" - {d['name']}: {d['status']} {d['error'] or ''}")
    if not res["all_passed"]:
        sys.exit(1)
