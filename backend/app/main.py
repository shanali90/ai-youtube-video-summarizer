"""FastAPI application entrypoint with CORS, startup DB init, and routers."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import init_db
from app.exceptions import register_exception_handlers
from app.routes import chat, export, history, summarize

logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Initialize SQLite tables and log non-sensitive runtime status on startup."""
    init_db()
    logger.info(
        "Startup config -> GEMINI_API_KEY configured: %s | GEMINI_MODEL: %s | DATABASE_PATH: %s",
        settings.is_api_key_configured,
        settings.GEMINI_MODEL,
        settings.DATABASE_PATH,
    )
    yield


app = FastAPI(
    title="AI YouTube Video Summarizer API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_origin_regex=r"https://.*\.(vercel\.app|onrender\.com)",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)


@app.get("/", tags=["Health"])
def root_status() -> dict[str, str]:
    """Root health endpoint for Render health checks and keep-alive pings."""
    return {"service": "AI YouTube Video Summarizer API", "status": "ok"}


@app.get("/api/health", tags=["Health"])
def health_check() -> dict[str, Any]:
    """Health probe reporting service readiness, model, and API key configuration boolean."""
    return {
        "status": "ok",
        "model": settings.GEMINI_MODEL,
        "api_key_configured": settings.is_api_key_configured,
    }


app.include_router(summarize.router, prefix="/api")
app.include_router(history.router, prefix="/api")
app.include_router(chat.router, prefix="/api")
app.include_router(export.router, prefix="/api")
