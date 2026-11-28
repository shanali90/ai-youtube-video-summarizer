"""Route handlers for summary history listing, detail lookup, and deletion."""

from __future__ import annotations

from fastapi import APIRouter, Query, Response, status

from app import database
from app.exceptions import SummaryNotFoundError
from app.schemas import SummaryListItem, SummaryResponse

router = APIRouter(tags=["History"])


@router.get("/history", response_model=list[SummaryListItem])
def get_history(q: str | None = Query(default=None)) -> list[SummaryListItem]:
    """Return saved summaries newest-first, optionally filtered by query text."""
    rows = database.list_summaries(query=q)
    return [SummaryListItem(**row) for row in rows]


@router.get("/summaries/{summary_id}", response_model=SummaryResponse)
def get_summary_detail(summary_id: int) -> SummaryResponse:
    """Retrieve a single saved summary by ID."""
    row = database.get_summary(summary_id)
    if row is None:
        raise SummaryNotFoundError(f"Summary with id {summary_id} was not found.")
    return SummaryResponse(**row)


@router.delete("/summaries/{summary_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_summary_item(summary_id: int) -> Response:
    """Delete a saved summary and its associated chat history."""
    deleted = database.delete_summary(summary_id)
    if not deleted:
        raise SummaryNotFoundError(f"Summary with id {summary_id} was not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
