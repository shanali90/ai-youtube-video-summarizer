"""End-to-end FastAPI API integration tests using TestClient and isolated SQLite DB."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.database import init_db
from app.exceptions import (
    GeminiRateLimitError,
    NoCaptionsError,
    VideoUnavailableError,
    YouTubeNetworkError,
)
from app.main import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    db_file = tmp_path / "test_integration.db"
    monkeypatch.setattr(settings, "DATABASE_PATH", db_file)
    init_db(db_file)
    with TestClient(app) as test_client:
        yield test_client


def test_health_endpoint(client: TestClient) -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["status"] == "ok"
    assert "model" in payload


def test_full_summary_chat_export_delete_lifecycle(client: TestClient) -> None:
    fake_meta = {
        "title": "FastAPI & SQLite Tutorial",
        "thumbnail_url": "https://img.youtube.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
    }
    fake_transcript_text = "[00:00] Intro to FastAPI\n[01:20] Setting up SQLite."
    fake_transcript_items = [
        {"text": "Intro to FastAPI", "start": 0.0, "duration": 3.0},
        {"text": "Setting up SQLite.", "start": 80.0, "duration": 4.0},
    ]
    fake_summary = {
        "short_summary": "This tutorial shows how to wire FastAPI with SQLite cleanly.",
        "key_points": ["FastAPI routing", "SQLite persistence"],
        "main_takeaways": ["Keep architecture modular and clean."],
        "timestamps": [
            {"time": "00:00", "seconds": 0, "label": "Introduction"},
            {"time": "01:20", "seconds": 80, "label": "SQLite Setup"},
        ],
    }

    with patch(
        "app.routes.summarize.youtube_service.fetch_video_metadata",
        return_value=fake_meta,
    ), patch(
        "app.routes.summarize.youtube_service.fetch_transcript",
        return_value=(fake_transcript_text, fake_transcript_items),
    ), patch(
        "app.routes.summarize.gemini_service.generate_summary",
        return_value=fake_summary,
    ):
        create_resp = client.post(
            "/api/summarize",
            json={
                "url": "https://youtu.be/dQw4w9WgXcQ",
                "style": "short",
                "language": "English",
            },
        )

    assert create_resp.status_code == 201
    created = create_resp.json()
    summary_id = created["id"]
    assert created["video_id"] == "dQw4w9WgXcQ"
    assert created["title"] == "FastAPI & SQLite Tutorial"
    assert len(created["timestamps"]) == 2

    # Get single summary
    detail_resp = client.get(f"/api/summaries/{summary_id}")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["short_summary"] == fake_summary["short_summary"]

    # History listing + search filter
    history_resp = client.get("/api/history")
    assert history_resp.status_code == 200
    assert len(history_resp.json()) == 1

    filtered_resp = client.get("/api/history?q=SQLite")
    assert filtered_resp.status_code == 200
    assert len(filtered_resp.json()) == 1

    empty_filter_resp = client.get("/api/history?q=NonExistentTerm")
    assert empty_filter_resp.status_code == 200
    assert empty_filter_resp.json() == []

    # Ask follow-up question & retrieve chat history
    with patch(
        "app.routes.chat.gemini_service.answer_question",
        return_value="SQLite setup begins at [01:20].",
    ):
        ask_resp = client.post(
            f"/api/summaries/{summary_id}/ask",
            json={"question": "When does SQLite setup start?"},
        )
    assert ask_resp.status_code == 200
    ask_data = ask_resp.json()
    assert ask_data["user_message"]["role"] == "user"
    assert ask_data["assistant_message"]["role"] == "assistant"
    assert "01:20" in ask_data["assistant_message"]["content"]

    chat_resp = client.get(f"/api/summaries/{summary_id}/chat")
    assert chat_resp.status_code == 200
    assert len(chat_resp.json()) == 2

    # Export TXT
    txt_resp = client.get(f"/api/summaries/{summary_id}/export?format=txt")
    assert txt_resp.status_code == 200
    assert txt_resp.headers["content-type"].startswith("text/plain")
    assert "attachment;" in txt_resp.headers["content-disposition"]
    assert ".txt" in txt_resp.headers["content-disposition"]
    assert "FastAPI & SQLite Tutorial" in txt_resp.text
    assert "Keep architecture modular and clean." in txt_resp.text

    # Export PDF
    pdf_resp = client.get(f"/api/summaries/{summary_id}/export?format=pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert ".pdf" in pdf_resp.headers["content-disposition"]
    assert pdf_resp.content.startswith(b"%PDF-")

    # Delete summary -> 204, then 404 on subsequent reads
    del_resp = client.delete(f"/api/summaries/{summary_id}")
    assert del_resp.status_code == 204

    assert client.get(f"/api/summaries/{summary_id}").status_code == 404
    assert client.get(f"/api/summaries/{summary_id}/chat").status_code == 404
    assert client.get(f"/api/summaries/{summary_id}/export?format=txt").status_code == 404


def test_error_status_codes(client: TestClient) -> None:
    # 400 Invalid URL
    bad_url_resp = client.post(
        "/api/summarize",
        json={"url": "https://example.com/not-youtube", "style": "short"},
    )
    assert bad_url_resp.status_code == 400
    assert bad_url_resp.json()["error_code"] == "INVALID_YOUTUBE_URL"

    # 422 No captions (when both Tier 1 and Tier 2 cannot access captions)
    with patch(
        "app.routes.summarize.youtube_service.fetch_video_metadata",
        return_value={"title": "No Caps", "thumbnail_url": "https://img.youtube.com/vi/dQw4w9WgXcQ/hqdefault.jpg"},
    ), patch(
        "app.routes.summarize.youtube_service.fetch_transcript",
        side_effect=NoCaptionsError("No captions enabled."),
    ), patch(
        "app.routes.summarize.gemini_service.generate_summary_from_youtube_url",
        side_effect=NoCaptionsError("No captions enabled."),
    ):
        no_cap_resp = client.post(
            "/api/summarize",
            json={"url": "https://youtu.be/dQw4w9WgXcQ"},
        )
    assert no_cap_resp.status_code == 422
    assert no_cap_resp.json()["error_code"] == "NO_CAPTIONS"

    # 404 Video unavailable
    with patch(
        "app.routes.summarize.youtube_service.fetch_video_metadata",
        side_effect=VideoUnavailableError("Video is private."),
    ):
        unavail_resp = client.post(
            "/api/summarize",
            json={"url": "https://youtu.be/dQw4w9WgXcQ"},
        )
    assert unavail_resp.status_code == 404
    assert unavail_resp.json()["error_code"] == "VIDEO_UNAVAILABLE"

    # 429 Gemini rate limit
    with patch(
        "app.routes.summarize.youtube_service.fetch_video_metadata",
        return_value={"title": "Rate Test", "thumbnail_url": "https://img.youtube.com/vi/dQw4w9WgXcQ/hqdefault.jpg"},
    ), patch(
        "app.routes.summarize.youtube_service.fetch_transcript",
        return_value=("[00:00] Hi", [{"text": "Hi", "start": 0.0, "duration": 1.0}]),
    ), patch(
        "app.routes.summarize.gemini_service.generate_summary",
        side_effect=GeminiRateLimitError("Rate limit reached."),
    ):
        rate_resp = client.post(
            "/api/summarize",
            json={"url": "https://youtu.be/dQw4w9WgXcQ"},
        )
    assert rate_resp.status_code == 429
    assert rate_resp.json()["error_code"] == "GEMINI_RATE_LIMIT"


def test_manual_transcript_fallback_bypasses_youtube_scrape(client: TestClient) -> None:
    fake_summary = {
        "short_summary": "Manual transcript summarized successfully.",
        "key_points": ["Bypasses YouTube network block"],
        "main_takeaways": ["Works on Render free tier even if YouTube blocks IPs"],
        "timestamps": [{"time": "00:10", "seconds": 10, "label": "Key detail"}],
    }

    with patch(
        "app.routes.summarize.youtube_service.fetch_transcript"
    ) as mock_fetch, patch(
        "app.routes.summarize.gemini_service.generate_summary",
        return_value=fake_summary,
    ):
        resp = client.post(
            "/api/summarize",
            json={
                "style": "short",
                "language": "English",
                "manual_transcript": "[00:10] Key detail explained cleanly.",
            },
        )

    mock_fetch.assert_not_called()
    assert resp.status_code == 201
    data = resp.json()
    assert data["title"] == "Manual Transcript Summary"
    assert data["short_summary"] == "Manual transcript summarized successfully."


def test_tier1_network_error_seamlessly_falls_back_to_tier2_gemini_url(
    client: TestClient,
) -> None:
    tier2_payload = {
        "video_title": "Gemini Native Video Summary Title",
        "short_summary": "Summarized directly by Gemini from the YouTube URL.",
        "key_points": ["Key 1", "Key 2", "Key 3"],
        "main_takeaways": ["Takeaway 1", "Takeaway 2"],
        "timestamps": [{"time": "00:45", "seconds": 45, "label": "Topic A"}],
        "transcript_notes": "[00:45] Topic A discussed in detail.",
    }

    with patch(
        "app.routes.summarize.youtube_service.fetch_video_metadata",
        return_value={
            "title": "YouTube Video (QNEjh31zRyg)",
            "thumbnail_url": "https://img.youtube.com/vi/QNEjh31zRyg/hqdefault.jpg",
        },
    ), patch(
        "app.routes.summarize.youtube_service.fetch_transcript",
        side_effect=YouTubeNetworkError("Connection timed out"),
    ), patch(
        "app.routes.summarize.gemini_service.generate_summary_from_youtube_url",
        return_value=tier2_payload,
    ) as mock_tier2:
        resp = client.post(
            "/api/summarize",
            json={
                "url": "https://youtu.be/QNEjh31zRyg?si=TjVZVhb7axOI8bMn",
                "style": "short",
                "language": "English",
            },
        )

    mock_tier2.assert_called_once()
    assert resp.status_code == 201
    created = resp.json()
    assert created["video_id"] == "QNEjh31zRyg"
    assert created["title"] == "Gemini Native Video Summary Title"

    with patch(
        "app.routes.chat.gemini_service.answer_question",
        return_value="The main topic is Topic A at [00:45].",
    ) as mock_ask:
        ask_resp = client.post(
            f"/api/summaries/{created['id']}/ask",
            json={"question": "What is the main topic?"},
        )
    assert ask_resp.status_code == 200
    assert mock_ask.call_args.kwargs["source_mode"] == "youtube_url"
    assert mock_ask.call_args.kwargs["video_id"] == "QNEjh31zRyg"

