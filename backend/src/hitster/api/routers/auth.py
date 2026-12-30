"""Spotify OAuth 2.0 endpoints and Web Playback SDK token provider."""

from __future__ import annotations

from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, status
from fastapi.responses import RedirectResponse

from hitster.api.dependencies import get_app_settings, get_auth_service
from hitster.api.schemas import AuthStatusResponse, SdkTokenResponse
from hitster.domain.exceptions import HitsterError
from hitster.services.auth_service import AuthService
from hitster.settings import AppSettings

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/status", response_model=AuthStatusResponse)
async def get_auth_status(
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> AuthStatusResponse:
    view = await auth_service.get_status()
    return AuthStatusResponse(
        spotify_configured=view.spotify_configured,
        authenticated=view.authenticated,
        display_name=view.display_name,
        spotify_user_id=view.spotify_user_id,
        is_premium=view.is_premium,
    )


@router.get("/login")
async def login_with_spotify(
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> RedirectResponse:
    authorize_url = auth_service.create_login_redirect_url()
    return RedirectResponse(url=authorize_url, status_code=status.HTTP_302_FOUND)


@router.get("/callback")
async def spotify_oauth_callback(
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    settings: Annotated[AppSettings, Depends(get_app_settings)],
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> RedirectResponse:
    base_url = settings.frontend_base_url.rstrip("/")
    if error:
        encoded = quote(f"Logowanie Spotify anulowane ({error}).")
        return RedirectResponse(
            url=f"{base_url}/?auth_error={encoded}",
            status_code=status.HTTP_302_FOUND,
        )

    try:
        await auth_service.handle_oauth_callback(code=code, state=state)
    except HitsterError as exc:
        encoded = quote(str(exc))
        return RedirectResponse(
            url=f"{base_url}/?auth_error={encoded}",
            status_code=status.HTTP_302_FOUND,
        )

    return RedirectResponse(
        url=f"{base_url}/?auth=connected",
        status_code=status.HTTP_302_FOUND,
    )


@router.get("/sdk-token", response_model=SdkTokenResponse)
async def get_web_playback_sdk_token(
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> SdkTokenResponse:
    token = await auth_service.get_valid_access_token(require_premium=False)
    return SdkTokenResponse(access_token=token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout_spotify(
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> None:
    await auth_service.logout()
