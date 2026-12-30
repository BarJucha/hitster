"""Centralized mapping from domain exceptions to clean HTTP JSON responses."""

from __future__ import annotations

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from hitster.domain.exceptions import (
    ChallengeRuleViolationError,
    DeckExhaustedError,
    DomainValidationError,
    HitsterError,
    InsufficientTokensError,
    InvalidStateTransitionError,
    PlaybackLimitReachedError,
    ResourceNotFoundError,
    SpotifyApiError,
    SpotifyAuthError,
    SpotifyPremiumRequiredError,
)

_STATUS_BY_EXCEPTION: tuple[tuple[type[HitsterError], int], ...] = (
    (ResourceNotFoundError, status.HTTP_404_NOT_FOUND),
    (SpotifyPremiumRequiredError, status.HTTP_403_FORBIDDEN),
    (SpotifyAuthError, status.HTTP_401_UNAUTHORIZED),
    (SpotifyApiError, status.HTTP_502_BAD_GATEWAY),
    (PlaybackLimitReachedError, status.HTTP_409_CONFLICT),
    (InvalidStateTransitionError, status.HTTP_409_CONFLICT),
    (InsufficientTokensError, status.HTTP_409_CONFLICT),
    (ChallengeRuleViolationError, status.HTTP_422_UNPROCESSABLE_CONTENT),
    (DeckExhaustedError, status.HTTP_409_CONFLICT),
    (DomainValidationError, status.HTTP_422_UNPROCESSABLE_CONTENT),
)


def _resolve_status_code(exc: HitsterError) -> int:
    for exc_type, http_status in _STATUS_BY_EXCEPTION:
        if isinstance(exc, exc_type):
            return http_status
    return status.HTTP_400_BAD_REQUEST


def register_exception_handlers(app: FastAPI) -> None:
    """Attach domain exception translator to the FastAPI application."""

    @app.exception_handler(HitsterError)
    async def _handle_hitster_error(_request: Request, exc: HitsterError) -> JSONResponse:
        return JSONResponse(
            status_code=_resolve_status_code(exc),
            content={"detail": str(exc)},
        )
