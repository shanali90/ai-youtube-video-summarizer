"""Route handler for POST /api/summarize implementing the 3-tier automatic pipeline."""

from __future__ import annotations

import logging

from fastapi import APIRouter, status

from app import database
from app.exceptions import NoCaptionsError, YouTubeNetworkError
from app.schemas import SummarizeRequest, SummaryResponse
from app.services import gemini_service, youtube_service

logger = logging.getLogger("uvicorn.error")

router = APIRouter(tags=["Summarize"])


@router.post(
    "/summarize",
    response_model=SummaryResponse,
    status_code=status.HTTP_201_CREATED,
)
def summarize_video(payload: SummarizeRequest) -> SummaryResponse:
    """Summarize via Tier 0 (manual), Tier 1 (transcript), or Tier 2 (Gemini native YouTube URL)."""
    if payload.url:
        video_id = youtube_service.extract_video_id(payload.url)
        metadata = youtube_service.fetch_video_metadata(video_id)
        canonical_url = f"https://www.youtube.com/watch?v={video_id}"
    else:
        video_id = "manual"
        metadata = {
            "title": "Manual Transcript Summary",
            "thumbnail_url": "",
        }
        canonical_url = "https://www.youtube.com"

    # Tier 0: Direct manual transcript fallback
    if payload.manual_transcript:
        transcript_text, transcript_items = youtube_service.normalize_manual_transcript(
            payload.manual_transcript
        )
        summary_data = gemini_service.generate_summary(
            title=metadata["title"],
            transcript_text=transcript_text,
            style=payload.style,
            language=payload.language,
        )
        source_mode = "manual"
        final_title = metadata["title"]
    else:
        # Tier 1: IPv4-forced fast youtube-transcript-api fetch
        try:
            transcript_text, transcript_items = youtube_service.fetch_transcript(
                video_id
            )
            summary_data = gemini_service.generate_summary(
                title=metadata["title"],
                transcript_text=transcript_text,
                style=payload.style,
                language=payload.language,
            )
            source_mode = "transcript"
            final_title = metadata["title"]
        except (YouTubeNetworkError, NoCaptionsError) as tier1_exc:
            # Tier 2: Seamless Gemini native YouTube URL reader
            logger.info(
                "Switching to Tier 2 Gemini native YouTube URL for video_id=%s (%s)",
                video_id,
                type(tier1_exc).__name__,
            )
            summary_data = gemini_service.generate_summary_from_youtube_url(
                video_id=video_id,
                style=payload.style,
                language=payload.language,
                known_title=metadata["title"],
            )
            gemini_title = str(summary_data.get("video_title") or "").strip()
            if metadata["title"].startswith("YouTube Video (") and gemini_title:
                final_title = gemini_title
            else:
                final_title = metadata["title"]

            transcript_text = (
                str(summary_data.get("transcript_notes") or "").strip()
                or summary_data["short_summary"]
            )
            transcript_items = []
            source_mode = "youtube_url"

    stored = database.create_summary(
        {
            "video_id": video_id,
            "youtube_url": canonical_url,
            "title": final_title,
            "thumbnail_url": metadata["thumbnail_url"],
            "style": payload.style,
            "language": payload.language,
            "source_mode": source_mode,
            "transcript_text": transcript_text,
            "transcript": transcript_items,
            "short_summary": summary_data["short_summary"],
            "key_points": summary_data["key_points"],
            "main_takeaways": summary_data["main_takeaways"],
            "timestamps": summary_data["timestamps"],
        }
    )
    return SummaryResponse(**stored)
