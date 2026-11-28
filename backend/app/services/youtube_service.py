"""YouTube URL validation, oEmbed metadata lookup, and IPv4-forced transcript fetching."""

from __future__ import annotations

import logging
import re
from typing import Any
from urllib.parse import parse_qs, urlparse

import httpx
import requests
from requests.adapters import HTTPAdapter
from youtube_transcript_api import (
    AgeRestricted,
    InvalidVideoId,
    IpBlocked,
    NoTranscriptFound,
    PoTokenRequired,
    RequestBlocked,
    TranscriptsDisabled,
    VideoUnavailable,
    VideoUnplayable,
    YouTubeRequestFailed,
    YouTubeTranscriptApi,
    YouTubeTranscriptApiException,
)

from app.exceptions import (
    InvalidYouTubeURLError,
    NoCaptionsError,
    VideoUnavailableError,
    YouTubeNetworkError,
)

logger = logging.getLogger("uvicorn.error")

_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtube-nocookie.com",
    "www.youtube-nocookie.com",
}


class _IPv4HTTPAdapter(HTTPAdapter):
    """Force IPv4 (AF_INET) on requests connections so broken IPv6 routes do not stall."""

    def init_poolmanager(
        self, connections: int, maxsize: int, block: bool = False, **pool_kwargs: Any
    ) -> Any:
        pool_kwargs["source_address"] = ("0.0.0.0", 0)
        return super().init_poolmanager(
            connections, maxsize, block=block, **pool_kwargs
        )


class _BoundedTimeoutSession(requests.Session):
    """Requests session enforcing IPv4 routing and strict connect/read timeouts."""

    def __init__(self, timeout: tuple[float, float] = (4.0, 8.0)) -> None:
        super().__init__()
        self._default_timeout = timeout
        adapter = _IPv4HTTPAdapter()
        self.mount("https://", adapter)
        self.mount("http://", adapter)

    def request(self, method: str, url: str, **kwargs: Any) -> requests.Response:
        kwargs.setdefault("timeout", self._default_timeout)
        return super().request(method, url, **kwargs)


def extract_video_id(url: str) -> str:
    """Validate a YouTube URL (watch, youtu.be, shorts, embed, live) and return the 11-char ID."""
    if not url or not isinstance(url, str):
        raise InvalidYouTubeURLError("Please provide a valid YouTube video URL.")

    raw = url.strip()
    if not raw:
        raise InvalidYouTubeURLError("Please provide a valid YouTube video URL.")

    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", raw):
        if raw.startswith(("www.youtube.", "youtube.", "m.youtube.", "youtu.be/")):
            raw = f"https://{raw}"
        else:
            raise InvalidYouTubeURLError(
                "Invalid YouTube URL. Supported formats: watch?v=, youtu.be/, shorts/, embed/, or live/."
            )

    parsed = urlparse(raw)
    if parsed.scheme not in {"http", "https"}:
        raise InvalidYouTubeURLError(
            "Invalid URL scheme. Please enter an http(s) YouTube URL."
        )

    host = parsed.netloc.lower().split(":")[0]
    path_parts = [part for part in parsed.path.split("/") if part]
    candidate: str | None = None

    if host == "youtu.be":
        if path_parts:
            candidate = path_parts[0]
    elif host in _YOUTUBE_HOSTS:
        if parsed.path == "/watch" or (path_parts and path_parts[0] == "watch"):
            query = parse_qs(parsed.query)
            candidate = query.get("v", [None])[0]
        elif len(path_parts) >= 2 and path_parts[0] in {"shorts", "embed", "live"}:
            candidate = path_parts[1]
    else:
        raise InvalidYouTubeURLError(
            "Please enter a valid YouTube URL (youtube.com or youtu.be)."
        )

    if not candidate or not _VIDEO_ID_RE.match(candidate):
        raise InvalidYouTubeURLError(
            "Could not extract a valid 11-character YouTube video ID from the URL."
        )

    return candidate


def _fallback_metadata(video_id: str) -> dict[str, str]:
    return {
        "title": f"YouTube Video ({video_id})",
        "thumbnail_url": f"https://img.youtube.com/vi/{video_id}/hqdefault.jpg",
    }


def fetch_video_metadata(video_id: str) -> dict[str, str]:
    """Fetch video title and thumbnail via YouTube oEmbed with graceful timeout fallback."""
    oembed_url = (
        f"https://www.youtube.com/oembed?url="
        f"https://www.youtube.com/watch?v={video_id}&format=json"
    )
    fallback = _fallback_metadata(video_id)

    try:
        with httpx.Client(timeout=4.0) as client:
            response = client.get(oembed_url)
    except (httpx.TimeoutException, httpx.RequestError, TimeoutError, OSError):
        return fallback

    if response.status_code in {401, 403, 404}:
        raise VideoUnavailableError("This video is private, deleted, or unavailable.")

    if response.status_code != 200:
        return fallback

    try:
        payload = response.json()
    except ValueError:
        return fallback

    title = str(payload.get("title") or "").strip() or fallback["title"]
    thumbnail_url = (
        str(payload.get("thumbnail_url") or "").strip() or fallback["thumbnail_url"]
    )
    return {"title": title, "thumbnail_url": thumbnail_url}


def format_timestamp(seconds: float) -> str:
    """Format seconds into MM:SS (or H:MM:SS for videos >= 1 hour)."""
    total = max(0, int(seconds))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def _select_transcript(transcript_list: Any) -> Any:
    """Prefer manual English, then auto-generated English, then first available transcript."""
    en_codes = ["en", "en-US", "en-GB"]
    try:
        return transcript_list.find_manually_created_transcript(en_codes)
    except NoTranscriptFound:
        pass

    try:
        return transcript_list.find_generated_transcript(en_codes)
    except NoTranscriptFound:
        pass

    first = next(iter(transcript_list), None)
    if first is None:
        raise NoCaptionsError(
            "This video does not have captions/subtitles enabled, so it cannot be summarized."
        )
    return first


def fetch_transcript(video_id: str) -> tuple[str, list[dict[str, Any]]]:
    """Fetch caption snippets via youtube-transcript-api v1.x using IPv4 & bounded timeouts."""
    http_client = _BoundedTimeoutSession(timeout=(4.0, 8.0))
    ytt = YouTubeTranscriptApi(http_client=http_client)

    try:
        transcript_list = ytt.list(video_id)
        transcript = _select_transcript(transcript_list)
        fetched = transcript.fetch()
        raw_snippets = fetched.to_raw_data()
    except (TranscriptsDisabled, NoTranscriptFound) as exc:
        raise NoCaptionsError(
            "This video does not have captions/subtitles enabled, so it cannot be summarized."
        ) from exc
    except (VideoUnavailable, VideoUnplayable, InvalidVideoId, AgeRestricted) as exc:
        raise VideoUnavailableError(
            "This video is private or unavailable."
        ) from exc
    except (
        RequestBlocked,
        IpBlocked,
        PoTokenRequired,
        YouTubeRequestFailed,
        requests.exceptions.RequestException,
        TimeoutError,
        OSError,
    ) as exc:
        logger.warning(
            "Tier 1 YouTube transcript fetch fell back for video_id=%s (%s: %s)",
            video_id,
            type(exc).__name__,
            str(exc)[:180],
        )
        raise YouTubeNetworkError(
            "YouTube timed out or blocked automated transcript requests from this IP."
        ) from exc
    except NoCaptionsError:
        raise
    except YouTubeTranscriptApiException as exc:
        raise YouTubeNetworkError(
            "Unable to retrieve captions directly from YouTube."
        ) from exc
    finally:
        http_client.close()

    lines: list[str] = []
    normalized: list[dict[str, Any]] = []

    for entry in raw_snippets:
        cleaned = " ".join(str(entry.get("text", "")).split())
        if not cleaned:
            continue
        start = float(entry.get("start", 0.0) or 0.0)
        duration = float(entry.get("duration", 0.0) or 0.0)
        ts = format_timestamp(start)
        lines.append(f"[{ts}] {cleaned}")
        normalized.append({"text": cleaned, "start": start, "duration": duration})

    if not normalized:
        raise NoCaptionsError(
            "This video does not have captions/subtitles enabled, so it cannot be summarized."
        )

    return "\n".join(lines), normalized


def normalize_manual_transcript(raw_text: str) -> tuple[str, list[dict[str, Any]]]:
    """Normalize user-pasted transcript text into timestamped lines and snippet dicts."""
    lines: list[str] = []
    normalized: list[dict[str, Any]] = []

    for idx, raw_line in enumerate(raw_text.splitlines()):
        cleaned = " ".join(raw_line.split())
        if not cleaned:
            continue
        ts_match = re.match(r"^\[?(\d{1,2}):(\d{2})(?::(\d{2}))?\]?\s*(.*)$", cleaned)
        if ts_match:
            g1, g2, g3, rest = ts_match.groups()
            if g3 is not None:
                start_sec = int(g1) * 3600 + int(g2) * 60 + int(g3)
            else:
                start_sec = int(g1) * 60 + int(g2)
            body = rest.strip() or cleaned
            lines.append(f"[{format_timestamp(start_sec)}] {body}")
            normalized.append({"text": body, "start": float(start_sec), "duration": 0.0})
        else:
            approx_start = float(idx * 5)
            lines.append(f"[{format_timestamp(approx_start)}] {cleaned}")
            normalized.append({"text": cleaned, "start": approx_start, "duration": 5.0})

    if not normalized:
        raise NoCaptionsError("Pasted transcript text is empty.")

    return "\n".join(lines), normalized
