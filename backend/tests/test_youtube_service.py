"""Unit tests for youtube_service URL parsing, oEmbed metadata, and transcript fetching."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import httpx
import pytest
import requests
from youtube_transcript_api import (
    IpBlocked,
    NoTranscriptFound,
    RequestBlocked,
    TranscriptsDisabled,
    VideoUnavailable,
    VideoUnplayable,
)

from app.exceptions import (
    InvalidYouTubeURLError,
    NoCaptionsError,
    VideoUnavailableError,
    YouTubeNetworkError,
)
from app.services.youtube_service import (
    extract_video_id,
    fetch_transcript,
    fetch_video_metadata,
    normalize_manual_transcript,
)


@pytest.mark.parametrize(
    "url,expected_id",
    [
        ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=42s", "dQw4w9WgXcQ"),
        ("https://youtu.be/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://youtu.be/dQw4w9WgXcQ?si=abc123", "dQw4w9WgXcQ"),
        ("https://www.youtube.com/shorts/abcDEF123_-", "abcDEF123_-"),
        ("https://www.youtube.com/embed/abcDEF123_-", "abcDEF123_-"),
        ("https://www.youtube.com/live/abcDEF123_-?feature=share", "abcDEF123_-"),
        ("https://m.youtube.com/watch?v=abcDEF123_-", "abcDEF123_-"),
    ],
)
def test_extract_video_id_supported_formats(url: str, expected_id: str) -> None:
    assert extract_video_id(url) == expected_id


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "   ",
        "not a url",
        "https://vimeo.com/12345678901",
        "https://www.youtube.com/watch?v=short",
        "https://www.youtube.com/watch?v=toolong123456",
        "https://www.youtube.com/watch",
        "https://youtu.be/",
        "ftp://www.youtube.com/watch?v=dQw4w9WgXcQ",
    ],
)
def test_extract_video_id_invalid_urls(bad_url: str) -> None:
    with pytest.raises(InvalidYouTubeURLError):
        extract_video_id(bad_url)


def test_fetch_video_metadata_success() -> None:
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "title": "Sample YouTube Talk",
        "thumbnail_url": "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
    }

    with patch("app.services.youtube_service.httpx.Client") as mock_client_cls:
        mock_client_cls.return_value.__enter__.return_value.get.return_value = mock_resp
        result = fetch_video_metadata("dQw4w9WgXcQ")

    assert result["title"] == "Sample YouTube Talk"
    assert result["thumbnail_url"] == "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg"


@pytest.mark.parametrize("status_code", [401, 403, 404])
def test_fetch_video_metadata_unavailable(status_code: int) -> None:
    mock_resp = MagicMock()
    mock_resp.status_code = status_code

    with patch("app.services.youtube_service.httpx.Client") as mock_client_cls:
        mock_client_cls.return_value.__enter__.return_value.get.return_value = mock_resp
        with pytest.raises(VideoUnavailableError):
            fetch_video_metadata("dQw4w9WgXcQ")


def test_fetch_video_metadata_timeout_fallback() -> None:
    with patch("app.services.youtube_service.httpx.Client") as mock_client_cls:
        mock_client_cls.return_value.__enter__.return_value.get.side_effect = (
            httpx.ReadTimeout("timed out")
        )
        result = fetch_video_metadata("dQw4w9WgXcQ")

    assert result["title"] == "YouTube Video (dQw4w9WgXcQ)"
    assert result["thumbnail_url"] == "https://img.youtube.com/vi/dQw4w9WgXcQ/hqdefault.jpg"


def _make_mock_transcript(raw_items: list[dict]) -> MagicMock:
    fetched = MagicMock()
    fetched.to_raw_data.return_value = raw_items
    transcript = MagicMock()
    transcript.fetch.return_value = fetched
    return transcript


def test_fetch_transcript_prefers_manual_english() -> None:
    raw = [
        {"text": "Hello\nworld", "start": 5.0, "duration": 2.0},
        {"text": "Deep dive", "start": 135.4, "duration": 3.0},
    ]
    manual_transcript = _make_mock_transcript(raw)
    transcript_list = MagicMock()
    transcript_list.find_manually_created_transcript.return_value = manual_transcript

    with patch("app.services.youtube_service.YouTubeTranscriptApi") as mock_api_cls:
        mock_api_cls.return_value.list.return_value = transcript_list
        text, items = fetch_transcript("dQw4w9WgXcQ")

    transcript_list.find_manually_created_transcript.assert_called_once()
    transcript_list.find_generated_transcript.assert_not_called()
    assert "[00:05] Hello world" in text
    assert "[02:15] Deep dive" in text
    assert len(items) == 2
    assert items[1]["start"] == 135.4


def test_fetch_transcript_falls_back_to_generated_and_other_language() -> None:
    raw = [{"text": "Hola mundo", "start": 0.0, "duration": 1.5}]
    other_transcript = _make_mock_transcript(raw)

    transcript_list = MagicMock()
    transcript_list.find_manually_created_transcript.side_effect = NoTranscriptFound(
        "dQw4w9WgXcQ", ["en"], {}
    )
    transcript_list.find_generated_transcript.side_effect = NoTranscriptFound(
        "dQw4w9WgXcQ", ["en"], {}
    )
    transcript_list.__iter__.return_value = iter([other_transcript])

    with patch("app.services.youtube_service.YouTubeTranscriptApi") as mock_api_cls:
        mock_api_cls.return_value.list.return_value = transcript_list
        text, items = fetch_transcript("dQw4w9WgXcQ")

    assert text == "[00:00] Hola mundo"
    assert len(items) == 1


def test_fetch_transcript_no_captions_errors() -> None:
    with patch("app.services.youtube_service.YouTubeTranscriptApi") as mock_api_cls:
        mock_api_cls.return_value.list.side_effect = TranscriptsDisabled("dQw4w9WgXcQ")
        with pytest.raises(NoCaptionsError):
            fetch_transcript("dQw4w9WgXcQ")


@pytest.mark.parametrize(
    "exc_cls",
    [VideoUnavailable, VideoUnplayable],
)
def test_fetch_transcript_unavailable(exc_cls: type[Exception]) -> None:
    with patch("app.services.youtube_service.YouTubeTranscriptApi") as mock_api_cls:
        if exc_cls is VideoUnplayable:
            mock_api_cls.return_value.list.side_effect = exc_cls(
                "dQw4w9WgXcQ", "private", []
            )
        else:
            mock_api_cls.return_value.list.side_effect = exc_cls("dQw4w9WgXcQ")
        with pytest.raises(VideoUnavailableError):
            fetch_transcript("dQw4w9WgXcQ")


@pytest.mark.parametrize("exc_cls", [RequestBlocked, IpBlocked])
def test_fetch_transcript_blocked_raises_network_error(exc_cls: type[Exception]) -> None:
    with patch("app.services.youtube_service.YouTubeTranscriptApi") as mock_api_cls:
        mock_api_cls.return_value.list.side_effect = exc_cls("dQw4w9WgXcQ")
        with pytest.raises(YouTubeNetworkError):
            fetch_transcript("dQw4w9WgXcQ")


def test_fetch_transcript_connect_timeout_raises_clean_error() -> None:
    with patch("app.services.youtube_service.YouTubeTranscriptApi") as mock_api_cls:
        mock_api_cls.return_value.list.side_effect = requests.exceptions.ConnectTimeout(
            "Connection to www.youtube.com timed out"
        )
        with pytest.raises(YouTubeNetworkError, match="timed out or blocked"):
            fetch_transcript("dQw4w9WgXcQ")


def test_normalize_manual_transcript_preserves_and_synthesizes_timestamps() -> None:
    raw = "[01:05] Architecture overview\nPlain line without timestamp"
    text, items = normalize_manual_transcript(raw)
    assert "[01:05] Architecture overview" in text
    assert "[00:05] Plain line without timestamp" in text
    assert len(items) == 2
    assert items[0]["start"] == 65.0
