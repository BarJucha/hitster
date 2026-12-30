"""Background snippet timer coordinator ensuring automatic pause after N seconds."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

from hitster.domain.types import GameId, SpotifyDeviceId


class SnippetPlaybackCoordinator:
    """Manages per-game auto-pause background tasks safely with strong task references."""

    def __init__(self) -> None:
        self._active_timers: dict[GameId, asyncio.Task[None]] = {}
        self._last_device_by_game: dict[GameId, SpotifyDeviceId] = {}

    def get_last_device(self, game_id: GameId) -> SpotifyDeviceId | None:
        return self._last_device_by_game.get(game_id)

    def cancel_timer(self, game_id: GameId) -> None:
        """Cancel any pending auto-pause timer for `game_id`."""
        existing = self._active_timers.pop(game_id, None)
        if existing is not None and not existing.done():
            existing.cancel()

    def schedule_auto_pause(
        self,
        *,
        game_id: GameId,
        device_id: SpotifyDeviceId,
        duration_seconds: int,
        pause_callback: Callable[[SpotifyDeviceId], Awaitable[None]],
    ) -> None:
        """Cancel previous timer and schedule an automatic Spotify pause after `duration_seconds`."""
        self.cancel_timer(game_id)
        self._last_device_by_game[game_id] = device_id

        async def _timer_coro() -> None:
            try:
                await asyncio.sleep(duration_seconds)
                await pause_callback(device_id)
            except asyncio.CancelledError:
                return
            except Exception:
                # Best-effort background auto-pause; user can also pause manually
                return

        task = asyncio.create_task(_timer_coro(), name=f"hitster-autopause-{game_id}")
        self._active_timers[game_id] = task

        def _cleanup(completed: asyncio.Task[None]) -> None:
            if self._active_timers.get(game_id) is completed:
                self._active_timers.pop(game_id, None)

        task.add_done_callback(_cleanup)

    async def shutdown(self) -> None:
        """Cancel and await all running snippet timers during application shutdown."""
        tasks = list(self._active_timers.values())
        self._active_timers.clear()
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
