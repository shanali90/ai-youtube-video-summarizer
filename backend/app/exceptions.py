"""Custom typed application exceptions and FastAPI error handlers."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Base application exception carrying an HTTP status code and structured error code."""

    status_code: int = 500
    error_code: str = "INTERNAL_ERROR"

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
        error_code: str | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        if error_code is not None:
            self.error_code = error_code


class InvalidYouTubeURLError(AppError):
    status_code = 400
    error_code = "INVALID_YOUTUBE_URL"


class NoCaptionsError(AppError):
    status_code = 422
    error_code = "NO_CAPTIONS"


class VideoUnavailableError(AppError):
    status_code = 404
    error_code = "VIDEO_UNAVAILABLE"


class YouTubeNetworkError(AppError):
    status_code = 503
    error_code = "YOUTUBE_NETWORK_ERROR"


class SummaryNotFoundError(AppError):
    status_code = 404
    error_code = "SUMMARY_NOT_FOUND"


class GeminiRateLimitError(AppError):
    status_code = 429
    error_code = "GEMINI_RATE_LIMIT"


class GeminiServiceError(AppError):
    status_code = 502
    error_code = "GEMINI_SERVICE_ERROR"


def register_exception_handlers(app: FastAPI) -> None:
    """Attach standardized JSON exception handlers to the FastAPI instance."""

    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error_code": exc.error_code, "message": exc.message},
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = exc.errors()
        first_msg = (
            errors[0].get("msg", "Invalid request input.")
            if errors
            else "Invalid request input."
        )
        return JSONResponse(
            status_code=422,
            content={"error_code": "VALIDATION_ERROR", "message": first_msg},
        )

    @app.exception_handler(HTTPException)
    async def handle_http_exception(_: Request, exc: HTTPException) -> JSONResponse:
        detail = exc.detail if isinstance(exc.detail, str) else "Request failed."
        return JSONResponse(
            status_code=exc.status_code,
            content={"error_code": f"HTTP_{exc.status_code}", "message": detail},
        )
