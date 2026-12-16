# SYNAPES AUDIT v4.0 — Hệ thống Phân tích Tính toàn vẹn Học thuật

Nền tảng web & API miễn phí 100% hỗ trợ rà soát toàn diện tài liệu học thuật (`.docx`, `.pdf`, `.txt`):
- **Stylometry & Phân tích Văn phong AI:** Kết hợp độ bất ngờ từ vựng chuẩn hóa trên ngữ liệu thực (`wordfreq` VI/EN), biến thiên nhịp câu đa tầng (Multi-level Burstiness), phân tích mật độ sáo ngữ và chỉ số thực chứng định lượng (không dùng cấu trúc nhị phân cứng nhắc, miễn trừ toán học & mã giả CLRS).
- **Đối soát Đạo văn & Paraphrase Ngữ nghĩa:** Truy vấn song song thời gian thực tới các kho tri thức công khai (`OpenAlex`, `CrossRef`, `arXiv`, `Wikipedia`) kết hợp MinHash LSH và so khớp khái niệm/hình thái từ (`rapidfuzz`), tính tách bạch **Trùng thô (Raw Similarity)** và **Trùng hiệu chỉnh (Net Similarity)**.
- **Thẩm tra Nguồn & Chống Trích dẫn Ảo:** Đối chiếu trích dẫn nội văn `[n]` / `(Tác giả, Năm)` với Danh mục Tài liệu tham khảo và kiểm chứng tồn tại **DOI thật trực tiếp trên CrossRef**.
- **Chính tả, Ngữ pháp & Công thức Toán (VI–EN):** Kiểm tra hình thái âm tiết Tiếng Việt, từ điển ngữ liệu VI/EN, và chuyển đổi công thức Word OMML sang LaTeX.
- **Xuất Báo cáo Vector PDF & Xác thực QR:** Biên soạn Vector PDF qua `typst` kèm mã QR ký HMAC-SHA256 lưu trữ bền vững trên SQLite.

## Triển khai & Chạy cục bộ

Triển khai production miễn phí 100% trên Render (`render.yaml` + `Dockerfile`) với auto-deploy từ nhánh `main`: [https://synapeseducheck.onrender.com](https://synapeseducheck.onrender.com).

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## Tác giả & Liên hệ
- **Tác giả dự án:** Nguyễn Hoàng Thiện [SYNAPES]
- **Email liên hệ:** [nguyenhoangthien.hvt.15@gmail.com](mailto:nguyenhoangthien.hvt.15@gmail.com)
