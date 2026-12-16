import os
import re
import threading
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.core.config import settings
from app.core.security_middleware import SecurityHeadersMiddleware, IPFirewallMiddleware
from app.api.v1.endpoints import scan

enable_swagger = os.getenv("ENABLE_SWAGGER", "false").lower() == "true"

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json" if enable_swagger else None,
    docs_url="/docs" if enable_swagger else None,
    redoc_url="/redoc" if enable_swagger else None,
    description="Hệ thống phân tích và phát hiện Đạo văn & Văn bản AI (Binoculars + MinHash LSH)",
)

# 1. Tường lửa An ninh Đa tầng
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(IPFirewallMiddleware)

# 2. Kiểm soát nguồn gốc CORS chặt chẽ
_allowed_origins = [o.strip() for o in settings.ALLOWED_ORIGINS.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Accept", "X-Requested-With", "X-Admin-Key"],
    expose_headers=["Content-Disposition"],
)

# 3. Tài nguyên tĩnh
static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

app.include_router(scan.router, prefix=f"{settings.API_V1_STR}", tags=["Scan"])


def _get_clean_html(template_filename: str) -> str:
    path = os.path.join(os.path.dirname(__file__), "templates", template_filename)
    if not os.path.exists(path):
        return ""
    with open(path, "r", encoding="utf-8") as f:
        html = f.read()
    # Loại bỏ HTML comments để chống lộ cấu trúc nội bộ
    html = re.sub(r"<!--(?!\s*\[if).*?-->", "", html, flags=re.DOTALL)
    html = re.sub(r"\n\s*\n", "\n", html)
    return html


@app.get("/", response_class=HTMLResponse)
@app.head("/")
def serve_home_ui():
    html = _get_clean_html("index.html")
    if html:
        return HTMLResponse(content=html, media_type="text/html; charset=utf-8")
    return HTMLResponse(
        content="<h1>Hệ thống Kiểm định Đạo văn &amp; Văn bản AI đang hoạt động.</h1>",
        media_type="text/html; charset=utf-8",
    )


@app.get("/verify", response_class=HTMLResponse)
@app.head("/verify")
def serve_verify_ui():
    html = _get_clean_html("verify.html")
    if html:
        return HTMLResponse(content=html, media_type="text/html; charset=utf-8")
    return HTMLResponse(
        content="<h1>Cổng Xác thực Biên bản SYNAPES AUDIT</h1>",
        media_type="text/html; charset=utf-8",
    )


@app.on_event("startup")
def run_startup_self_test():
    """Chạy bộ kiểm chuẩn hồi quy trên luồng nền không gây nghẽn cổng khởi động."""
    def _run_in_background():
        try:
            from app.engines.regression_harness import ForensicRegressionHarness
            harness = ForensicRegressionHarness()
            report = harness.run_all_benchmarks()
            print(f"[SYNAPES AUDIT] Regression Gate: {report['passed_tests']}/{report['total_tests']} tests passed.")
        except Exception:
            print("[SYNAPES AUDIT] Startup regression check failed.")

    threading.Thread(target=_run_in_background, daemon=True).start()


@app.get("/health")
@app.get("/healthz")
@app.head("/health")
@app.head("/healthz")
def health_check():
    return {"status": "ok", "version": "4.2"}


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=port,
        proxy_headers=True,
        forwarded_allow_ips="*",
        server_header=False,
    )
