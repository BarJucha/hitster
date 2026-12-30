"""Unit tests for Spotify playlist ID extraction, track parsing, and snippet offsets."""

from __future__ import annotations

import pytest

from hitster.domain.exceptions import DomainValidationError
from hitster.spotify.parser import (
    compute_snippet_start_ms,
    extract_playlist_id,
    parse_release_year,
    parse_spotify_track_item,
)


@pytest.mark.parametrize(
    ("raw", "expected_id"),
    [
        ("37i9dQZF1DX4UtSsGT1Sbe", "37i9dQZF1DX4UtSsGT1Sbe"),
        ("spotify:playlist:37i9dQZF1DX4UtSsGT1Sbe", "37i9dQZF1DX4UtSsGT1Sbe"),
        (
            "https://open.spotify.com/playlist/37i9dQZF1DX4UtSsGT1Sbe?si=abc123",
            "37i9dQZF1DX4UtSsGT1Sbe",
        ),
        (
            "https://open.spotify.com/intl-pl/playlist/37i9dQZF1DX4UtSsGT1Sbe",
            "37i9dQZF1DX4UtSsGT1Sbe",
        ),
    ],
)
def test_extract_playlist_id_valid(raw: str, expected_id: str) -> None:
    assert extract_playlist_id(raw) == expected_id


@pytest.mark.parametrize(
    "invalid_input",
    [
        "",
        "https://evil.example.com/playlist/37i9dQZF1DX4UtSsGT1Sbe",
        "https://open.spotify.com/track/37i9dQZF1DX4UtSsGT1Sbe",
        "short_id",
        "../../etc/passwd",
    ],
)
def test_extract_playlist_id_rejects_invalid(invalid_input: str) -> None:
    with pytest.raises(DomainValidationError):
        extract_playlist_id(invalid_input)


def test_parse_release_year() -> None:
    assert parse_release_year("1984-10-12") == 1984
    assert parse_release_year("2021") == 2021
    assert parse_release_year("") is None
    assert parse_release_year("1750") is None


def test_parse_spotify_track_item_filters_and_parses() -> None:
    valid_raw = {
        "is_local": False,
        "track": {
            "id": "track12345678901",
            "uri": "spotify:track:track12345678901",
            "name": "Take On Me",
            "type": "track",
            "is_local": False,
            "is_playable": True,
            "duration_ms": 225_000,
            "artists": [{"name": "a-ha"}],
            "album": {"release_date": "1985-06-01"},
        },
    }
    parsed = parse_spotify_track_item(valid_raw)
    assert parsed is not None
    assert parsed.title == "Take On Me"
    assert parsed.artist == "a-ha"
    assert parsed.release_year == 1985

    # Supports new 2026 `/playlists/{id}/items` schema (`item` key) as well
    parsed_new_schema = parse_spotify_track_item({"is_local": False, "item": valid_raw["track"]})
    assert parsed_new_schema is not None
    assert parsed_new_schema.title == "Take On Me"

    # Local or unplayable items return None
    assert parse_spotify_track_item({"is_local": True, "track": valid_raw["track"]}) is None
    unplayable = {"is_local": False, "track": {**valid_raw["track"], "is_playable": False}}  # type: ignore[dict-item]
    assert parse_spotify_track_item(unplayable) is None


def test_compute_snippet_start_ms() -> None:
    assert compute_snippet_start_ms(25_000, 30) == 0
    offset = compute_snippet_start_ms(200_000, 30)
    assert 0 < offset <= 30_000
