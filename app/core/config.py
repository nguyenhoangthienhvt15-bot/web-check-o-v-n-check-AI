import os
import secrets
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

_RUNTIME_HMAC_FALLBACK = secrets.token_hex(32)


def _compute_allowed_origins() -> List[str]:
    origins: List[str] = []
    raw_origins = os.getenv("ALLOWED_ORIGINS", "")
    for item in raw_origins.split(","):
        cleaned = item.strip().rstrip("/")
        if cleaned and cleaned not in origins:
            origins.append(cleaned)

    for env_key in ("RENDER_EXTERNAL_URL", "RENDER_EXTERNAL_HOSTNAME", "RAILWAY_PUBLIC_DOMAIN"):
        host_val = os.getenv(env_key, "").strip().rstrip("/")
        if host_val:
            host_origin = f"https://{host_val}" if not host_val.startswith("http") else host_val
            if host_origin not in origins:
                origins.append(host_origin)

    is_prod = os.getenv("ENV", "").strip().lower() == "production" or os.getenv("RENDER", "").strip().lower() == "true"
    if not is_prod:
        for dev_origin in ("http://localhost:8000", "http://127.0.0.1:8000"):
            if dev_origin not in origins:
                origins.append(dev_origin)

    return origins


class Settings(BaseSettings):
    PROJECT_NAME: str = "SYNAPES AUDIT v4.0 - Academic Integrity & Plagiarism Checker"
    API_V1_STR: str = "/api/v1"
    ENV: str = os.getenv("ENV", "production" if os.getenv("RENDER", "").strip().lower() == "true" else "development").strip().lower()

    # Security secrets (configure via Render / Host Environment Variables)
    SYNAPES_HMAC_SECRET: str = os.getenv("SYNAPES_HMAC_SECRET", _RUNTIME_HMAC_FALLBACK)
    SYNAPES_ADMIN_KEY: str = os.getenv("SYNAPES_ADMIN_KEY", "")
    ALLOWED_ORIGINS: str = ",".join(_compute_allowed_origins())

    # Durable SQLite Storage Path
    DB_PATH: str = os.getenv(
        "DB_PATH",
        os.path.join(os.path.dirname(os.path.dirname(__file__)), "storage", "synapes_audit.db"),
    )

    # Live Academic API Integration (OpenAlex, CrossRef, arXiv, Wikipedia)
    ENABLE_LIVE_EXTERNAL_APIS: bool = os.getenv("ENABLE_LIVE_EXTERNAL_APIS", "true").strip().lower() == "true"
    LIVE_API_TIMEOUT_SECONDS: float = 3.2

    # Upload & concurrency bounds (Anti-DoS)
    MAX_UPLOAD_BYTES: int = 20 * 1024 * 1024
    MAX_CONCURRENT_SCANS: int = 4

    # Plagiarism & Stylometry settings
    PLAGIARISM_THRESHOLD: float = 0.4
    MINHASH_NUM_PERM: int = 128
    BINOCULARS_THRESHOLD: float = 0.9015355

    model_config = SettingsConfigDict(case_sensitive=True, extra="ignore")


settings = Settings()
