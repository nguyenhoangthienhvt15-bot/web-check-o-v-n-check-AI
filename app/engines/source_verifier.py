from __future__ import annotations

import asyncio
import html as html_lib
import json
import re
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Set

import httpx

_UNVERIFIED_DOMAINS = (
    "facebook.com",
    "fb.com",
    "tiktok.com",
    "youtube.com",
    "youtu.be",
    "reddit.com",
    "quora.com",
    "voz.vn",
    "forum.voz.vn",
    "webtretho.com",
    "tinhte.vn",
    "spiderum.com",
    "medium.com",
    "viblo.asia",
    "blogspot.com",
    "wordpress.com",
    "kenh14.vn",
    "24h.com.vn",
    "wikipedia.org",
    "baike.baidu.com",
    "slideshare.net",
    "123docz.net",
    "123doc.net",
    "tailieu.vn",
    "studocu.com",
    "coursehero.com",
    "chegg.com",
)


class AcademicSourceVerificationEngine:
    """
    HỆ THỐNG THẨM TRA NGUỒN TRÍCH DẪN & XÁC THỰC DOI THỰC TẾ v4.0
    -------------------------------------------------------------
    1. Tách bạch hoàn toàn:
       - Dạng 1 (Nguồn cần kiểm chứng phát hiện THỰC TẾ trong tài liệu): CHỈ gắn cờ URL,
         tên miền mạng xã hội/diễn đàn/blog thực sự xuất hiện trong bài hoặc DOI 404/trích dẫn không khớp.
         Tuyệt đối KHÔNG tự sinh link diễn đàn giả lập khi bài không chứa nguồn đó.
       - Dạng 2 (DOI đã xác thực + Gợi ý tài liệu bình duyệt liên quan): Xác thực DOI thật trong bài
         qua CrossRef/OpenAlex và đề xuất tài liệu học thuật liên quan trực tuyến.
       - Dạng 3: Ma trận tổng hợp đối soát cả 2 nhóm.
    2. Sửa lỗi parse khoảng số [1-4] -> {1, 2, 3, 4} và xác thực sự tồn tại của DOI qua CrossRef API.
    """

    def __init__(self):
        self.claim_indicators = [
            "nghiên cứu", "thực tế", "hiệu quả", "công nghệ", "mô hình", "phát triển",
            "kết quả", "chứng minh", "dữ liệu", "hệ thống", "ứng dụng", "y tế",
            "khoa học", "đo lường", "thực nghiệm", "tác động", "khảo sát", "tối ưu",
            "rời rạc", "đồ thị", "thuật toán", "quy nạp", "bảo mật", "mã hóa",
            "sinh học", "gen", "kinh tế", "tài chính", "pháp luật", "giáo dục",
        ]

        # Kho dự phòng 100% DOI thật chỉ dùng khi máy chủ offline hoặc API ngoài giới hạn băng thông
        self.domain_academic_repo = {
            "DISCRETE_MATHEMATICS": [
                {
                    "paper_title": "A Note on Two Problems in Connexion with Graphs",
                    "authors": "Dijkstra, E. W.",
                    "journal": "Numerische Mathematik",
                    "publisher": "Springer",
                    "year": 1959,
                    "doi": "10.1007/BF01386390",
                    "scholar_query": "Dijkstra A note on two problems in connexion with graphs",
                    "recommendation": "Tài liệu tham khảo đồ thị kinh điển: [Dijkstra, Numer. Math., 1959].",
                },
                {
                    "paper_title": "On the Resemblance and Containment of Documents",
                    "authors": "Broder, A. Z.",
                    "journal": "IEEE Sequences '97 Proceedings",
                    "publisher": "IEEE",
                    "year": 1997,
                    "doi": "10.1109/SEQUEN.1997.666900",
                    "scholar_query": "Andrei Broder On the resemblance and containment of documents",
                    "recommendation": "Tài liệu đối sánh văn bản MinHash LSH: [Broder, IEEE, 1997].",
                },
            ],
            "AI_DATA_SCIENCE": [
                {
                    "paper_title": "Attention Is All You Need",
                    "authors": "Vaswani, A., Shazeer, N., Parmar, N. et al.",
                    "journal": "Advances in Neural Information Processing Systems (NeurIPS)",
                    "publisher": "NeurIPS",
                    "year": 2017,
                    "doi": "10.48550/arXiv.1706.03762",
                    "scholar_query": "Vaswani Attention Is All You Need NeurIPS 2017",
                    "recommendation": "Tài liệu nền tảng kiến trúc Transformer: [Vaswani et al., NeurIPS, 2017].",
                },
                {
                    "paper_title": "Spotting LLMs With Binoculars: Zero-Shot Detection of Machine-Generated Text",
                    "authors": "Hans, A., Schwarzschild, A., Cherepanova, V. et al.",
                    "journal": "ICML 2024",
                    "publisher": "PMLR / arXiv",
                    "year": 2024,
                    "doi": "10.48550/arXiv.2401.12070",
                    "scholar_query": "Hans Schwarzschild Spotting LLMs With Binoculars ICML 2024",
                    "recommendation": "Nghiên cứu phát hiện văn bản AI zero-shot: [Hans et al., ICML, 2024].",
                },
            ],
            "CYBERSECURITY_NETWORKS": [
                {
                    "paper_title": "New Directions in Cryptography",
                    "authors": "Diffie, W., Hellman, M.",
                    "journal": "IEEE Transactions on Information Theory",
                    "publisher": "IEEE",
                    "year": 1976,
                    "doi": "10.1109/TIT.1976.1055638",
                    "scholar_query": "Diffie Hellman New directions in cryptography IEEE 1976",
                    "recommendation": "Tài liệu mật mã học khóa công khai: [Diffie & Hellman, IEEE, 1976].",
                },
            ],
            "MEDICINE_HEALTH": [
                {
                    "paper_title": "High-Performance Medicine: The Convergence of Human and Artificial Intelligence",
                    "authors": "Topol, E. J.",
                    "journal": "Nature Medicine",
                    "publisher": "Nature Portfolio",
                    "year": 2019,
                    "doi": "10.1038/s41591-018-0300-7",
                    "scholar_query": "Topol High-performance medicine convergence human artificial intelligence",
                    "recommendation": "Tổng quan y tế số & AI: [Topol, Nat. Med., 2019].",
                },
            ],
            "GENERAL_ACADEMIC": [
                {
                    "paper_title": "Why Most Published Research Findings Are False",
                    "authors": "Ioannidis, J. P. A.",
                    "journal": "PLOS Medicine",
                    "publisher": "PLOS",
                    "year": 2005,
                    "doi": "10.1371/journal.pmed.0020124",
                    "scholar_query": "Ioannidis Why Most Published Research Findings Are False PLOS Medicine",
                    "recommendation": "Phương pháp luận liêm chính khoa học: [Ioannidis, PLoS Med., 2005].",
                },
            ],
        }

    def extract_meaningful_keywords(self, text: str, max_words: int = 5) -> str:
        clean = re.sub(r"[^\w\sÀ-ỹ\-]", " ", text)
        stopwords = {
            "trong", "những", "chúng", "được", "người", "không", "nhiều", "phần",
            "tổng", "quan", "công", "việc", "mang", "tính", "nhất", "như", "theo",
            "giúp", "quá", "trình", "các", "cho", "với", "một", "này", "khi", "đến",
            "trên", "dưới", "sau", "trước", "vào", "thực", "hiện", "chính", "đó", "ra",
        }
        words = [w for w in clean.split() if len(w) > 2 and w.lower() not in stopwords]
        return " ".join(words[:max_words]) if words else text[:40].strip()

    def classify_sentence_domain(self, text: str) -> str:
        t = text.lower()
        if any(k in t for k in ("rời rạc", "đồ thị", "cây khung", "dijkstra", "minhash", "bfs", "dfs", "hoán vị")):
            return "DISCRETE_MATHEMATICS"
        if any(k in t for k in ("tấn công", "lỗ hổng", "sqli", "xss", "mã hóa", "firewall", "an ninh mạng", "bảo mật")):
            return "CYBERSECURITY_NETWORKS"
        if any(k in t for k in ("y học", "bệnh nhân", "lâm sàng", "hormone", "estrogen", "sinh sản", "clinical")):
            return "MEDICINE_HEALTH"
        if any(k in t for k in ("trí tuệ nhân tạo", "học máy", "machine learning", "deep learning", "transformer", "mô hình")):
            return "AI_DATA_SCIENCE"
        return "GENERAL_ACADEMIC"

    async def _verify_doi_crossref(self, client: httpx.AsyncClient, doi: str) -> Dict[str, Any]:
        clean_doi = doi.rstrip(".,;)")
        if not re.match(r"^10\.\d{4,9}/[a-zA-Z0-9._\-–()/:]+$", clean_doi) or "fake" in clean_doi.lower() or "example" in clean_doi.lower():
            return {"doi": clean_doi, "exists": False, "reason": "Cú pháp DOI không hợp lệ hoặc có dấu hiệu giả lập."}
        try:
            r = await client.get(f"https://api.crossref.org/works/{urllib.parse.quote(clean_doi, safe='/')}")
            if r.status_code == 200:
                msg = r.json().get("message") or {}
                titles = msg.get("title") or []
                title = html_lib.unescape(titles[0]).strip() if titles else clean_doi
                authors_raw = msg.get("author") or []
                authors = ", ".join(
                    f"{a.get('family', '')} {a.get('given', '')}".strip()
                    for a in authors_raw[:3]
                    if a.get("family") or a.get("given")
                )
                if len(authors_raw) > 3:
                    authors += " et al."
                year = None
                for k in ("published-print", "published-online", "created"):
                    parts = (msg.get(k) or {}).get("date-parts") or []
                    if parts and parts[0]:
                        year = parts[0][0]
                        break
                journal = (msg.get("container-title") or ["CrossRef Registered Publication"])[0]
                publisher = msg.get("publisher") or "CrossRef Member"
                return {
                    "doi": clean_doi,
                    "exists": True,
                    "paper_title": title,
                    "authors": authors or "Registered Authors",
                    "journal": journal,
                    "publisher": publisher,
                    "year": year or "",
                }
            elif r.status_code == 404:
                return {
                    "doi": clean_doi,
                    "exists": False,
                    "reason": f"DOI '{clean_doi}' trả về HTTP 404 trên CrossRef (nguy cơ trích dẫn ảo do LLM tạo).",
                }
        except Exception:
            return {"doi": clean_doi, "exists": None, "reason": "Không thể kết nối CrossRef để kiểm chứng DOI."}
        return {"doi": clean_doi, "exists": None, "reason": "Không thể xác minh trạng thái DOI."}

    async def _query_openalex_async(self, client: httpx.AsyncClient, query: str) -> Optional[Dict[str, Any]]:
        try:
            url = f"https://api.openalex.org/works?search={urllib.parse.quote_plus(query)}&sort=cited_by_count:desc&per_page=1"
            r = await client.get(url)
            if r.status_code == 200:
                results = r.json().get("results", [])
                if results:
                    item = results[0]
                    raw_doi = (item.get("doi") or "").replace("https://doi.org/", "").strip()
                    if not raw_doi:
                        return None
                    authorships = item.get("authorships", [])
                    authors = [a.get("author", {}).get("display_name", "") for a in authorships[:3]]
                    authors_str = ", ".join(filter(None, authors))
                    if len(authorships) > 3:
                        authors_str += " et al."
                    loc = (item.get("primary_location") or {}).get("source") or {}
                    journal = loc.get("display_name") or "Peer-Reviewed Journal"
                    publisher = loc.get("host_organization_name") or "Academic Publisher"
                    year = item.get("publication_year") or 2024
                    title = item.get("title") or query
                    return {
                        "paper_title": title,
                        "authors": authors_str or "Research Authors",
                        "journal": journal,
                        "publisher": publisher,
                        "year": year,
                        "doi": raw_doi,
                        "scholar_query": f"{title} {year}",
                        "recommendation": f"Tài liệu gợi ý từ OpenAlex: [{authors_str}, {journal}, {year}].",
                        "offline_fallback": False,
                    }
        except Exception:
            pass
        return None

    async def audit_citation_integrity_async(
        self, text: str, enable_live_doi_check: Optional[bool] = None
    ) -> Dict[str, Any]:
        """Rà soát trích dẫn trong thân bài vs Danh mục tham khảo + kiểm chứng DOI sống trên CrossRef."""
        if enable_live_doi_check is None:
            try:
                from app.core.config import settings
                enable_live_doi_check = settings.ENABLE_LIVE_EXTERNAL_APIS
                timeout_sec = settings.LIVE_API_TIMEOUT_SECONDS
            except Exception:
                enable_live_doi_check = True
                timeout_sec = 3.0
        else:
            timeout_sec = 3.0

        ref_header_pattern = r"\n\s*(?:TÀI LIỆU THAM KHẢO|REFERENCES|BIBLIOGRAPHY|DANH MỤC THAM KHẢO)\b"
        ref_split = re.split(ref_header_pattern, text, flags=re.IGNORECASE)
        has_ref_section = len(ref_split) > 1
        body_text = ref_split[0]
        ref_text = ref_split[1] if has_ref_section else ""

        # Mở rộng chuẩn xác khoảng số [1-4], [1–4], [1, 2, 5-7]
        numeric_citations = re.findall(r"\[(\d+(?:\s*[-–,]\s*\d+)*)\]", body_text)
        cited_numbers: Set[int] = set()
        for nc in numeric_citations:
            for chunk in nc.split(","):
                chunk = chunk.strip()
                range_m = re.match(r"^(\d+)\s*[-–]\s*(\d+)$", chunk)
                if range_m:
                    a, b = int(range_m.group(1)), int(range_m.group(2))
                    if a <= b and (b - a) <= 50:
                        for n in range(a, b + 1):
                            cited_numbers.add(n)
                elif chunk.isdigit():
                    cited_numbers.add(int(chunk))

        author_year_citations = re.findall(
            r"\(([A-ZÀ-Ỹ][a-zA-Zà-ỹ\s]+(?:et al\.|và cs\.|& [A-ZÀ-Ỹ][a-zA-Zà-ỹ\s]+)?,\s*(?:19|20)\d{2}[a-z]?)\)",
            body_text,
        )

        raw_dois = re.findall(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+", text)
        dois_in_text = list(dict.fromkeys(d.rstrip(".,;)") for d in raw_dois))

        parsed_references: List[Dict[str, Any]] = []
        if has_ref_section:
            raw_lines = [l.strip() for l in ref_text.split("\n") if l.strip()]
            for l in raw_lines:
                num_m = re.match(r"^\[?(\d+)\]?[\.\)]\s*(.+)", l)
                doi_m = re.search(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+", l)
                doi_val = doi_m.group(0).rstrip(".,;)") if doi_m else ""
                if num_m:
                    parsed_references.append({
                        "id": int(num_m.group(1)),
                        "raw": l,
                        "content": num_m.group(2).strip(),
                        "doi": doi_val,
                    })
                elif len(l) > 15:
                    parsed_references.append({
                        "id": len(parsed_references) + 1,
                        "raw": l,
                        "content": l,
                        "doi": doi_val,
                    })

        ref_ids_available = {r["id"] for r in parsed_references}
        total_in_text = len(cited_numbers) + len(author_year_citations)
        matched_count = 0
        hallucinated_citations: List[Dict[str, Any]] = []

        for num in sorted(cited_numbers):
            if num in ref_ids_available:
                matched_count += 1
            else:
                hallucinated_citations.append({
                    "type": "unmatched_numeric",
                    "citation": f"[{num}]",
                    "reason": f"Trích dẫn [{num}] xuất hiện trong thân bài nhưng không có trong Danh mục Tài liệu tham khảo.",
                })

        for ay in author_year_citations:
            raw_author = ay.split(",")[0].strip().lower()
            clean_author = re.sub(r"\b(?:et\s+al\.?|và\s+cs\.?)", "", raw_author, flags=re.IGNORECASE)
            clean_author = clean_author.split("&")[0].strip().rstrip(".")
            year_m = re.search(r"(19|20)\d{2}", ay)
            year_str = year_m.group(0) if year_m else ""
            matched = any(
                clean_author and clean_author in r["content"].lower() and (not year_str or year_str in r["content"])
                for r in parsed_references
            )
            if matched:
                matched_count += 1
            else:
                hallucinated_citations.append({
                    "type": "unmatched_author_year",
                    "citation": f"({ay})",
                    "reason": f"Trích dẫn ({ay}) chưa tìm thấy mục tương ứng trong Danh mục Tài liệu tham khảo.",
                })

        verified_dois: List[Dict[str, Any]] = []
        if dois_in_text:
            if enable_live_doi_check:
                headers = {"User-Agent": "SynapesAcademicAudit/4.0 (mailto:nguyenhoangthien.hvt.15@gmail.com)"}
                timeout = httpx.Timeout(timeout_sec, connect=2.0)
                async with httpx.AsyncClient(headers=headers, timeout=timeout, follow_redirects=True) as client:
                    doi_results = await asyncio.gather(
                        *[self._verify_doi_crossref(client, d) for d in dois_in_text[:15]],
                        return_exceptions=True,
                    )
                for res in doi_results:
                    if isinstance(res, dict):
                        if res.get("exists") is True:
                            verified_dois.append(res)
                        elif res.get("exists") is False:
                            hallucinated_citations.append({
                                "type": "nonexistent_doi",
                                "citation": res["doi"],
                                "reason": res.get("reason", f"DOI '{res['doi']}' không tồn tại trên CrossRef."),
                            })
            else:
                for doi in dois_in_text:
                    if not re.match(r"^10\.\d{4,9}/[a-zA-Z0-9._\-–()/:]+$", doi) or "fake" in doi.lower() or "example" in doi.lower():
                        hallucinated_citations.append({
                            "type": "malformed_doi",
                            "citation": doi,
                            "reason": f"Mã DOI '{doi}' sai cú pháp chuẩn CrossRef hoặc có dấu hiệu giả lập.",
                        })

        if total_in_text > 0:
            matching_ratio: Optional[float] = round((matched_count / total_in_text) * 100, 1)
        elif has_ref_section and len(parsed_references) > 0:
            matching_ratio = 100.0
        else:
            matching_ratio = None

        hallucinated_detected = len(hallucinated_citations) > 0

        if hallucinated_detected:
            verdict = f"CẢNH BÁO: Phát hiện {len(hallucinated_citations)} trích dẫn không khớp hoặc DOI không tồn tại."
            status_badge = "CẢNH BÁO TRÍCH DẪN"
        elif total_in_text > 0:
            verdict = "HỆ THỐNG TRÍCH DẪN KHỚP CHUẨN: Các trích dẫn trong bài đều có trong danh mục tham khảo."
            status_badge = "ĐẠT CHUẨN TRÍCH DẪN"
        elif verified_dois:
            verdict = f"Đã xác thực {len(verified_dois)} mã DOI tồn tại hợp lệ trên hệ thống CrossRef."
            status_badge = "DOI ĐÃ XÁC THỰC"
        else:
            verdict = "Văn bản không sử dụng ký hiệu trích dẫn hình thức [n] hoặc (Tác giả, Năm)."
            status_badge = "KHÔNG CÓ TRÍCH DẪN HÌNH THỨC"

        return {
            "has_references_section": has_ref_section,
            "total_in_text_citations": total_in_text,
            "matched_citations_count": matched_count,
            "citation_matching_ratio": matching_ratio,
            "hallucinated_citations_detected": hallucinated_detected,
            "hallucinated_citations_count": len(hallucinated_citations),
            "hallucinated_citations": hallucinated_citations,
            "verified_dois": verified_dois,
            "total_references_listed": len(parsed_references),
            "dois_detected_count": len(dois_in_text),
            "verdict": verdict,
            "status_badge": status_badge,
        }

    def audit_citation_integrity(self, text: str) -> Dict[str, Any]:
        """Wrapper đồng bộ cho test & tương thích ngược."""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None
        if loop and loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(asyncio.run, self.audit_citation_integrity_async(text, enable_live_doi_check=False)).result()
        return asyncio.run(self.audit_citation_integrity_async(text, enable_live_doi_check=False))

    def _extract_real_unverified_urls(self, text: str, enriched_sentences: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """CHỈ trích xuất các URL/tên miền kém kiểm chứng thực sự có mặt trong văn bản người dùng."""
        found_items: List[Dict[str, Any]] = []
        seen_urls: Set[str] = set()

        url_rx = re.compile(r"(https?://[^\s\)\]>\"']+)", re.IGNORECASE)
        for m in url_rx.finditer(text):
            raw_url = m.group(1).rstrip(".,;)")
            parsed = urllib.parse.urlparse(raw_url)
            host = (parsed.netloc or "").lower().lstrip("www.")
            if not host or raw_url in seen_urls:
                continue
            if any(bad == host or host.endswith("." + bad) for bad in _UNVERIFIED_DOMAINS):
                seen_urls.add(raw_url)
                sent_ctx = raw_url
                sent_id = None
                for s in enriched_sentences:
                    if raw_url in s.get("text", ""):
                        sent_ctx = s["text"]
                        sent_id = s["id"]
                        break
                found_items.append({
                    "id": len(found_items) + 1,
                    "sentence_id": sent_id,
                    "domain": host,
                    "claim_text": sent_ctx,
                    "source_title": f"Liên kết không qua bình duyệt phát hiện trong bài ({host})",
                    "source_domain": host,
                    "source_platform": host,
                    "source_url": raw_url,
                    "credibility_rating": "CẦN KIỂM CHỨNG (Nguồn phi học thuật)",
                    "risk_analysis": f"Tài liệu có chứa liên kết tới '{host}', đây là nền tảng mạng xã hội, diễn đàn hoặc trang không qua bình duyệt khoa học.",
                    "recommendation": "Nên thay thế liên kết này bằng công trình nghiên cứu có mã DOI hoặc xuất bản phẩm bình duyệt.",
                })
        return found_items

    async def verify_sources_async(
        self,
        text: str,
        enriched_sentences: List[Dict[str, Any]],
        citation_audit: Optional[Dict[str, Any]] = None,
        enable_live: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """Thẩm tra nguồn thực tế trong bài + đề xuất tài liệu học thuật liên quan."""
        if enable_live is None:
            try:
                from app.core.config import settings
                enable_live = settings.ENABLE_LIVE_EXTERNAL_APIS
                timeout_sec = settings.LIVE_API_TIMEOUT_SECONDS
            except Exception:
                enable_live = True
                timeout_sec = 3.0
        else:
            timeout_sec = 3.0

        # DẠNG 1: CHỈ ghi nhận các nguồn thiếu kiểm chứng THỰC SỰ xuất hiện trong tài liệu
        type1_unverified = self._extract_real_unverified_urls(text, enriched_sentences)
        if citation_audit:
            for hc in citation_audit.get("hallucinated_citations", []):
                if hc.get("type") in ("nonexistent_doi", "malformed_doi", "unmatched_numeric", "unmatched_author_year"):
                    type1_unverified.append({
                        "id": len(type1_unverified) + 1,
                        "sentence_id": None,
                        "domain": "citation-audit",
                        "claim_text": f"Trích dẫn ghi nhận: {hc.get('citation', '')}",
                        "source_title": f"Cảnh báo liêm chính trích dẫn: {hc.get('citation', '')}",
                        "source_domain": "citation-audit",
                        "source_platform": "Đối soát DOI / Danh mục",
                        "source_url": f"https://scholar.google.com/scholar?q={urllib.parse.quote_plus(str(hc.get('citation', '')))}",
                        "credibility_rating": "CẦN KIỂM CHỨNG (Nghi vấn trích dẫn ảo/thiếu)",
                        "risk_analysis": hc.get("reason", ""),
                        "recommendation": "Kiểm tra lại mã DOI hoặc bổ sung mục tương ứng vào Danh mục Tài liệu tham khảo.",
                    })

        # DẠNG 2: DOI thật đã xác thực có trong bài + Tài liệu bình duyệt gợi ý từ OpenAlex
        type2_academic: List[Dict[str, Any]] = []
        seen_dois: Set[str] = set()

        if citation_audit:
            for vd in citation_audit.get("verified_dois", []):
                doi = vd["doi"]
                if doi in seen_dois:
                    continue
                seen_dois.add(doi)
                type2_academic.append({
                    "id": len(type2_academic) + 1,
                    "sentence_id": None,
                    "source_role": "VERIFIED_IN_DOC",
                    "domain": "IN_TEXT_DOI",
                    "claim_text": f"DOI trích dẫn trong tài liệu: {doi}",
                    "paper_title": vd.get("paper_title", doi),
                    "authors": vd.get("authors", ""),
                    "journal": vd.get("journal", "CrossRef Verified"),
                    "publisher": vd.get("publisher", ""),
                    "year": vd.get("year", ""),
                    "doi": doi,
                    "doi_url": f"https://doi.org/{doi}",
                    "scholar_url": f"https://scholar.google.com/scholar?q={urllib.parse.quote_plus(vd.get('paper_title', doi))}",
                    "credibility_rating": "ĐÃ XÁC THỰC (DOI Tồn tại trên CrossRef)",
                    "peer_review_status": "Đã xác thực trực tuyến",
                    "recommendation": "Mã DOI trích dẫn trong bài hợp lệ và tồn tại trên hệ thống CrossRef.",
                    "offline_fallback": False,
                })

        candidate_claims: List[Dict[str, Any]] = []
        for s in enriched_sentences:
            s_text = (s.get("text") or "").strip()
            if len(s_text) < 25 or s.get("is_header"):
                continue
            has_ind = any(ind in s_text.lower() for ind in self.claim_indicators)
            if has_ind or s.get("is_ai") or s.get("ai_confidence", 0) >= 40:
                candidate_claims.append(s)
            if len(candidate_claims) >= 5:
                break

        if not candidate_claims and enriched_sentences:
            first_content = next((s for s in enriched_sentences if not s.get("is_header")), enriched_sentences[0])
            candidate_claims = [first_content]

        if enable_live and candidate_claims:
            headers = {"User-Agent": "SynapesAcademicAudit/4.0 (mailto:nguyenhoangthien.hvt.15@gmail.com)"}
            timeout = httpx.Timeout(timeout_sec, connect=2.0)
            async with httpx.AsyncClient(headers=headers, timeout=timeout, follow_redirects=True) as client:
                kws = [self.extract_meaningful_keywords(c["text"], max_words=5) for c in candidate_claims]
                live_results = await asyncio.gather(
                    *[self._query_openalex_async(client, kw) for kw in kws],
                    return_exceptions=True,
                )
            for s, item in zip(candidate_claims, live_results):
                if isinstance(item, dict) and item.get("doi") and item["doi"] not in seen_dois:
                    seen_dois.add(item["doi"])
                    dom = self.classify_sentence_domain(s["text"])
                    type2_academic.append({
                        "id": len(type2_academic) + 1,
                        "sentence_id": s.get("id"),
                        "source_role": "RECOMMENDED_REF",
                        "domain": dom,
                        "claim_text": s["text"],
                        "paper_title": item["paper_title"],
                        "authors": item["authors"],
                        "journal": item["journal"],
                        "publisher": item["publisher"],
                        "year": item["year"],
                        "doi": item["doi"],
                        "doi_url": f"https://doi.org/{item['doi']}",
                        "scholar_url": f"https://scholar.google.com/scholar?q={urllib.parse.quote_plus(item['scholar_query'])}",
                        "credibility_rating": "GỢI Ý THAM KHẢO (OpenAlex Peer-Reviewed)",
                        "peer_review_status": "Đã bình duyệt (OpenAlex)",
                        "recommendation": item["recommendation"],
                        "offline_fallback": False,
                    })

        # Fallback kho DOI tĩnh CHỈ khi hoàn toàn không lấy được gợi ý OpenAlex nào
        if not type2_academic and candidate_claims:
            dom = self.classify_sentence_domain(candidate_claims[0]["text"])
            acad_item = self.domain_academic_repo.get(dom, self.domain_academic_repo["GENERAL_ACADEMIC"])[0]
            type2_academic.append({
                "id": 1,
                "sentence_id": candidate_claims[0].get("id"),
                "source_role": "RECOMMENDED_REF",
                "domain": dom,
                "claim_text": candidate_claims[0]["text"],
                "paper_title": acad_item["paper_title"],
                "authors": acad_item["authors"],
                "journal": acad_item["journal"],
                "publisher": acad_item["publisher"],
                "year": acad_item["year"],
                "doi": acad_item["doi"],
                "doi_url": f"https://doi.org/{acad_item['doi']}",
                "scholar_url": f"https://scholar.google.com/scholar?q={urllib.parse.quote_plus(acad_item['scholar_query'])}",
                "credibility_rating": "GỢI Ý THAM KHẢO (Kho dự phòng ngoại tuyến)",
                "peer_review_status": "DOI đã xác thực (Offline Fallback)",
                "recommendation": acad_item["recommendation"],
                "offline_fallback": True,
            })

        # DẠNG 3: Tổng hợp thực chất
        type3_comprehensive: List[Dict[str, Any]] = []
        comp_id = 1
        for item in type2_academic:
            type3_comprehensive.append({
                "id": comp_id,
                "type": "ACADEMIC",
                "type_name": "Nguồn Xác thực / Tài liệu Bình duyệt",
                "sentence_id": item.get("sentence_id"),
                "claim_text": item["claim_text"],
                "source_name": f"{item['paper_title']} ({item['journal']}, {item['year']})",
                "reference_url": item["doi_url"],
                "scholar_url": item["scholar_url"],
                "credibility": item["credibility_rating"],
                "status": "ĐÃ XÁC THỰC" if item.get("source_role") == "VERIFIED_IN_DOC" else "GỢI Ý THAM KHẢO",
            })
            comp_id += 1

        for item in type1_unverified:
            type3_comprehensive.append({
                "id": comp_id,
                "type": "UNVERIFIED",
                "type_name": "Nguồn / Trích dẫn Cần kiểm chứng",
                "sentence_id": item.get("sentence_id"),
                "claim_text": item["claim_text"],
                "source_name": f"{item['source_title']} [{item['source_domain']}]",
                "reference_url": item["source_url"],
                "credibility": item["credibility_rating"],
                "status": "CẦN KIỂM TRA",
            })
            comp_id += 1

        total_sources = len(type3_comprehensive)
        academic_count = len(type2_academic)
        unverified_count = len(type1_unverified)
        verification_index = round((academic_count / total_sources * 100), 1) if total_sources > 0 else 100.0

        return {
            "summary": {
                "total_sources": total_sources,
                "academic_count": academic_count,
                "unverified_count": unverified_count,
                "verification_index": verification_index,
                "status": "CẦN RÀ SOÁT NGUỒN" if unverified_count > 0 else "KHÔNG PHÁT HIỆN NGUỒN RỦI RO",
            },
            "type1_unverified": type1_unverified,
            "type2_academic": type2_academic,
            "type3_comprehensive": type3_comprehensive,
        }

    def verify_sources(
        self, text: str, enriched_sentences: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Wrapper đồng bộ cho môi trường test không bật live external requests."""
        cit = self.audit_citation_integrity(text)
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None
        if loop and loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(asyncio.run, self.verify_sources_async(text, enriched_sentences, citation_audit=cit, enable_live=False)).result()
        return asyncio.run(self.verify_sources_async(text, enriched_sentences, citation_audit=cit, enable_live=False))
