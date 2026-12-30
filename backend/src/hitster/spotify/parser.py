"""Pure parsers for Spotify playlist identifiers, track payloads, and audio offsets."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

from hitster.domain.exceptions import DomainValidationError
from hitster.domain.models import TrackCard
from hitster.domain.types import SpotifyPlaylistId

_PLAYLIST_ID_PATTERN = re.compile(r"^[A-Za-z0-9]{15,32}$")
_MIN_VALID_YEAR = 1900
_MAX_VALID_YEAR = 2100


def extract_playlist_id(raw_value: str) -> SpotifyPlaylistId:
    """Extract and validate a Spotify playlist ID from a URL, URI, or plain ID string."""
    cleaned = raw_value.strip()
    if not cleaned:
        raise DomainValidationError("Nie podano linku ani identyfikatora playlisty Spotify.")

    if cleaned.startswith("spotify:playlist:"):
        candidate = cleaned.removeprefix("spotify:playlist:").strip()
    elif cleaned.startswith(("http://", "https://")):
        parsed = urlparse(cleaned)
        if parsed.hostname not in {"open.spotify.com", "play.spotify.com"}:
            raise DomainValidationError("Link musi prowadzić do domeny open.spotify.com.")
        parts = [segment for segment in parsed.path.split("/") if segment]
        # Supports /playlist/<id> and /intl-pl/playlist/<id>
        playlist_idx = next(
            (idx for idx, seg in enumerate(parts) if seg == "playlist"),
            None,
        )
        if playlist_idx is None or playlist_idx + 1 >= len(parts):
            raise DomainValidationError("Podany link Spotify nie wskazuje na playlistę.")
        candidate = parts[playlist_idx + 1]
    else:
        candidate = cleaned

    if not _PLAYLIST_ID_PATTERN.match(candidate):
        raise DomainValidationError("Nieprawidłowy format identyfikatora playlisty Spotify.")

    return candidate


def parse_release_year(release_date: str | None) -> int | None:
    """Extract 4-digit release year from Spotify `album.release_date` (`YYYY`, `YYYY-MM-DD`)."""
    if not release_date or len(release_date) < 4:
        return None
    year_prefix = release_date[:4]
    if not year_prefix.isdigit():
        return None
    year = int(year_prefix)
    if year < _MIN_VALID_YEAR or year > _MAX_VALID_YEAR:
        return None
    return year


def parse_spotify_track_item(raw_item: dict[str, Any]) -> TrackCard | None:
    """Convert a Spotify playlist item JSON dict into a `TrackCard`, filtering invalid items.

    Supports both the 2026 `/playlists/{id}/items` schema (`item` key)
    and the legacy `/playlists/{id}/tracks` schema (`track` key).
    """
    if raw_item.get("is_local") is True:
        return None

    raw_track = raw_item.get("item")
    track_obj = raw_track if isinstance(raw_track, dict) else raw_item.get("track")
    if not isinstance(track_obj, dict):
        return None
    if track_obj.get("type") not in (None, "track"):
        return None
    if track_obj.get("is_local") is True:
        return None
    if track_obj.get("is_playable") is False:
        return None

    spotify_id = track_obj.get("id")
    uri = track_obj.get("uri")
    title = track_obj.get("name")
    duration_ms = track_obj.get("duration_ms")

    if (
        not isinstance(spotify_id, str)
        or not spotify_id
        or not isinstance(uri, str)
        or not uri.startswith("spotify:track:")
        or not isinstance(title, str)
        or not title.strip()
        or not isinstance(duration_ms, int)
        or duration_ms <= 0
    ):
        return None

    album_obj = track_obj.get("album")
    release_date = album_obj.get("release_date") if isinstance(album_obj, dict) else None
    release_year = parse_release_year(release_date if isinstance(release_date, str) else None)
    if release_year is None:
        return None

    artists_raw = track_obj.get("artists")
    artist_names: list[str] = []
    if isinstance(artists_raw, list):
        for artist_entry in artists_raw:
            if isinstance(artist_entry, dict):
                name = artist_entry.get("name")
                if isinstance(name, str) and name.strip():
                    artist_names.append(name.strip())

    if not artist_names:
        return None

    return TrackCard(
        spotify_id=spotify_id,
        uri=uri,
        title=title.strip(),
        artist=", ".join(artist_names),
        release_year=release_year,
        duration_ms=duration_ms,
    )


def compute_snippet_start_ms(duration_ms: int, snippet_duration_seconds: int) -> int:
    """Choose a pleasant playback start offset that skips quiet intros without cutting short."""
    snippet_ms = snippet_duration_seconds * 1000
    if duration_ms <= snippet_ms + 5_000:
        return 0

    preferred_offset = min(30_000, duration_ms // 4)
    max_safe_start = max(0, duration_ms - snippet_ms - 2_000)
    return min(preferred_offset, max_safe_start)
