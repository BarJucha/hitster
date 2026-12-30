"""End-to-end API integration tests for Hitster gameplay, playback limits, and history."""

from __future__ import annotations

import httpx

from tests.conftest import FakeSpotifyClient


async def test_health_and_curated_playlists(api_client: httpx.AsyncClient) -> None:
    health = await api_client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    curated = await api_client.get("/api/playlists/curated")
    assert curated.status_code == 200
    curated_items = curated.json()
    assert len(curated_items) >= 1
    assert curated_items[0]["playlist_id"] == "local_greatest_hits"

    # Local curated playlists work WITHOUT calling Spotify /playlists/{id} (even unauthenticated!)
    local_preview = await api_client.post(
        "/api/playlists/preview",
        json={"playlist_ref": "local_greatest_hits"},
    )
    assert local_preview.status_code == 200
    assert local_preview.json()["playable_tracks"] == 140
    assert local_preview.json()["fresh_tracks"] == 140

    # Combined mode merges World + Polish curated playlists without duplicating track definitions
    mix_preview = await api_client.post(
        "/api/playlists/preview",
        json={"playlist_ref": "local_world_and_polish_mix"},
    )
    assert mix_preview.status_code == 200
    assert mix_preview.json()["playable_tracks"] == 236
    assert mix_preview.json()["fresh_tracks"] == 236


async def test_full_turn_lifecycle_anti_spoiler_and_steal(
    authenticated_client: httpx.AsyncClient,
    fake_spotify: FakeSpotifyClient,
) -> None:
    # Deterministically prepare 6 known tracks so we control years
    fake_spotify.tracks = [
        fake_spotify.tracks[0],  # 1975 -> Ania starting card
        fake_spotify.tracks[10],  # 1985 -> Kuba starting card
        fake_spotify.tracks[20],  # 1995 -> Turn 1 song
        fake_spotify.tracks[25],  # 2000 -> Turn 1 after skip
        fake_spotify.tracks[30],  # 2005 -> Turn 2 song
    ]

    create_res = await authenticated_client.post(
        "/api/games",
        json={
            "players": [{"name": "Ania"}, {"name": "Kuba"}],
            "playlist_ref": "37i9dQZF1DX4UtSsGT1Sbe",
            "playlist_source": "curated",
        },
    )
    assert create_res.status_code == 201
    game = create_res.json()
    game_id = game["id"]
    assert len(game["players"]) == 2
    assert game["players"][0]["tokens"] == 2
    assert game["players"][0]["card_count"] == 1
    assert game["turn"]["phase"] == "choose_action"

    # Draw hidden track
    draw_res = await authenticated_client.post(f"/api/games/{game_id}/turn/draw")
    assert draw_res.status_code == 200
    state = draw_res.json()
    assert state["turn"]["phase"] == "listening_and_placing"
    # Anti-spoiler check: hidden track details MUST be None!
    assert state["turn"]["revealed_track"] is None

    # Play snippet 3 times (1 + 2 repeats), 4th attempt must be rejected with 409
    for expected_count in (1, 2, 3):
        play_res = await authenticated_client.post(
            f"/api/games/{game_id}/playback/play",
            json={"device_id": "browser_device_1"},
        )
        assert play_res.status_code == 200
        assert play_res.json()["turn"]["play_count"] == expected_count

    fourth_play = await authenticated_client.post(
        f"/api/games/{game_id}/playback/play",
        json={"device_id": "browser_device_1"},
    )
    assert fourth_play.status_code == 409

    # Skip track for 1 token -> play_count resets to 0
    skip_res = await authenticated_client.post(f"/api/games/{game_id}/turn/skip")
    assert skip_res.status_code == 200
    after_skip = skip_res.json()
    assert after_skip["players"][0]["tokens"] == 1
    assert after_skip["turn"]["play_count"] == 0
    assert after_skip["discarded_cards"] == 1

    # Active player (Ania) has 1 card; suppose she places at slot 0 (wrong if new song > start year)
    ania_start_year = after_skip["players"][0]["timeline"][0]["year"]
    kuba_id = after_skip["players"][1]["id"]

    # Pick wrong slot intentionally so Kuba can steal with the opposite slot!
    # Remaining songs in pool are years >= 1975; find which slot is wrong or test both:
    # Let's place at slot 0 and have Kuba challenge slot 1
    place_res = await authenticated_client.post(
        f"/api/games/{game_id}/turn/place",
        json={"slot_index": 0},
    )
    assert place_res.status_code == 200
    assert place_res.json()["turn"]["phase"] == "challenging"
    assert place_res.json()["turn"]["revealed_track"] is None  # Still spoiler-free!

    ch_res = await authenticated_client.put(
        f"/api/games/{game_id}/turn/challenges",
        json={"challenges": [{"player_id": kuba_id, "slot_index": 1}]},
    )
    assert ch_res.status_code == 200
    assert len(ch_res.json()["turn"]["challenges"]) == 1

    reveal_res = await authenticated_client.post(f"/api/games/{game_id}/turn/reveal")
    assert reveal_res.status_code == 200
    revealed_state = reveal_res.json()
    assert revealed_state["turn"]["phase"] == "revealed"
    revealed_track = revealed_state["turn"]["revealed_track"]
    assert revealed_track is not None

    # Kuba's challenge token MUST be consumed regardless of who won
    kuba_after = next(p for p in revealed_state["players"] if p["id"] == kuba_id)
    assert kuba_after["tokens"] == 1

    if revealed_track["year"] <= ania_start_year:
        assert revealed_state["turn"]["resolution_outcome"] == "active_player_won"
    else:
        assert revealed_state["turn"]["resolution_outcome"] == "challenger_stole"
        assert kuba_after["card_count"] == 2

    # Finish turn and award 1 bonus token to Ania
    ania_id = revealed_state["players"][0]["id"]
    finish_res = await authenticated_client.post(
        f"/api/games/{game_id}/turn/finish",
        json={"bonus_token_player_id": ania_id},
    )
    assert finish_res.status_code == 200
    next_turn_state = finish_res.json()
    assert next_turn_state["turn"]["turn_number"] == 2
    assert next_turn_state["current_player_id"] == kuba_id
    ania_updated = next(p for p in next_turn_state["players"] if p["id"] == ania_id)
    assert ania_updated["tokens"] == 2


async def test_guaranteed_card_purchase_and_anti_repeat_history(
    authenticated_client: httpx.AsyncClient,
    fake_spotify: FakeSpotifyClient,
) -> None:
    fake_spotify.tracks = fake_spotify.tracks[:10]

    # Preview playlist -> all 10 tracks fresh initially
    prev1 = await authenticated_client.post(
        "/api/playlists/preview",
        json={"playlist_ref": "37i9dQZF1DX4UtSsGT1Sbe"},
    )
    assert prev1.status_code == 200
    assert prev1.json()["fresh_tracks"] == 10

    # Game 1 uses 2 starting cards + 1 drawn card = 3 tracks recorded in history
    g1 = (
        await authenticated_client.post(
            "/api/games",
            json={
                "players": [{"name": "Marek"}, {"name": "Ola"}],
                "playlist_ref": "37i9dQZF1DX4UtSsGT1Sbe",
                "playlist_source": "curated",
            },
        )
    ).json()
    g1_start_ids = {
        p["timeline"][0]["spotify_id"] for p in g1["players"]
    }

    await authenticated_client.post(f"/api/games/{g1['id']}/turn/draw")
    await authenticated_client.post(
        f"/api/games/{g1['id']}/turn/place", json={"slot_index": 0}
    )
    rev1 = (
        await authenticated_client.post(f"/api/games/{g1['id']}/turn/reveal")
    ).json()
    g1_used_ids = g1_start_ids | {rev1["turn"]["revealed_track"]["spotify_id"]}

    # Award Marek a bonus token so he reaches 3 tokens (started with 2 + 1 bonus = 3)
    marek_id = g1["players"][0]["id"]
    await authenticated_client.post(
        f"/api/games/{g1['id']}/turn/finish",
        json={"bonus_token_player_id": marek_id},
    )

    # Preview playlist again -> 7 fresh tracks remaining!
    prev2 = await authenticated_client.post(
        "/api/playlists/preview",
        json={"playlist_ref": "37i9dQZF1DX4UtSsGT1Sbe"},
    )
    assert prev2.json()["fresh_tracks"] == 7

    # Start Game 2 on the SAME playlist -> starting cards must not overlap with Game 1's used tracks
    g2 = (
        await authenticated_client.post(
            "/api/games",
            json={
                "players": [{"name": "Marek"}, {"name": "Ola"}],
                "playlist_ref": "37i9dQZF1DX4UtSsGT1Sbe",
                "playlist_source": "curated",
            },
        )
    ).json()
    g2_start_ids = {p["timeline"][0]["spotify_id"] for p in g2["players"]}
    assert g1_used_ids.isdisjoint(g2_start_ids)

    # Back in Game 1: complete Ola's turn quickly so Marek can buy a guaranteed card for 3 tokens
    await authenticated_client.post(f"/api/games/{g1['id']}/turn/draw")
    await authenticated_client.post(
        f"/api/games/{g1['id']}/turn/place", json={"slot_index": 0}
    )
    await authenticated_client.post(f"/api/games/{g1['id']}/turn/reveal")
    await authenticated_client.post(
        f"/api/games/{g1['id']}/turn/finish",
        json={"bonus_token_player_id": None},
    )

    # Now it's Marek's turn with 3 tokens -> draw first, THEN buy guaranteed card before placing!
    draw_before_buy = await authenticated_client.post(f"/api/games/{g1['id']}/turn/draw")
    assert draw_before_buy.status_code == 200
    assert draw_before_buy.json()["turn"]["phase"] == "listening_and_placing"

    buy_res = await authenticated_client.post(f"/api/games/{g1['id']}/turn/buy-card")
    assert buy_res.status_code == 200
    bought_state = buy_res.json()
    assert bought_state["turn"]["phase"] == "guaranteed_revealed"
    assert bought_state["turn"]["resolution_outcome"] == "guaranteed_purchase"
    marek_after_buy = next(p for p in bought_state["players"] if p["id"] == marek_id)
    assert marek_after_buy["tokens"] == 0

    # Reset history -> all 10 tracks become fresh again
    del_res = await authenticated_client.delete("/api/history")
    assert del_res.status_code == 200
    assert del_res.json()["cleared_tracks"] >= 5

    prev3 = await authenticated_client.post(
        "/api/playlists/preview",
        json={"playlist_ref": "37i9dQZF1DX4UtSsGT1Sbe"},
    )
    assert prev3.json()["fresh_tracks"] == 10
