"""Gemini summarization (text map-reduce & native YouTube URL understanding) and grounded Q&A."""

from __future__ import annotations

import json
import logging
import re
import time
from typing import Any

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from app.config import PLACEHOLDER_API_KEYS, settings
from app.exceptions import (
    GeminiRateLimitError,
    GeminiServiceError,
    VideoUnavailableError,
)

logger = logging.getLogger("uvicorn.error")

CHUNK_CHAR_LIMIT = 45000
CHUNK_OVERLAP_CHARS = 600
QA_TRANSCRIPT_CHAR_LIMIT = 36000
MAP_PACING_SECONDS = 2.5
RETRY_BACKOFF_SECONDS = (1.0, 2.0)
GEMINI_TIMEOUT_MS = 45000
GEMINI_VIDEO_TIMEOUT_MS = 90000

BUILTIN_FREE_MODELS = (
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-2.5-flash",
    "gemini-2.0-flash",
)

_STYLE_GUIDANCE = {
    "short": (
        "Write a concise 3-4 sentence overview in `short_summary`, "
        "4-5 crisp bullets in `key_points`, 3-4 concise insights in `main_takeaways`, "
        "and 4-6 important moments in `timestamps`."
    ),
    "detailed": (
        "Write a comprehensive 2-3 paragraph explanation in `short_summary`, "
        "6-8 thorough bullets in `key_points`, 4-6 substantive lessons in `main_takeaways`, "
        "and 6-10 key section transitions in `timestamps`."
    ),
    "bullet_points": (
        "Format `short_summary` as a crisp bulleted executive overview (lines starting with '• '), "
        "provide 5-7 structured bullets in `key_points`, 4-5 actionable items in `main_takeaways`, "
        "and 5-8 key moments in `timestamps`."
    ),
}


def _get_client(timeout_ms: int = GEMINI_TIMEOUT_MS) -> genai.Client:
    api_key = settings.GEMINI_API_KEY
    if not api_key or api_key in PLACEHOLDER_API_KEYS:
        raise GeminiServiceError("Invalid or missing Gemini API key on the server.")
    return genai.Client(
        api_key=api_key,
        http_options={"timeout": timeout_ms},
    )


def _model_candidates() -> list[str]:
    ordered = [
        settings.GEMINI_MODEL,
        *settings.GEMINI_FALLBACK_MODELS,
        *BUILTIN_FREE_MODELS,
    ]
    seen: set[str] = set()
    result: list[str] = []
    for name in ordered:
        cleaned = name.strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            result.append(cleaned)
    return result


def _is_rate_limit_or_transient(exc: Exception) -> bool:
    code = getattr(exc, "code", None)
    if code in {429, 503}:
        return True
    msg = str(exc).upper()
    return any(
        token in msg
        for token in ("429", "RESOURCE_EXHAUSTED", "RATE_LIMIT", "503", "UNAVAILABLE")
    )


def _is_auth_error(exc: Exception) -> bool:
    code = getattr(exc, "code", None)
    msg = str(exc).upper()
    if "API_KEY_INVALID" in msg or "INVALID API KEY" in msg:
        return True
    if code == 401:
        return True
    # 403 can mean bad API key OR private/inaccessible YouTube video
    if code == 403 and not _is_video_access_error(exc):
        return True
    return False


def _is_video_access_error(exc: Exception) -> bool:
    msg = str(exc).upper()
    if "API_KEY" in msg or "API KEY" in msg:
        return False
    video_markers = (
        "YOUTUBE",
        "VIDEO",
        "PRIVATE",
        "INACCESSIBLE",
        "CANNOT ACCESS",
        "FILE_URI",
    )
    return any(
        token in msg
        for token in (
            "PRIVATE",
            "VIDEO IS UNAVAILABLE",
            "CANNOT ACCESS YOUTUBE",
            "YOUTUBE VIDEO",
            "INACCESSIBLE",
        )
    ) or (getattr(exc, "code", None) == 403 and any(m in msg for m in video_markers))


def _is_model_unavailable(exc: Exception) -> bool:
    code = getattr(exc, "code", None)
    if code in {400, 404}:
        return True
    msg = str(exc).upper()
    return "NOT_FOUND" in msg or "NOT FOUND" in msg or ("MODEL" in msg and "INVALID" in msg)


def _is_timeout_error(exc: Exception) -> bool:
    name = type(exc).__name__.upper()
    msg = str(exc).upper()
    return "TIMEOUT" in name or "TIMED OUT" in msg or "DEADLINE_EXCEEDED" in msg


def _call_gemini_with_retry(
    prompt: str | types.Content | list[Any],
    response_mime_type: str | None = None,
    system_instruction: str | None = None,
    timeout_ms: int = GEMINI_TIMEOUT_MS,
) -> str:
    """Invoke Gemini across primary + fallback models with bounded timeout and backoff."""
    client = _get_client(timeout_ms=timeout_ms)
    models = _model_candidates()
    last_exc: Exception | None = None
    saw_rate_limit = False
    saw_timeout = False

    config_kwargs: dict[str, Any] = {"temperature": 0.3}
    if response_mime_type:
        config_kwargs["response_mime_type"] = response_mime_type
    if system_instruction:
        config_kwargs["system_instruction"] = system_instruction
    config = types.GenerateContentConfig(**config_kwargs)

    for model_name in models:
        for attempt in range(len(RETRY_BACKOFF_SECONDS) + 1):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=config,
                )
                text = (getattr(response, "text", None) or "").strip()
                if text:
                    return text
                raise GeminiServiceError("Gemini returned an empty response.")
            except genai_errors.APIError as exc:
                last_exc = exc
                logger.warning(
                    "Gemini APIError on model=%s attempt=%d: %s (code=%s) %s",
                    model_name,
                    attempt + 1,
                    type(exc).__name__,
                    getattr(exc, "code", None),
                    str(exc)[:180],
                )
                if _is_video_access_error(exc):
                    raise VideoUnavailableError(
                        "This YouTube video is private, unavailable, or restricted."
                    ) from exc
                if _is_auth_error(exc):
                    raise GeminiServiceError(
                        "Invalid or missing Gemini API key on the server."
                    ) from exc
                if _is_model_unavailable(exc):
                    break
                if _is_rate_limit_or_transient(exc):
                    saw_rate_limit = True
                    if attempt < len(RETRY_BACKOFF_SECONDS):
                        time.sleep(RETRY_BACKOFF_SECONDS[attempt])
                        continue
                    break
                break
            except (GeminiServiceError, VideoUnavailableError):
                raise
            except Exception as exc:
                last_exc = exc
                logger.warning(
                    "Gemini call error on model=%s attempt=%d: %s: %s",
                    model_name,
                    attempt + 1,
                    type(exc).__name__,
                    str(exc)[:200],
                )
                if _is_auth_error(exc):
                    raise GeminiServiceError(
                        "Invalid or missing Gemini API key on the server."
                    ) from exc
                if _is_timeout_error(exc):
                    saw_timeout = True
                    break
                if _is_rate_limit_or_transient(exc):
                    saw_rate_limit = True
                    if attempt < len(RETRY_BACKOFF_SECONDS):
                        time.sleep(RETRY_BACKOFF_SECONDS[attempt])
                        continue
                    break
                break

    if saw_rate_limit:
        raise GeminiRateLimitError(
            "Free Gemini API rate limit reached. Please wait 60 seconds and try again."
        ) from last_exc

    if saw_timeout:
        raise GeminiServiceError(
            "Gemini API request timed out. Please try again in a moment."
        ) from last_exc

    raise GeminiServiceError(
        "Unable to generate AI response right now. Please try again shortly."
    ) from last_exc


def split_transcript_chunks(
    transcript: str,
    chunk_limit: int = CHUNK_CHAR_LIMIT,
    overlap: int = CHUNK_OVERLAP_CHARS,
) -> list[str]:
    """Split a long timestamped transcript cleanly on line boundaries with trailing overlap."""
    text = transcript.strip()
    if len(text) <= chunk_limit:
        return [text]

    lines = text.splitlines()
    chunks: list[str] = []
    idx = 0
    total_lines = len(lines)

    while idx < total_lines:
        current_lines: list[str] = []
        current_len = 0
        start_idx = idx

        while idx < total_lines:
            line = lines[idx]
            addition = len(line) + (1 if current_lines else 0)
            if current_lines and current_len + addition > chunk_limit:
                break
            if not current_lines and len(line) > chunk_limit:
                current_lines.append(line[:chunk_limit])
                lines[idx] = line[chunk_limit:]
                break
            current_lines.append(line)
            current_len += addition
            idx += 1

        chunks.append("\n".join(current_lines))

        if idx >= total_lines:
            break

        overlap_len = 0
        back_idx = idx - 1
        while back_idx > start_idx and overlap_len + len(lines[back_idx]) + 1 <= overlap:
            overlap_len += len(lines[back_idx]) + 1
            back_idx -= 1

        next_idx = back_idx + 1
        if next_idx <= start_idx:
            next_idx = idx
        idx = next_idx

    return chunks


def _time_str_to_seconds(time_str: str) -> int:
    parts = [p.strip() for p in time_str.split(":") if p.strip().isdigit()]
    if len(parts) == 2:
        return int(parts[0]) * 60 + int(parts[1])
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
    return 0


def _seconds_to_time_str(seconds: int) -> str:
    total = max(0, int(seconds))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def _clean_str_list(raw: Any, fallback: list[str]) -> list[str]:
    if isinstance(raw, list):
        cleaned = [str(item).strip() for item in raw if str(item).strip()]
        if cleaned:
            return cleaned
    elif isinstance(raw, str) and raw.strip():
        lines = [
            re.sub(r"^[-•*]\s*", "", line).strip()
            for line in raw.splitlines()
            if line.strip()
        ]
        if lines:
            return lines
    return fallback


def _clean_timestamps(raw: Any) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        return []
    cleaned: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        label = str(item.get("label") or item.get("topic") or "").strip()
        if not label:
            continue
        raw_time = str(item.get("time") or "").strip()
        raw_seconds = item.get("seconds")
        seconds: int
        if isinstance(raw_seconds, (int, float)) and raw_seconds >= 0:
            seconds = int(raw_seconds)
        elif isinstance(raw_seconds, str) and raw_seconds.strip().isdigit():
            seconds = int(raw_seconds.strip())
        elif raw_time:
            seconds = _time_str_to_seconds(raw_time)
        else:
            seconds = 0

        time_str = (
            raw_time
            if re.match(r"^\d{1,2}:\d{2}(:\d{2})?$", raw_time)
            else _seconds_to_time_str(seconds)
        )
        cleaned.append({"time": time_str, "seconds": seconds, "label": label})

    cleaned.sort(key=lambda ts: ts["seconds"])
    return cleaned


def _extract_first_json_object(text: str) -> dict[str, Any] | None:
    """Extract and decode the first balanced JSON object from raw LLM output."""
    candidate = text.strip()
    fence_match = re.search(
        r"```(?:json)?\s*(.*?)\s*```", candidate, flags=re.DOTALL | re.IGNORECASE
    )
    if fence_match:
        candidate = fence_match.group(1).strip()

    try:
        loaded = json.loads(candidate)
        if isinstance(loaded, dict):
            return loaded
    except ValueError:
        pass

    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", candidate):
        try:
            loaded, _ = decoder.raw_decode(candidate, match.start())
            if isinstance(loaded, dict):
                return loaded
        except ValueError:
            continue

    return None


def _parse_summary_json(raw_text: str) -> dict[str, Any]:
    """Parse and sanitize Gemini JSON output with safe defaults."""
    parsed = _extract_first_json_object(raw_text)

    if parsed is None:
        fallback_text = raw_text.strip() or "Summary generated from the video transcript."
        return {
            "short_summary": fallback_text,
            "key_points": ["See summary overview above for key details."],
            "main_takeaways": ["Review the transcript summary for main insights."],
            "timestamps": [],
        }

    short_summary = str(parsed.get("short_summary") or "").strip()
    if not short_summary:
        short_summary = "Summary generated from the video transcript."

    key_points = _clean_str_list(
        parsed.get("key_points"),
        ["Key points were condensed into the overview above."],
    )
    main_takeaways = _clean_str_list(
        parsed.get("main_takeaways"),
        ["Review the key points above for primary takeaways."],
    )
    timestamps = _clean_timestamps(parsed.get("timestamps"))

    result: dict[str, Any] = {
        "short_summary": short_summary,
        "key_points": key_points,
        "main_takeaways": main_takeaways,
        "timestamps": timestamps,
    }
    if "video_title" in parsed and str(parsed.get("video_title") or "").strip():
        result["video_title"] = str(parsed["video_title"]).strip()
    if "transcript_notes" in parsed and str(parsed.get("transcript_notes") or "").strip():
        result["transcript_notes"] = str(parsed["transcript_notes"]).strip()
    if parsed.get("video_unavailable") is True:
        result["video_unavailable"] = True
    return result


def _build_reduce_prompt(
    title: str,
    content: str,
    style: str,
    language: str,
    is_chunk_notes: bool,
) -> str:
    style_desc = _STYLE_GUIDANCE.get(style, _STYLE_GUIDANCE["short"])
    source_label = "CHUNK SUMMARIES" if is_chunk_notes else "TIMESTAMPED TRANSCRIPT"
    return (
        f"Analyze the YouTube video titled \"{title}\" and generate a structured summary.\n"
        f"Target output language: {language} (write short_summary, key_points, main_takeaways, and timestamp labels in {language}).\n"
        f"Style requirement ({style}): {style_desc}\n\n"
        "Return ONLY valid JSON matching this exact schema:\n"
        "{\n"
        '  "short_summary": "string",\n'
        '  "key_points": ["string"],\n'
        '  "main_takeaways": ["string"],\n'
        '  "timestamps": [{"time": "MM:SS", "seconds": 135, "label": "string"}]\n'
        "}\n\n"
        "Rules:\n"
        "- Ground every claim strictly in the provided transcript.\n"
        "- Extract accurate timestamps (time + integer seconds) matching moments in the source.\n"
        "- Do not invent facts or timestamps not supported by the text.\n\n"
        f"{source_label}:\n{content}"
    )


def generate_summary(
    title: str,
    transcript_text: str,
    style: str = "short",
    language: str = "English",
) -> dict[str, Any]:
    """Generate structured summary JSON, using single-pass up to 45k chars and paced map-reduce above."""
    chunks = split_transcript_chunks(transcript_text)

    if len(chunks) == 1:
        prompt = _build_reduce_prompt(
            title=title,
            content=chunks[0],
            style=style,
            language=language,
            is_chunk_notes=False,
        )
        raw_json = _call_gemini_with_retry(
            prompt=prompt,
            response_mime_type="application/json",
            system_instruction=(
                "You are an accurate technical video summarizer. Always respond with valid JSON."
            ),
        )
        return _parse_summary_json(raw_json)

    # Map phase: condense each transcript chunk while pacing calls for free-tier RPM limits
    chunk_summaries: list[str] = []
    total = len(chunks)
    for idx, chunk in enumerate(chunks, start=1):
        if idx > 1:
            time.sleep(MAP_PACING_SECONDS)
        map_prompt = (
            f"You are summarizing segment {idx} of {total} for the YouTube video \"{title}\".\n"
            f"Write concise notes in {language} capturing all key arguments, facts, examples, "
            "and preserve exact [MM:SS] timestamps next to major topic shifts.\n\n"
            f"TRANSCRIPT SEGMENT {idx}/{total}:\n{chunk}"
        )
        notes = _call_gemini_with_retry(
            prompt=map_prompt,
            system_instruction="Summarize only what appears in the transcript segment.",
        )
        chunk_summaries.append(f"[Segment {idx}/{total}]\n{notes}")

    time.sleep(MAP_PACING_SECONDS)
    combined_notes = "\n\n".join(chunk_summaries)
    reduce_prompt = _build_reduce_prompt(
        title=title,
        content=combined_notes,
        style=style,
        language=language,
        is_chunk_notes=True,
    )
    raw_json = _call_gemini_with_retry(
        prompt=reduce_prompt,
        response_mime_type="application/json",
        system_instruction=(
            "You are an accurate technical video summarizer combining segment notes into valid JSON."
        ),
    )
    return _parse_summary_json(raw_json)


def generate_summary_from_youtube_url(
    video_id: str,
    style: str = "short",
    language: str = "English",
    known_title: str | None = None,
) -> dict[str, Any]:
    """Tier 2 native Gemini YouTube URL reader using FileData(file_uri=...)."""
    canonical_url = f"https://www.youtube.com/watch?v={video_id}"
    style_desc = _STYLE_GUIDANCE.get(style, _STYLE_GUIDANCE["short"])
    title_hint = (
        f"Known video title: {known_title}\n"
        if known_title and not known_title.startswith("YouTube Video (")
        else ""
    )

    prompt = (
        "Watch and listen carefully to the attached YouTube video and produce a grounded structured summary.\n"
        f"{title_hint}"
        f"Target output language: {language} (write short_summary, key_points, main_takeaways, and timestamp labels in {language}).\n"
        f"Style requirement ({style}): {style_desc}\n\n"
        "Return ONLY valid JSON matching this exact schema:\n"
        "{\n"
        '  "video_title": "Exact or descriptive title of the video",\n'
        '  "short_summary": "string",\n'
        '  "key_points": ["string"],\n'
        '  "main_takeaways": ["string"],\n'
        '  "timestamps": [{"time": "MM:SS", "seconds": 75, "label": "string"}],\n'
        '  "transcript_notes": "Detailed timestamped transcript/notes of the video spoken content so follow-up questions can be answered accurately."\n'
        "}\n\n"
        "Rules:\n"
        "- Ground every claim, key point, timestamp, and transcript note strictly in what is actually spoken/shown in the video.\n"
        "- Include at least 3 key_points, 2 main_takeaways, accurate timestamps with integer seconds, and thorough [MM:SS] transcript_notes.\n"
        '- If the video is private, deleted, or inaccessible, return {"video_unavailable": true, "short_summary": "Unavailable"}.'
    )

    contents = types.Content(
        parts=[
            types.Part(file_data=types.FileData(file_uri=canonical_url)),
            types.Part(text=prompt),
        ]
    )

    raw_json = _call_gemini_with_retry(
        prompt=contents,
        response_mime_type="application/json",
        system_instruction=(
            "You are an accurate video summarizer analyzing the provided YouTube video. "
            "Always respond with valid JSON."
        ),
        timeout_ms=GEMINI_VIDEO_TIMEOUT_MS,
    )
    parsed = _parse_summary_json(raw_json)
    if parsed.get("video_unavailable"):
        raise VideoUnavailableError(
            "This YouTube video is private, unavailable, or restricted."
        )

    if not parsed.get("transcript_notes"):
        ts_lines = [
            f"[{ts['time']}] {ts['label']}" for ts in parsed.get("timestamps", [])
        ]
        notes_parts = [
            parsed["short_summary"],
            *parsed["key_points"],
            *parsed["main_takeaways"],
            *ts_lines,
        ]
        parsed["transcript_notes"] = "\n".join(part for part in notes_parts if part)

    return parsed


def _select_qa_transcript_context(transcript_text: str, question: str) -> str:
    """Keep full transcript if within limit; otherwise prioritize chunks matching question terms."""
    if len(transcript_text) <= QA_TRANSCRIPT_CHAR_LIMIT:
        return transcript_text

    chunks = split_transcript_chunks(
        transcript_text, chunk_limit=4000, overlap=200
    )
    keywords = {
        word
        for word in re.findall(r"[a-zA-Z0-9]{3,}", question.lower())
    }
    scored = []
    for idx, chunk in enumerate(chunks):
        lower = chunk.lower()
        hits = sum(1 for kw in keywords if kw in lower)
        scored.append((hits, -idx, idx, chunk))

    scored.sort(reverse=True)
    selected_indices: set[int] = {0}
    budget = len(chunks[0])
    for _, _, idx, chunk in scored:
        if idx in selected_indices:
            continue
        if budget + len(chunk) + 2 > QA_TRANSCRIPT_CHAR_LIMIT:
            continue
        selected_indices.add(idx)
        budget += len(chunk) + 2

    ordered = [
        f"[Excerpt {i + 1}/{len(chunks)}]\n{chunks[i]}"
        for i in sorted(selected_indices)
    ]
    return "\n\n".join(ordered)


def answer_question(
    title: str,
    transcript_text: str,
    chat_history: list[dict[str, Any]],
    question: str,
    language: str = "English",
    video_id: str | None = None,
    source_mode: str = "transcript",
) -> str:
    """Answer a follow-up question grounded in transcript notes and/or native YouTube video."""
    transcript_context = _select_qa_transcript_context(transcript_text, question)
    recent_turns = chat_history[-6:]
    history_block = "\n".join(
        f"{'User' if msg['role'] == 'user' else 'Assistant'}: {msg['content']}"
        for msg in recent_turns
    )

    prompt = (
        f"Video Title: {title}\n"
        f"Preferred Answer Language: {language} (respond in the user's question language if different).\n\n"
        f"TRANSCRIPT / VIDEO NOTES:\n{transcript_context}\n\n"
    )
    if history_block:
        prompt += f"RECENT CONVERSATION:\n{history_block}\n\n"
    prompt += (
        f"USER QUESTION:\n{question}\n\n"
        "Instructions:\n"
        "- Answer strictly using information present in the video / transcript notes.\n"
        "- Cite [MM:SS] timestamps when referencing specific moments.\n"
        "- If the video does not mention the answer, explicitly state that it is not mentioned in the video."
    )

    sys_inst = (
        "You are a factual assistant answering questions strictly from the provided YouTube video "
        "and transcript notes. Never fabricate details outside the source."
    )

    if source_mode == "youtube_url" and video_id and re.match(r"^[A-Za-z0-9_-]{11}$", video_id):
        canonical_url = f"https://www.youtube.com/watch?v={video_id}"
        video_contents = types.Content(
            parts=[
                types.Part(file_data=types.FileData(file_uri=canonical_url)),
                types.Part(text=prompt),
            ]
        )
        try:
            return _call_gemini_with_retry(
                prompt=video_contents,
                system_instruction=sys_inst,
                timeout_ms=GEMINI_VIDEO_TIMEOUT_MS,
            )
        except (GeminiServiceError, VideoUnavailableError) as exc:
            logger.warning(
                "Video Q&A fallback to stored transcript_notes for video_id=%s: %s",
                video_id,
                str(exc)[:150],
            )

    return _call_gemini_with_retry(
        prompt=prompt,
        system_instruction=sys_inst,
    )
