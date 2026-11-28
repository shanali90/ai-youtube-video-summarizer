"""Pydantic v2 request and response schemas."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field, field_validator, model_validator


class SummarizeRequest(BaseModel):
    """Request body for POST /api/summarize."""

    url: str | None = Field(default=None, max_length=500)
    style: Literal["short", "detailed", "bullet_points"] = "short"
    language: str = Field(default="English", min_length=2, max_length=40)
    manual_transcript: str | None = Field(default=None, max_length=250000)

    @field_validator("url", "manual_transcript")
    @classmethod
    def _normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("language")
    @classmethod
    def _strip_language(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Language cannot be empty or whitespace.")
        return cleaned

    @model_validator(mode="after")
    def _require_url_or_manual_transcript(self) -> "SummarizeRequest":
        if not self.url and not self.manual_transcript:
            raise ValueError("Please provide a YouTube URL or paste transcript text.")
        return self


class TimestampItem(BaseModel):
    """Single clickable timestamp extracted from the transcript."""

    time: str
    seconds: int = Field(..., ge=0)
    label: str


class SummaryResponse(BaseModel):
    """Full summary representation returned by summarize and detail endpoints."""

    id: int
    video_id: str
    youtube_url: str
    title: str
    thumbnail_url: str
    style: Literal["short", "detailed", "bullet_points"]
    language: str
    short_summary: str
    key_points: list[str]
    main_takeaways: list[str]
    timestamps: list[TimestampItem]
    created_at: str


class SummaryListItem(BaseModel):
    """Compact summary card representation returned by GET /api/history."""

    id: int
    video_id: str
    youtube_url: str
    title: str
    thumbnail_url: str
    style: Literal["short", "detailed", "bullet_points"]
    language: str
    short_summary: str
    created_at: str


class AskRequest(BaseModel):
    """Request body for POST /api/summaries/{id}/ask."""

    question: str = Field(..., min_length=2, max_length=1000)

    @field_validator("question")
    @classmethod
    def _validate_question(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Question must be at least 2 non-whitespace characters.")
        return cleaned


class ChatMessageResponse(BaseModel):
    """Single chat message entry."""

    id: int
    summary_id: int
    role: Literal["user", "assistant"]
    content: str
    created_at: str


class AskResponse(BaseModel):
    """Paired user question and assistant reply returned by /ask."""

    user_message: ChatMessageResponse
    assistant_message: ChatMessageResponse


class ErrorResponse(BaseModel):
    """Standardized API error payload."""

    error_code: str
    message: str
