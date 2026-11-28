"""Route handler for downloading summaries as .txt or .pdf."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Query, Response

from app import database
from app.exceptions import SummaryNotFoundError
from app.services.export_service import (
    build_pdf_export,
    build_txt_export,
    safe_export_slug,
)

router = APIRouter(tags=["Export"])


@router.get("/summaries/{summary_id}/export")
def export_summary(
    summary_id: int,
    format: Literal["txt", "pdf"] = Query(default="txt"),
) -> Response:
    """Export a saved summary as plain text (.txt) or monochrome PDF (.pdf)."""
    summary = database.get_summary(summary_id)
    if summary is None:
        raise SummaryNotFoundError(f"Summary with id {summary_id} was not found.")

    slug = safe_export_slug(summary["title"], summary["video_id"])
    if format == "pdf":
        content = build_pdf_export(summary)
        media_type = "application/pdf"
        filename = f"{slug}.pdf"
    else:
        content = build_txt_export(summary)
        media_type = "text/plain; charset=utf-8"
        filename = f"{slug}.txt"

    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )
