"""Endpoints for inspecting and clearing global played-track history."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from hitster.api.dependencies import get_history_repository
from hitster.api.schemas import HistoryResetResponse, HistoryStatsResponse
from hitster.db.repositories.track_repo import HistoryRepository

router = APIRouter(prefix="/history", tags=["history"])


@router.get("/stats", response_model=HistoryStatsResponse)
async def get_history_stats(
    history_repo: Annotated[HistoryRepository, Depends(get_history_repository)],
) -> HistoryStatsResponse:
    total = await history_repo.count_total_played()
    last_played = await history_repo.get_last_played_timestamp()
    return HistoryStatsResponse(
        total_played_tracks=total,
        last_played_at=last_played,
    )


@router.delete("", response_model=HistoryResetResponse)
async def clear_played_history(
    history_repo: Annotated[HistoryRepository, Depends(get_history_repository)],
) -> HistoryResetResponse:
    cleared = await history_repo.clear_all()
    return HistoryResetResponse(cleared_tracks=cleared)
