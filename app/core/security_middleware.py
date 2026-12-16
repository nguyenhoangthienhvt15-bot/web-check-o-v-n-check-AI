"""
SYNAPES SECURITY GATEWAY & MULTI-LAYER FIREWALL MIDDLEWARE
Hệ thống tường lửa ứng dụng đa tầng bảo vệ máy chủ:
1. Security Headers Middleware (OWASP Standard): Chống XSS, Clickjacking, MIME Sniffing, Frame Injection.
2. In-Memory IP Rate Limiter (Token Bucket): Giới hạn tần suất tải tệp & ngăn chặn tấn công DoS / Brute-force.
3. Sentinel IP Auto-Ban System: Phong tỏa tạm thời IP khi có hành vi soi mã nguồn trái phép (không khóa nhầm proxy nội bộ).
4. Anti-Scraping & Origin Validation: Ngăn chặn sao chép mã nguồn, công cụ dò quét tự động và lạm dụng API xuyên trang.
"""

import hmac
import html as html_lib
import ipaddress
import json
import os
import re
import time
from typing import Dict, List, Tuple, Any, Optional
from urllib.parse import urlparse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response, JSONResponse, HTMLResponse

_IP_RE = re.compile(r"^[0-9a-fA-F:.]{3,45}$")
_CGNAT_NET = ipaddress.ip_network("100.64.0.0/10")
_SCANNER_UA_RE = re.compile(
    r"(sqlmap|nikto|wpscan|nuclei|dirbuster|gobuster|masscan|httrack|scrapy|wget)",
    re.IGNORECASE,
)


def is_valid_ip(ip: str) -> bool:
    if not ip or not _IP_RE.match(ip):
        return False
    try:
        ipaddress.ip_address(ip)
        return True
    except ValueError:
        return False


def is_private_or_loopback(ip: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip)
        if addr.is_loopback or addr.is_private or addr.is_link_local or addr.is_reserved or addr.is_multicast:
            return True
        if isinstance(addr, ipaddress.IPv4Address) and addr in _CGNAT_NET:
            return True
        return False
    except ValueError:
        return True


def extract_safe_client_ip(request: Request) -> str:
    """Trích xuất địa chỉ IP thực tế của client qua Cloudflare / Render / Reverse Proxy chống giả mạo header."""
    cf_ip = (request.headers.get("CF-Connecting-IP") or "").strip()
    if is_valid_ip(cf_ip):
        return cf_ip

    x_forwarded = (request.headers.get("X-Forwarded-For") or "").strip()
    if x_forwarded:
        rightmost = x_forwarded.split(",")[-1].strip()
        if is_valid_ip(rightmost):
            return rightmost

    if request.client and request.client.host:
        host_ip = request.client.host.strip()
        if is_valid_ip(host_ip):
            return host_ip

    return "127.0.0.1"


def _sanitize_reason(reason: Any) -> str:
    raw = str(reason or "SECURITY_VIOLATION")
    cleaned = re.sub(r"[\x00-\x1f<>\"'&]", "", raw).strip()
    return cleaned[:120] or "SECURITY_VIOLATION"


class SentinelIPManager:
    """
    HỆ THỐNG GIÁM SÁT VÀ PHONG TỎA ĐỊA CHỈ IP TẠM THỜI (SYNAPES SENTINEL)
    Khóa tạm thời địa chỉ IP công khai có hành vi soi mã nguồn trái phép.
    """

    _instance = None

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super(SentinelIPManager, cls).__new__(cls)
            cls._instance._init_storage()
        return cls._instance

    def _init_storage(self):
        self._blocked_ips: Dict[str, Dict[str, Any]] = {}
        storage_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "storage")
        os.makedirs(storage_dir, exist_ok=True)
        self._db_path = os.path.join(storage_dir, "blocked_ips.json")
        self._load_from_disk()

    def _load_from_disk(self):
        try:
            if os.path.exists(self._db_path):
                with open(self._db_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        self._blocked_ips = data
        except Exception:
            self._blocked_ips = {}

    def _save_to_disk(self):
        try:
            with open(self._db_path, "w", encoding="utf-8") as f:
                json.dump(self._blocked_ips, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def is_blocked(self, ip: str) -> Tuple[bool, Optional[Dict[str, Any]]]:
        if is_private_or_loopback(ip):
            return False, None
        record = self._blocked_ips.get(ip)
        if record:
            expires_at = record.get("expires_at", 0)
            now = time.time()
            if expires_at == 0 or now < expires_at:
                return True, record
            del self._blocked_ips[ip]
            self._save_to_disk()
        return False, None

    def block_ip(self, ip: str, reason: str = "DEVTOOLS_INSPECTION_ATTEMPT", duration_seconds: int = 900) -> Dict[str, Any]:
        if not is_valid_ip(ip) or is_private_or_loopback(ip):
            return {"status": "IGNORED", "reason": "INTERNAL_OR_INVALID_IP"}
        now = time.time()
        safe_reason = _sanitize_reason(reason)
        record = {
            "ip": ip,
            "blocked_at": now,
            "blocked_at_str": time.strftime("%Y-%m-%d %H:%M:%S UTC+7", time.gmtime(now + 7 * 3600)),
            "reason": safe_reason,
            "expires_at": now + duration_seconds if duration_seconds > 0 else 0,
            "expires_at_str": (
                time.strftime("%Y-%m-%d %H:%M:%S UTC+7", time.gmtime(now + duration_seconds + 7 * 3600))
                if duration_seconds > 0
                else "Vĩnh viễn"
            ),
        }
        self._blocked_ips[ip] = record
        self._save_to_disk()
        return record

    def unblock_ip(self, ip: str) -> bool:
        if ip in self._blocked_ips:
            del self._blocked_ips[ip]
            self._save_to_disk()
            return True
        return False


sentinel_ip_manager = SentinelIPManager()


def render_ip_blocked_html(client_ip: str, record: Optional[Dict[str, Any]]) -> str:
    safe_ip = html_lib.escape(str(client_ip or ""))
    blocked_time = html_lib.escape(str((record or {}).get("blocked_at_str", "Vừa xong")))
    reason = html_lib.escape(str((record or {}).get("reason", "Cố tình mở công cụ nhà phát triển / Soi mã nguồn trái phép")))
    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>403 FORBIDDEN - TRUY CẬP ĐÃ BỊ PHONG TỎA | SYNAPES SENTINEL</title>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      background: #090d16;
      color: #e2e8f0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      min-height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 16px;
    }}
    .card {{
      max-width: 540px;
      width: 100%;
      background: #111827;
      border: 1px solid rgba(239, 68, 68, 0.4);
      border-radius: 18px;
      padding: 32px 28px;
      text-align: center;
      box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.7), 0 0 30px rgba(239, 68, 68, 0.15);
    }}
    .badge {{
      display: inline-block;
      font-size: 11px;
      font-weight: 700;
      letter-spacing: 1px;
      text-transform: uppercase;
      background: rgba(239, 68, 68, 0.15);
      color: #f87171;
      border: 1px solid rgba(239, 68, 68, 0.3);
      padding: 4px 12px;
      border-radius: 9999px;
      margin-bottom: 16px;
    }}
    .icon {{ font-size: 52px; line-height: 1; margin-bottom: 16px; }}
    h1 {{
      font-size: 22px;
      font-weight: 800;
      color: #ffffff;
      text-transform: uppercase;
      letter-spacing: 0.5px;
      margin-bottom: 8px;
    }}
    p.desc {{ font-size: 13.5px; color: #94a3b8; line-height: 1.6; margin-bottom: 22px; }}
    .log-box {{
      background: #0a0f1d;
      border: 1px solid #1e293b;
      border-radius: 12px;
      padding: 16px;
      text-align: left;
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 12px;
      line-height: 1.7;
      color: #cbd5e1;
      margin-bottom: 22px;
    }}
    .log-row {{
      display: flex;
      justify-content: space-between;
      border-bottom: 1px dashed #1e293b;
      padding: 6px 0;
      gap: 12px;
    }}
    .log-row:last-child {{ border-bottom: none; }}
    .log-label {{ color: #64748b; shrink: 0; }}
    .log-val {{ color: #f87171; font-weight: 600; text-align: right; word-break: break-word; }}
    .log-val-ip {{ color: #fbbf24; font-weight: 700; }}
    .admin-note {{ font-size: 11.5px; color: #64748b; line-height: 1.5; }}
    .admin-form {{ margin-top: 18px; display: flex; gap: 8px; justify-content: center; }}
    .admin-input {{
      background: #0f172a;
      border: 1px solid #334155;
      color: #fff;
      padding: 8px 12px;
      border-radius: 8px;
      font-size: 12px;
      outline: none;
      width: 200px;
    }}
    .admin-btn {{
      background: #ef4444;
      color: #fff;
      border: none;
      padding: 8px 16px;
      border-radius: 8px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
    }}
  </style>
</head>
<body>
  <div class="card">
    <div class="icon">🛡️</div>
    <div class="badge">HỆ THỐNG PHÒNG VỆ SYNAPES SENTINEL</div>
    <h1>TRUY CẬP ĐÃ BỊ PHONG TỎA TẠM THỜI</h1>
    <p class="desc">
      Hệ thống phát hiện hành vi cố tình mở công cụ nhà phát triển (DevTools), soi mã nguồn hoặc can thiệp dữ liệu trái phép. Nhằm bảo vệ bản quyền công nghệ, địa chỉ IP của bạn đã được cách ly tạm thời (15 phút).
    </p>

    <div class="log-box">
      <div class="log-row">
        <span class="log-label">Địa chỉ IP:</span>
        <span class="log-val-ip">{safe_ip}</span>
      </div>
      <div class="log-row">
        <span class="log-label">Lý do ghi nhận:</span>
        <span class="log-val">{reason}</span>
      </div>
      <div class="log-row">
        <span class="log-label">Thời điểm ghi nhận:</span>
        <span>{blocked_time}</span>
      </div>
      <div class="log-row">
        <span class="log-label">Tình trạng xử lý:</span>
        <span class="log-val">CÁCH LY TẠM THỜI 15 PHÚT</span>
      </div>
    </div>

    <p class="admin-note">
      Nếu bạn là Quản trị viên, nhập khóa xác thực (gửi qua Header bảo mật, không lộ qua URL):
    </p>

    <form class="admin-form" id="unlock-form">
      <input type="password" id="unlock-key-input" class="admin-input" placeholder="Nhập Admin Key..." required />
      <button type="submit" class="admin-btn">Mở khóa IP</button>
    </form>
  </div>
  <script>
    document.getElementById('unlock-form').addEventListener('submit', function(e) {{
      e.preventDefault();
      var k = document.getElementById('unlock-key-input').value;
      fetch('/api/v1/security/unblock', {{
        method: 'POST',
        headers: {{ 'X-Admin-Key': k }}
      }}).then(function(r) {{
        if (r.ok) window.location.replace('/');
        else alert('Khóa quản trị không hợp lệ.');
      }}).catch(function() {{ alert('Không thể kết nối máy chủ.'); }});
    }});
  </script>
</body>
</html>"""


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Gắn các tiêu đề an ninh HTTP chuẩn OWASP và tối ưu cache tài nguyên tĩnh."""

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        path = request.url.path

        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), camera=(), microphone=(), payment=()"
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains; preload"

        response.headers["Server"] = "SYNAPES-Edge"
        if "X-Powered-By" in response.headers:
            del response.headers["X-Powered-By"]

        csp_directives = [
            "default-src 'self' data: blob:",
            "script-src 'self' 'unsafe-inline' data: blob: https://cdn.jsdelivr.net",
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdn.jsdelivr.net",
            "font-src 'self' data: https://fonts.gstatic.com https://cdn.jsdelivr.net",
            "img-src 'self' data: blob:",
            "media-src 'self' blob: data:",
            "frame-src 'self' blob:",
            "child-src 'self' blob:",
            "worker-src 'self' blob: https://cdn.jsdelivr.net",
            "connect-src 'self' https://cdn.jsdelivr.net",
            "object-src 'self' blob:",
            "frame-ancestors 'self'",
            "base-uri 'self'",
            "form-action 'self'",
        ]
        response.headers["Content-Security-Policy"] = "; ".join(csp_directives)

        if path.startswith("/static/media/") or path.startswith("/static/img/") or path.startswith("/static/css/"):
            response.headers["Cache-Control"] = "public, max-age=86400"
        else:
            response.headers["X-SourceMap"] = "none"
            response.headers["SourceMap"] = "none"
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            response.headers["Pragma"] = "no-cache"
            response.headers["X-Robots-Tag"] = "noindex, noarchive"

        return response


class IPFirewallMiddleware(BaseHTTPMiddleware):
    """
    Tường lửa giới hạn tần suất truy cập theo địa chỉ IP, chống cào dữ liệu & kiểm soát Origin:
    - Khóa tạm thời IP công khai vi phạm an ninh DevTools (tự động bỏ qua IP proxy nội bộ).
    - Chặn bot/scanner tự động (httrack, scrapy, sqlmap, nikto, wget, curl tải HTML/JS).
    - Kiểm soát Origin cho API POST /api/v1/scan/* để chống sao chép API trái phép.
    - Rate limit tải tệp (8/phút) và API chung (90/phút).
    """

    def __init__(self, app):
        super().__init__(app)
        self.request_history: Dict[str, List[Tuple[float, str]]] = {}
        self.last_cleanup = time.time()
        self.UPLOAD_LIMIT = 8
        self.API_LIMIT = 90
        self.WINDOW_SECONDS = 60

    def _get_client_ip(self, request: Request) -> str:
        return extract_safe_client_ip(request)

    def _cleanup_old_records(self, now: float):
        if now - self.last_cleanup < 120:
            return
        self.last_cleanup = now
        expired_cutoff = now - (self.WINDOW_SECONDS * 2)

        stale_ips = []
        for ip, logs in self.request_history.items():
            valid_logs = [entry for entry in logs if entry[0] > expired_cutoff]
            if valid_logs:
                self.request_history[ip] = valid_logs
            else:
                stale_ips.append(ip)

        for ip in stale_ips:
            del self.request_history[ip]

    def _is_origin_allowed(self, origin: str, request: Request) -> bool:
        from app.core.config import settings as _settings

        clean_origin = origin.strip().rstrip("/")
        parsed_origin = urlparse(clean_origin)
        if not parsed_origin.scheme or not parsed_origin.netloc:
            return False

        req_host = (request.headers.get("host") or "").strip().lower()
        if req_host and parsed_origin.netloc.lower() == req_host:
            return True

        allowed = [o.strip().rstrip("/").lower() for o in _settings.ALLOWED_ORIGINS.split(",") if o.strip()]
        return clean_origin.lower() in allowed

    async def dispatch(self, request: Request, call_next) -> Response:
        now = time.time()
        client_ip = self._get_client_ip(request)
        path = request.url.path
        ua = request.headers.get("user-agent") or ""

        # Cho phép Render / Reverse Proxy healthcheck luôn thông suốt
        if path in ("/health", "/healthz"):
            return await call_next(request)

        # Chặn công cụ cào dữ liệu & dò quét lỗ hổng tự động
        if _SCANNER_UA_RE.search(ua):
            return JSONResponse({"detail": "Truy cập bị từ chối bởi tường lửa."}, status_code=403)
        if "curl" in ua.lower() and (path in ("/", "/verify") or path.startswith("/static/js/")):
            return JSONResponse({"detail": "Truy cập tự động vào giao diện bị hạn chế."}, status_code=403)

        # Endpoint báo cáo vi phạm DevTools (chỉ POST, dùng IP thực, không bao giờ khóa IP nội bộ)
        if path == "/api/v1/security/report-violation":
            if request.method != "POST":
                return JSONResponse({"status": "METHOD_NOT_ALLOWED"}, status_code=405)
            reason = "Cố tình mở công cụ nhà phát triển (DevTools) / Soi mã nguồn"
            try:
                body = await request.body()
                if body and len(body) <= 4096:
                    data = json.loads(body.decode("utf-8"))
                    if isinstance(data, dict) and data.get("reason"):
                        reason = _sanitize_reason(data.get("reason"))
            except Exception:
                pass
            record = sentinel_ip_manager.block_ip(client_ip, reason=reason, duration_seconds=900)
            return JSONResponse({"status": record.get("status", "BLOCKED"), "ip": client_ip})

        # Endpoint mở khóa qua POST + Header X-Admin-Key (không nhận key qua URL)
        if path == "/api/v1/security/unblock":
            if request.method != "POST":
                return JSONResponse({"status": "METHOD_NOT_ALLOWED"}, status_code=405)
            from app.core.config import settings as _settings
            _admin_key = (_settings.SYNAPES_ADMIN_KEY or "").strip()
            api_key = request.headers.get("X-Admin-Key") or ""
            if _admin_key and api_key and hmac.compare_digest(api_key, _admin_key):
                target_ip = client_ip
                try:
                    body = await request.body()
                    if body and len(body) <= 1024:
                        payload = json.loads(body.decode("utf-8"))
                        if isinstance(payload, dict) and is_valid_ip(str(payload.get("ip", ""))):
                            target_ip = str(payload["ip"]).strip()
                except Exception:
                    pass
                sentinel_ip_manager.unblock_ip(target_ip)
                return JSONResponse({"status": "UNBLOCKED", "ip": target_ip})
            return JSONResponse({"status": "FORBIDDEN", "detail": "Admin key không hợp lệ hoặc chưa cấu hình."}, status_code=403)

        # Kiểm soát phong tỏa IP tạm thời
        is_blocked, block_record = sentinel_ip_manager.is_blocked(client_ip)
        if is_blocked:
            if path.startswith("/api/"):
                return JSONResponse(
                    status_code=403,
                    content={
                        "detail": "Địa chỉ IP tạm thời bị hạn chế do hành vi soi mã nguồn trái phép.",
                        "status": "FORBIDDEN",
                    },
                )
            return HTMLResponse(
                status_code=403,
                content=render_ip_blocked_html(client_ip, block_record),
            )

        # Kiểm tra Origin cho các endpoint thay đổi trạng thái / phân tích tài liệu
        if request.method in ("POST", "DELETE") and (
            path.startswith("/api/v1/scan/")
            or path.startswith("/api/v1/rebuttal")
            or path.startswith("/api/v1/report/")
        ):
            origin = request.headers.get("origin")
            if origin and not self._is_origin_allowed(origin, request):
                return JSONResponse(
                    status_code=403,
                    content={"detail": "Nguồn gốc yêu cầu (Origin) không được phép truy cập API."},
                )

        self._cleanup_old_records(now)

        if path.startswith("/static") or path == "/favicon.ico":
            return await call_next(request)

        ip_history = self.request_history.setdefault(client_ip, [])
        window_start = now - self.WINDOW_SECONDS
        recent_requests = [entry for entry in ip_history if entry[0] > window_start]
        self.request_history[client_ip] = recent_requests

        if "/scan/upload" in path or "/scan/async" in path:
            upload_count = sum(1 for entry in recent_requests if "/scan/upload" in entry[1] or "/scan/async" in entry[1])
            if upload_count >= self.UPLOAD_LIMIT:
                return JSONResponse(
                    status_code=429,
                    content={
                        "detail": f"Tường lửa an ninh: Tần suất tải tệp vượt quá ngưỡng an toàn ({self.UPLOAD_LIMIT} tệp/phút). Vui lòng đợi 60 giây.",
                        "error_code": "RATE_LIMIT_EXCEEDED",
                    },
                    headers={"Retry-After": "60"},
                )

        if path.startswith("/api/") and "/scan/status/" not in path and "/scan/stream/" not in path:
            if len(recent_requests) >= self.API_LIMIT:
                return JSONResponse(
                    status_code=429,
                    content={
                        "detail": "Tường lửa an ninh: Tần suất truy vấn API vượt quá giới hạn cho phép.",
                        "error_code": "RATE_LIMIT_EXCEEDED",
                    },
                    headers={"Retry-After": "60"},
                )

        self.request_history[client_ip].append((now, path))
        return await call_next(request)
