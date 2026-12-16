from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import threading
import time
import urllib.parse
from datetime import timedelta, timezone
from typing import Any, Dict, List, Optional

VN_TZ = timezone(timedelta(hours=7))
_RUNTIME_VERIFY_FALLBACK = secrets.token_hex(32)


class VerificationService:
    """
    DỊCH VỤ XÁC THỰC TÍNH TOÀN VẸN BIÊN BẢN & CHỨNG THƯ SỐ HÓA (SQLITE + HMAC-SHA256)
    ---------------------------------------------------------------------------------
    Lưu trữ mã băm SHA-256, chỉ số định lượng và ý kiến giải trình của tác giả bền vững
    trên SQLite (WAL mode) để bảo đảm tính xác thực khi tra cứu qua mã QR.
    """

    def __init__(self, db_path: Optional[str] = None):
        if db_path:
            self._db_path = db_path
        else:
            try:
                from app.core.config import settings
                self._db_path = settings.DB_PATH
            except Exception:
                self._db_path = os.path.join(
                    os.path.dirname(os.path.dirname(__file__)),
                    "storage",
                    "synapes_audit.db",
                )

        self._lock = threading.RLock()
        self._init_db()
        self._ensure_default_seed()

    def _connect(self) -> sqlite3.Connection:
        os.makedirs(os.path.dirname(self._db_path), exist_ok=True)
        conn = sqlite3.connect(self._db_path, timeout=15.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        return conn

    def _init_db(self) -> None:
        with self._lock:
            with self._connect() as conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS certificates (
                        cert_id TEXT PRIMARY KEY,
                        norm_id TEXT NOT NULL,
                        short_hash TEXT NOT NULL,
                        doc_hash TEXT NOT NULL,
                        payload_json TEXT NOT NULL,
                        created_at REAL NOT NULL
                    )
                    """
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_cert_short_hash ON certificates(short_hash)"
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_cert_doc_hash ON certificates(doc_hash)"
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_cert_norm_id ON certificates(norm_id)"
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS rebuttals (
                        cert_id TEXT NOT NULL,
                        sentence_id INTEGER NOT NULL,
                        reason TEXT NOT NULL,
                        notes TEXT NOT NULL DEFAULT '',
                        created_at REAL NOT NULL,
                        PRIMARY KEY (cert_id, sentence_id)
                    )
                    """
                )
                conn.commit()

    def _normalize_key(self, key: Optional[str]) -> str:
        """Chuẩn hóa khóa tra cứu (bỏ dấu thanh Đ/đ, dấu gạch và khoảng trắng)."""
        if not key:
            return ""
        k = key.strip().upper()
        k = k.replace("Đ", "D").replace("đ", "d")
        k = k.replace("/", "").replace("-", "").replace("_", "").replace(" ", "")
        return k

    def _ensure_default_seed(self) -> None:
        try:
            with self._lock:
                with self._connect() as conn:
                    row = conn.execute("SELECT COUNT(*) AS cnt FROM certificates").fetchone()
                    if row and int(row["cnt"]) > 0:
                        return
        except Exception:
            pass

        self.register_certificate(
            cert_id="SYN-2026/BB-GDHT-09",
            filename="Tai_lieu_kiem_dinh_mau.docx",
            text="Tài liệu kiểm định liêm chính học thuật mẫu",
            ai_percentage=0.0,
            plag_percentage=0.0,
            orig_percentage=100.0,
            ppl=111.0,
            burstiness=0.64,
            report_date_vn="ngày 16 tháng 12 năm 2026",
            report_datetime="20:00:00 16/12/2026",
            net_similarity=0.0,
            raw_similarity=0.0,
            ci_95_low=0.0,
            ci_95_high=2.5,
            yule_k=85.0,
            citation_matching_ratio=100.0,
        )

    def register_certificate(
        self,
        cert_id: str,
        filename: str,
        text: str,
        ai_percentage: float,
        plag_percentage: float,
        orig_percentage: float,
        ppl: float,
        burstiness: float,
        report_date_vn: str,
        report_datetime: str,
        total_words: int = 0,
        total_sentences: int = 0,
        net_similarity: Optional[float] = None,
        raw_similarity: Optional[float] = None,
        highest_single_source_pct: Optional[float] = None,
        ci_95_low: Optional[float] = None,
        ci_95_high: Optional[float] = None,
        yule_k: Optional[float] = None,
        citation_matching_ratio: Optional[float] = None,
        model_attribution: Optional[Dict[str, Any]] = None,
        academic_verdict: Optional[str] = None,
        verdict_badge: Optional[str] = None,
        academic_integrity_index: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Tạo và lưu chứng thư xác thực tự động vào SQLite kèm URL QR ký HMAC-SHA256."""
        doc_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
        short_hash = doc_hash[:16]

        net_sim = net_similarity if net_similarity is not None else plag_percentage
        raw_sim = raw_similarity if raw_similarity is not None else plag_percentage
        hs_pct = highest_single_source_pct if highest_single_source_pct is not None else net_sim
        ci_l = ci_95_low if ci_95_low is not None else max(0.0, round(ai_percentage - 3.5, 1))
        ci_h = ci_95_high if ci_95_high is not None else min(100.0, round(ai_percentage + 3.5, 1))
        yk = yule_k if yule_k is not None else 85.0
        cmr = citation_matching_ratio
        primary_model = (model_attribution or {}).get(
            "primary_model", "Văn phong Tác giả Tự nhiên (Stylometric Profile)"
        )
        verdict = academic_verdict or "AN TOÀN HỌC THUẬT (ĐẠT CHUẨN XUẤT BẢN)"
        badge = verdict_badge or "SAFE_AUTHENTIC"
        aii = academic_integrity_index if academic_integrity_index is not None else 95.0

        query_params = [
            f"id={urllib.parse.quote(cert_id)}",
            f"hash={short_hash}",
            f"fn={urllib.parse.quote(filename)}",
            f"orig={orig_percentage}",
            f"ai={ai_percentage}",
            f"plag={net_sim}",
            f"netsim={net_sim}",
            f"rawsim={raw_sim}",
            f"hs={hs_pct}",
            f"cil={ci_l}",
            f"cih={ci_h}",
            f"yk={yk}",
            f"cmr={cmr if cmr is not None else 'na'}",
            f"ppl={ppl}",
            f"b={burstiness}",
            f"dt={urllib.parse.quote(report_datetime)}",
            f"w={total_words or len(text.split())}",
            f"s={total_sentences}",
            f"mdl={urllib.parse.quote(primary_model)}",
        ]
        sig = self.sign_qr_params(
            cert_id=cert_id,
            doc_hash=short_hash,
            orig=orig_percentage,
            ai=ai_percentage,
            plag=net_sim,
            ppl=ppl,
            b=burstiness,
        )
        query_params.append(f"sig={sig}")
        verification_url = f"/verify?{'&'.join(query_params)}"
        now_ts = time.time()

        cert_data: Dict[str, Any] = {
            "cert_id": cert_id,
            "filename": filename,
            "doc_hash": doc_hash,
            "short_hash": short_hash,
            "ai_percentage": ai_percentage,
            "plag_percentage": net_sim,
            "net_similarity": net_sim,
            "raw_similarity": raw_sim,
            "highest_single_source_pct": hs_pct,
            "originality_percentage": orig_percentage,
            "ci_95": [ci_l, ci_h],
            "ci_95_low": ci_l,
            "ci_95_high": ci_h,
            "yule_k": yk,
            "citation_matching_ratio": cmr,
            "perplexity": ppl,
            "burstiness": burstiness,
            "model_attribution": model_attribution
            or {"primary_model": primary_model, "confidence": 0.9, "family": "natural"},
            "academic_verdict": verdict,
            "verdict_badge": badge,
            "academic_integrity_index": aii,
            "report_date_vn": report_date_vn,
            "report_datetime": report_datetime,
            "total_words": total_words or len(text.split()),
            "total_sentences": total_sentences,
            "organization": "SYNAPES AUDIT — Hệ thống Phân tích & Đối soát Học thuật Tự động",
            "engine_version": "SYNAPES Engine v4.0",
            "verification_method": "SHA-256 + HMAC-SHA256",
            "regulatory_framework": "Tham chiếu quy chuẩn Thông tư 08/2021/TT-BGDĐT, COPE & IEEE",
            "academic_disclaimer": (
                "Kết quả phân tích định lượng bằng thuật toán chỉ mang tính chất tham khảo kỹ thuật "
                "hỗ trợ rà soát học thuật, không thay thế quyết định đánh giá của cơ sở đào tạo."
            ),
            "verification_url": verification_url,
            "qr_sig": sig,
            "status": "VALID_AUTHENTIC",
            "created_at": now_ts,
        }

        payload_str = json.dumps(cert_data, ensure_ascii=False)
        norm_id = self._normalize_key(cert_id)

        with self._lock:
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO certificates
                    (cert_id, norm_id, short_hash, doc_hash, payload_json, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (cert_id, norm_id, short_hash, doc_hash, payload_str, now_ts),
                )
                conn.commit()

        cert_data["rebuttals"] = self.get_rebuttals(cert_id)
        return cert_data

    def _get_hmac_secret(self) -> bytes:
        try:
            from app.core.config import settings
            sec = settings.SYNAPES_HMAC_SECRET
        except Exception:
            sec = os.getenv("SYNAPES_HMAC_SECRET", _RUNTIME_VERIFY_FALLBACK)
        return sec.encode("utf-8")

    def sign_qr_params(
        self,
        cert_id: str,
        doc_hash: Optional[str] = "",
        orig: Optional[float] = None,
        ai: Optional[float] = None,
        plag: Optional[float] = None,
        ppl: Optional[float] = None,
        b: Optional[float] = None,
    ) -> str:
        """Tạo chữ ký HMAC-SHA256 16 ký tự cho tham số biên bản QR chống sửa URL."""
        canonical = "|".join(
            [
                str(cert_id or "").strip(),
                str(doc_hash or "").strip()[:16],
                f"{float(orig):.1f}" if orig is not None else "",
                f"{float(ai):.1f}" if ai is not None else "",
                f"{float(plag):.1f}" if plag is not None else "",
                f"{float(ppl):.1f}" if ppl is not None else "",
                f"{float(b):.2f}" if b is not None else "",
            ]
        )
        return hmac.new(
            self._get_hmac_secret(), canonical.encode("utf-8"), hashlib.sha256
        ).hexdigest()[:16]

    def verify_qr_signature(
        self,
        sig: Optional[str],
        cert_id: Optional[str],
        doc_hash: Optional[str] = "",
        orig: Optional[float] = None,
        ai: Optional[float] = None,
        plag: Optional[float] = None,
        ppl: Optional[float] = None,
        b: Optional[float] = None,
    ) -> bool:
        """Kiểm tra tính hợp lệ của chữ ký QR HMAC-SHA256."""
        if not sig or not cert_id:
            return False
        expected = self.sign_qr_params(
            cert_id=cert_id,
            doc_hash=doc_hash,
            orig=orig,
            ai=ai,
            plag=plag,
            ppl=ppl,
            b=b,
        )
        return hmac.compare_digest(sig.strip(), expected)

    def save_rebuttal(
        self, cert_id: str, sentence_id: int, reason: str, notes: str = ""
    ) -> Dict[str, Any]:
        """Lưu giải trình học thuật của tác giả theo từng câu xuống SQLite."""
        now_ts = time.time()
        clean_reason = (reason or "Giải trình chuyên môn").strip()[:300]
        clean_notes = (notes or "").strip()[:1500]
        with self._lock:
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO rebuttals
                    (cert_id, sentence_id, reason, notes, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (cert_id, int(sentence_id), clean_reason, clean_notes, now_ts),
                )
                conn.commit()
        return {
            "cert_id": cert_id,
            "sentence_id": int(sentence_id),
            "reason": clean_reason,
            "notes": clean_notes,
            "created_at": now_ts,
        }

    def delete_rebuttal(self, cert_id: str, sentence_id: int) -> bool:
        with self._lock:
            with self._connect() as conn:
                cur = conn.execute(
                    "DELETE FROM rebuttals WHERE cert_id = ? AND sentence_id = ?",
                    (cert_id, int(sentence_id)),
                )
                conn.commit()
                return cur.rowcount > 0

    def get_rebuttals(self, cert_id: str) -> List[Dict[str, Any]]:
        if not cert_id:
            return []
        with self._lock:
            with self._connect() as conn:
                rows = conn.execute(
                    """
                    SELECT cert_id, sentence_id, reason, notes, created_at
                    FROM rebuttals
                    WHERE cert_id = ?
                    ORDER BY sentence_id ASC
                    """,
                    (cert_id,),
                ).fetchall()
                return [
                    {
                        "cert_id": r["cert_id"],
                        "sentence_id": r["sentence_id"],
                        "reason": r["reason"],
                        "notes": r["notes"],
                        "created_at": r["created_at"],
                    }
                    for r in rows
                ]

    def get_certificate(
        self, cert_id: Optional[str] = None, doc_hash: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """Tra cứu biên bản theo mã chứng thư hoặc mã băm tài liệu từ SQLite."""
        with self._lock:
            with self._connect() as conn:
                row = None
                if cert_id:
                    row = conn.execute(
                        "SELECT payload_json FROM certificates WHERE cert_id = ?",
                        (cert_id,),
                    ).fetchone()
                if not row and doc_hash:
                    row = conn.execute(
                        """
                        SELECT payload_json FROM certificates
                        WHERE doc_hash = ? OR short_hash = ?
                        ORDER BY created_at DESC LIMIT 1
                        """,
                        (doc_hash, doc_hash[:16]),
                    ).fetchone()

                if not row:
                    target_norm = (
                        self._normalize_key(cert_id)
                        if cert_id
                        else self._normalize_key(doc_hash)
                    )
                    if target_norm:
                        row = conn.execute(
                            """
                            SELECT payload_json FROM certificates
                            WHERE norm_id = ?
                            ORDER BY created_at DESC LIMIT 1
                            """,
                            (target_norm,),
                        ).fetchone()
                        if not row and len(target_norm) >= 4:
                            suffix = target_norm[-4:]
                            candidates = conn.execute(
                                "SELECT cert_id, short_hash, doc_hash, payload_json FROM certificates ORDER BY created_at DESC LIMIT 200"
                            ).fetchall()
                            for c in candidates:
                                if (
                                    self._normalize_key(c["short_hash"]) == target_norm
                                    or self._normalize_key(c["doc_hash"]) == target_norm
                                    or c["cert_id"].split("-")[-1].upper() == suffix
                                ):
                                    row = c
                                    break

                if not row:
                    return None

                data = json.loads(row["payload_json"])
                data["rebuttals"] = self.get_rebuttals(data.get("cert_id", ""))
                return data


# Singleton instance
verification_service = VerificationService()
