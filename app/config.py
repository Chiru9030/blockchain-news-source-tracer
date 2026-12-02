"""Typed environment configuration for NewsTrace Provenance Verifier."""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path
from typing import List


_EPHEMERAL_SECRET = secrets.token_urlsafe(32)


def _is_placeholder(val: str) -> bool:
    low = val.strip().lower()
    return not low or low.startswith("your-") or low.startswith("replace-") or "example" in low


def _parse_origins(raw: str) -> List[str]:
    origins = [item.strip().rstrip("/") for item in raw.split(",") if item.strip()]
    return [o for o in origins if o != "*"] or [
        "http://127.0.0.1:8080",
        "http://localhost:8080",
    ]


@dataclass(frozen=True)
class Settings:
    app_name: str = "NewsTrace Provenance Verifier"
    app_version: str = "1.0.0"
    app_env: str = field(default_factory=lambda: os.getenv("APP_ENV", "production").strip() or "production")
    port: int = field(default_factory=lambda: int(os.getenv("PORT", "8080")))
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO").upper())
    data_dir: Path = field(default_factory=lambda: Path(os.getenv("DATA_DIR", "data")).resolve())
    jwt_secret: str = field(
        default_factory=lambda: (
            os.getenv("JWT_SECRET", "").strip()
            if not _is_placeholder(os.getenv("JWT_SECRET", ""))
            else _EPHEMERAL_SECRET
        )
    )
    jwt_ttl_seconds: int = field(default_factory=lambda: int(os.getenv("JWT_TTL_SECONDS", "3600")))
    rate_limit_per_min: int = field(default_factory=lambda: int(os.getenv("RATE_LIMIT_PER_MIN", "120")))
    cors_origins: List[str] = field(
        default_factory=lambda: _parse_origins(
            os.getenv("CORS_ORIGINS", "http://127.0.0.1:8080,http://localhost:8080")
        )
    )
    news_api_key: str = field(
        default_factory=lambda: "" if _is_placeholder(os.getenv("NEWS_API_KEY", "")) else os.getenv("NEWS_API_KEY", "").strip()
    )
    gdelt_enabled: bool = field(default_factory=lambda: os.getenv("GDELT_ENABLED", "true").lower() == "true")
    polygon_rpc_url: str = field(
        default_factory=lambda: (
            "" if _is_placeholder(os.getenv("POLYGON_RPC_URL", "")) else os.getenv("POLYGON_RPC_URL", "").strip()
        )
    )
    contract_address: str = field(
        default_factory=lambda: (
            "" if _is_placeholder(os.getenv("CONTRACT_ADDRESS", "")) else os.getenv("CONTRACT_ADDRESS", "").strip()
        )
    )
    private_key: str = field(
        default_factory=lambda: "" if _is_placeholder(os.getenv("PRIVATE_KEY", "")) else os.getenv("PRIVATE_KEY", "").strip()
    )

    @property
    def sqlite_path(self) -> Path:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        return self.data_dir / "provenance.db"


def get_settings() -> Settings:
    return Settings()
