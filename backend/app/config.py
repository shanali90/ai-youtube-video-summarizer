"""Application configuration loaded safely from backend/.env or environment variables."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
ENV_FILE = BACKEND_DIR / ".env"

if ENV_FILE.exists():
    load_dotenv(dotenv_path=ENV_FILE, override=False)

PLACEHOLDER_API_KEYS = {
    "",
    "your_free_google_ai_studio_key",
    "YOUR_FREE_GEMINI_API_KEY_HERE",
}

DEFAULT_FALLBACK_MODELS = "gemini-3.8-flash,gemini-3.6-flash,gemini-2.5-flash,gemini-2.0-flash"


def _resolve_sqlite_path(database_url: str) -> Path:
    """Resolve a SQLite DATABASE_URL into an absolute filesystem Path."""
    raw = database_url.strip()
    if raw.startswith("sqlite:///"):
        rel_or_abs = raw[len("sqlite:///"):]
    elif raw.startswith("sqlite://"):
        rel_or_abs = raw[len("sqlite://"):]
    else:
        rel_or_abs = raw

    candidate = Path(rel_or_abs)
    if candidate.is_absolute():
        return candidate
    return (BACKEND_DIR / candidate).resolve()


def _parse_csv(raw_value: str) -> list[str]:
    return [item.strip() for item in raw_value.split(",") if item.strip()]


class Settings:
    """Runtime settings container sourced from backend/.env and process environment."""

    def __init__(self) -> None:
        self.GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
        self.GEMINI_MODEL: str = (
            os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
            or "gemini-3.5-flash-lite"
        )
        fallback_raw = os.getenv("GEMINI_FALLBACK_MODELS", DEFAULT_FALLBACK_MODELS)
        self.GEMINI_FALLBACK_MODELS: list[str] = _parse_csv(fallback_raw)
        self.DATABASE_URL: str = (
            os.getenv("DATABASE_URL", "sqlite:///./summarizer.db").strip()
            or "sqlite:///./summarizer.db"
        )
        self.DATABASE_PATH: Path = _resolve_sqlite_path(self.DATABASE_URL)
        self.FRONTEND_ORIGIN: str = (
            os.getenv("FRONTEND_ORIGIN", "http://localhost:5173").strip()
            or "http://localhost:5173"
        )
        self.FRONTEND_ORIGINS: list[str] = _parse_csv(
            os.getenv("FRONTEND_ORIGINS", "")
        )

    @property
    def is_api_key_configured(self) -> bool:
        """Return True only when a non-placeholder GEMINI_API_KEY is present."""
        return self.GEMINI_API_KEY not in PLACEHOLDER_API_KEYS

    @property
    def allowed_origins(self) -> list[str]:
        """Deduplicated CORS origins including FRONTEND_ORIGINS, FRONTEND_ORIGIN, and Vite defaults."""
        candidates = [
            *self.FRONTEND_ORIGINS,
            self.FRONTEND_ORIGIN,
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
        seen: set[str] = set()
        result: list[str] = []
        for origin in candidates:
            cleaned = origin.strip().rstrip("/")
            if cleaned and cleaned not in seen:
                seen.add(cleaned)
                result.append(cleaned)
        return result


settings = Settings()
