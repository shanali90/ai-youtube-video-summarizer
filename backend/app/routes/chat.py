"""Route handlers for follow-up Q&A chat history and questions."""

from __future__ import annotations

from fastapi import APIRouter

from app import database
from app.exceptions import SummaryNotFoundError
from app.schemas import AskRequest, AskResponse, ChatMessageResponse
from app.services import gemini_service

router = APIRouter(tags=["Chat"])


@router.get("/summaries/{summary_id}/chat", response_model=list[ChatMessageResponse])
def list_summary_chat(summary_id: int) -> list[ChatMessageResponse]:
    """Return ordered Q&A chat history for a saved summary."""
    summary = database.get_summary(summary_id)
    if summary is None:
        raise SummaryNotFoundError(f"Summary with id {summary_id} was not found.")
    messages = database.get_chat_messages(summary_id)
    return [ChatMessageResponse(**msg) for msg in messages]


@router.post("/summaries/{summary_id}/ask", response_model=AskResponse)
def ask_summary_question(summary_id: int, payload: AskRequest) -> AskResponse:
    """Answer a follow-up question grounded in the saved video or transcript notes."""
    summary = database.get_summary(summary_id)
    if summary is None:
        raise SummaryNotFoundError(f"Summary with id {summary_id} was not found.")

    history = database.get_chat_messages(summary_id)
    answer_text = gemini_service.answer_question(
        title=summary["title"],
        transcript_text=summary["transcript_text"],
        chat_history=history,
        question=payload.question,
        language=summary["language"],
        video_id=summary["video_id"],
        source_mode=summary.get("source_mode", "transcript"),
    )

    user_msg = database.add_chat_message(summary_id, "user", payload.question)
    assistant_msg = database.add_chat_message(summary_id, "assistant", answer_text)

    return AskResponse(
        user_message=ChatMessageResponse(**user_msg),
        assistant_message=ChatMessageResponse(**assistant_msg),
    )
