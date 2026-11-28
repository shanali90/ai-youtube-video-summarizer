"""Unit tests for gemini_service map-reduce chunking, retries, JSON parsing, and Q&A."""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from google.genai import errors as genai_errors

from app.exceptions import GeminiRateLimitError, GeminiServiceError, VideoUnavailableError
from app.services import gemini_service


def _fake_response(text: str) -> SimpleNamespace:
    return SimpleNamespace(text=text)


def test_generate_summary_single_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gemini_service.settings, "GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(gemini_service.settings, "GEMINI_MODEL", "gemini-3.5-flash-lite")

    expected_payload = {
        "short_summary": "A concise summary of the video.",
        "key_points": ["Point A", "Point B"],
        "main_takeaways": ["Takeaway 1"],
        "timestamps": [{"time": "01:15", "seconds": 75, "label": "Core demo"}],
    }

    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = _fake_response(
        json.dumps(expected_payload)
    )

    with patch("app.services.gemini_service.genai.Client", return_value=mock_client):
        result = gemini_service.generate_summary(
            title="Intro to FastAPI",
            transcript_text="[00:00] Welcome\n[01:15] Core demo starts here.",
            style="short",
            language="English",
        )

    assert mock_client.models.generate_content.call_count == 1
    assert result["short_summary"] == "A concise summary of the video."
    assert result["key_points"] == ["Point A", "Point B"]
    assert result["timestamps"] == [{"time": "01:15", "seconds": 75, "label": "Core demo"}]


def test_generate_summary_single_pass_up_to_45k(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gemini_service.settings, "GEMINI_API_KEY", "test-key")
    lines = [
        f"[{i // 60:02d}:{i % 60:02d}] Concise technical detail number {i} in a medium video."
        for i in range(600)
    ]
    medium_transcript = "\n".join(lines)
    assert 35000 < len(medium_transcript) <= gemini_service.CHUNK_CHAR_LIMIT

    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = _fake_response(
        '{"short_summary":"Single pass handled 35k chars","key_points":["Fast"],"main_takeaways":["Single call"],"timestamps":[]}'
    )

    with patch("app.services.gemini_service.genai.Client", return_value=mock_client):
        result = gemini_service.generate_summary(
            title="Medium Video",
            transcript_text=medium_transcript,
        )

    assert mock_client.models.generate_content.call_count == 1
    assert result["short_summary"] == "Single pass handled 35k chars"


def test_generate_summary_map_reduce_long_transcript(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(gemini_service.settings, "GEMINI_API_KEY", "test-key")
    lines = [
        f"[{i // 60:02d}:{i % 60:02d}] Segment explanation line number {i} covering extensive system architecture details."
        for i in range(1100)
    ]
    long_transcript = "\n".join(lines)
    assert len(long_transcript) > 100000

    chunks = gemini_service.split_transcript_chunks(long_transcript)
    assert len(chunks) >= 3

    reduce_json = json.dumps(
        {
            "short_summary": "Combined multi-segment overview.",
            "key_points": ["Chunk 1 insight", "Chunk 2 insight", "Chunk 3 insight"],
            "main_takeaways": ["Modular architecture scales cleanly"],
            "timestamps": [{"time": "00:00", "seconds": 0, "label": "Introduction"}],
        }
    )

    call_responses = [
        _fake_response(f"Map summary for segment {idx + 1}")
        for idx in range(len(chunks))
    ] + [_fake_response(reduce_json)]

    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = call_responses

    with patch("app.services.gemini_service.genai.Client", return_value=mock_client), patch(
        "app.services.gemini_service.time.sleep"
    ) as mock_sleep:
        result = gemini_service.generate_summary(
            title="Long Architecture Lecture",
            transcript_text=long_transcript,
            style="detailed",
            language="English",
        )

    assert mock_client.models.generate_content.call_count == len(chunks) + 1
    assert mock_sleep.call_count == len(chunks)
    assert result["short_summary"] == "Combined multi-segment overview."
    assert len(result["key_points"]) == 3


def test_model_404_skips_immediately_without_retries(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(gemini_service.settings, "GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(gemini_service.settings, "GEMINI_MODEL", "missing-model")
    monkeypatch.setattr(
        gemini_service.settings,
        "GEMINI_FALLBACK_MODELS",
        ["gemini-3.5-flash-lite"],
    )

    not_found_err = genai_errors.APIError(404, {"error": {"message": "NOT_FOUND"}})
    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = [
        not_found_err,
        _fake_response(
            '{"short_summary":"Recovered after 404 skip","key_points":["Ok"],"main_takeaways":["Ok"],"timestamps":[]}'
        ),
    ]

    with patch("app.services.gemini_service.genai.Client", return_value=mock_client), patch(
        "app.services.gemini_service.time.sleep"
    ) as mock_sleep:
        result = gemini_service.generate_summary(
            title="404 Skip Test",
            transcript_text="[00:00] Short text",
        )

    assert result["short_summary"] == "Recovered after 404 skip"
    assert mock_client.models.generate_content.call_count == 2
    mock_sleep.assert_not_called()


def test_rate_limit_fallback_and_exhaustion(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gemini_service.settings, "GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(gemini_service.settings, "GEMINI_MODEL", "gemini-3.5-flash-lite")
    monkeypatch.setattr(
        gemini_service.settings,
        "GEMINI_FALLBACK_MODELS",
        ["gemini-3.8-flash", "gemini-3.6-flash"],
    )

    rate_err = genai_errors.APIError(429, {"error": {"message": "RESOURCE_EXHAUSTED"}})
    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = [
        rate_err,
        rate_err,
        rate_err,
        _fake_response('{"short_summary":"Recovered on fallback","key_points":["Ok"],"main_takeaways":["Ok"],"timestamps":[]}'),
    ]

    with patch("app.services.gemini_service.genai.Client", return_value=mock_client), patch(
        "app.services.gemini_service.time.sleep"
    ):
        result = gemini_service.generate_summary(
            title="Fallback Test",
            transcript_text="[00:00] Short text",
        )

    assert result["short_summary"] == "Recovered on fallback"
    called_models = [
        call.kwargs["model"]
        for call in mock_client.models.generate_content.call_args_list
    ]
    assert called_models[:3] == ["gemini-3.5-flash-lite"] * 3
    assert called_models[3] == "gemini-3.8-flash"

    # Exhausting all models raises GeminiRateLimitError
    mock_client_exhausted = MagicMock()
    mock_client_exhausted.models.generate_content.side_effect = rate_err
    with patch(
        "app.services.gemini_service.genai.Client", return_value=mock_client_exhausted
    ), patch("app.services.gemini_service.time.sleep"):
        with pytest.raises(GeminiRateLimitError):
            gemini_service.generate_summary(
                title="Exhausted Test",
                transcript_text="[00:00] Short text",
            )


def test_parse_summary_json_resilient_to_fences_and_malformed_output() -> None:
    fenced = (
        "Here is your JSON:\n```json\n"
        '{"short_summary": "Parsed from fenced JSON", "key_points": ["A"], "main_takeaways": ["B"], "timestamps": []}\n'
        "```\nDone."
    )
    parsed_fenced = gemini_service._parse_summary_json(fenced)
    assert parsed_fenced["short_summary"] == "Parsed from fenced JSON"

    parsed = gemini_service._parse_summary_json("Not valid JSON at all")
    assert parsed["short_summary"] == "Not valid JSON at all"
    assert isinstance(parsed["key_points"], list)
    assert isinstance(parsed["main_takeaways"], list)
    assert parsed["timestamps"] == []


def test_auth_error_raises_clear_message(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gemini_service.settings, "GEMINI_API_KEY", "test-key")
    auth_err = genai_errors.APIError(403, {"error": {"message": "PERMISSION_DENIED"}})
    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = auth_err

    with patch("app.services.gemini_service.genai.Client", return_value=mock_client):
        with pytest.raises(GeminiServiceError, match="Invalid or missing Gemini API key"):
            gemini_service.generate_summary(
                title="Auth Test",
                transcript_text="[00:00] Hello",
            )


def test_answer_question_grounded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gemini_service.settings, "GEMINI_API_KEY", "test-key")

    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = _fake_response(
        "At [01:10], the speaker recommends SQLite for lightweight local storage."
    )

    history = [
        {"role": "user", "content": f"Question {i}"}
        for i in range(8)
    ]

    with patch("app.services.gemini_service.genai.Client", return_value=mock_client):
        answer = gemini_service.answer_question(
            title="Database Choices",
            transcript_text="[01:10] We use SQLite for lightweight local storage.",
            chat_history=history,
            question="Which database is recommended?",
        )

    assert "SQLite" in answer
    sent_prompt = mock_client.models.generate_content.call_args.kwargs["contents"]
    assert "Database Choices" in sent_prompt
    assert "Question 7" in sent_prompt
    assert "Question 0" not in sent_prompt


def test_generate_summary_from_youtube_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gemini_service.settings, "GEMINI_API_KEY", "test-key")
    payload = {
        "video_title": "Native Video Analysis Demo",
        "short_summary": "Gemini read the YouTube video directly.",
        "key_points": ["Direct FileData input", "Zero video downloads", "Accurate timestamps"],
        "main_takeaways": ["Native video mode works across blocks", "Grounded notes saved"],
        "timestamps": [{"time": "00:30", "seconds": 30, "label": "Demo Start"}],
        "transcript_notes": "[00:30] The speaker demonstrates native FileData URI analysis.",
    }
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = _fake_response(json.dumps(payload))

    with patch("app.services.gemini_service.genai.Client", return_value=mock_client):
        result = gemini_service.generate_summary_from_youtube_url("QNEjh31zRyg")

    sent_content = mock_client.models.generate_content.call_args.kwargs["contents"]
    assert sent_content.parts[0].file_data.file_uri == "https://www.youtube.com/watch?v=QNEjh31zRyg"
    assert result["video_title"] == "Native Video Analysis Demo"
    assert "FileData URI" in result["transcript_notes"]


def test_generate_summary_from_youtube_url_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gemini_service.settings, "GEMINI_API_KEY", "test-key")
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = _fake_response(
        '{"video_unavailable": true, "short_summary": "Unavailable"}'
    )
    with patch("app.services.gemini_service.genai.Client", return_value=mock_client):
        with pytest.raises(VideoUnavailableError):
            gemini_service.generate_summary_from_youtube_url("QNEjh31zRyg")


def test_answer_question_youtube_mode_and_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gemini_service.settings, "GEMINI_API_KEY", "test-key")
    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = [
        genai_errors.APIError(400, {"error": {"message": "Video part temporary issue"}}),
        _fake_response("Fallback answer from stored transcript_notes."),
    ]
    # Ensure fallback model list doesn't burn extra calls on the video call
    monkeypatch.setattr(gemini_service.settings, "GEMINI_MODEL", "gemini-3.5-flash-lite")
    monkeypatch.setattr(gemini_service.settings, "GEMINI_FALLBACK_MODELS", [])
    monkeypatch.setattr(gemini_service, "BUILTIN_FREE_MODELS", ())

    with patch("app.services.gemini_service.genai.Client", return_value=mock_client):
        answer = gemini_service.answer_question(
            title="Native Video Analysis",
            transcript_text="[00:30] Stored notes explain native mode.",
            chat_history=[],
            question="What does it explain?",
            video_id="QNEjh31zRyg",
            source_mode="youtube_url",
        )

    assert "stored transcript_notes" in answer
    assert mock_client.models.generate_content.call_count == 2

