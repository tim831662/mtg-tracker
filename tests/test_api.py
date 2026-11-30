"""API contract tests for decks, tournaments, and matchup analytics."""

from uuid import UUID

import pytest
from mtg_tracker.models import Deck, TournamentMatch


def test_list_decks(client, seeded):
    body = client.get("/api/decks").json()
    assert body["total"] == 4
    assert len(body["items"]) == 4
    assert {"id", "name", "format", "archetype"} <= set(body["items"][0])
    assert all(isinstance(UUID(deck["id"]), UUID) for deck in body["items"])


def test_list_decks_format_filter(client, seeded):
    body = client.get("/api/decks", params={"format": "Standard"}).json()
    assert body["total"] == 2
    assert all(deck["format"] == "Standard" for deck in body["items"])


def test_list_decks_archetype_filter(client, seeded):
    body = client.get("/api/decks", params={"archetype": "Aggro"}).json()
    assert body["total"] == 1
    assert body["items"][0]["name"] == "Mono Red"


def test_list_decks_pagination(client, seeded):
    body = client.get("/api/decks", params={"limit": 1, "offset": 2}).json()
    assert body["total"] == 4
    assert len(body["items"]) == 1
    assert body["limit"] == 1
    assert body["offset"] == 2


@pytest.mark.parametrize(
    ("term", "deck_name"),
    [(" ReD ", "Mono Red"), ("ALICE", "Mono Red"), ("TEMPO", "Izzet Phoenix")],
)
def test_deck_search_filters_before_pagination(client, term, deck_name):
    response = client.get("/api/decks", params={"q": term, "limit": 1})
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert [deck["name"] for deck in response.json()["items"]] == [deck_name]


def test_deck_search_combines_filters_and_treats_wildcards_literally(client):
    for params in ({"q": "%_"}, {"q": "alice", "format": "Pioneer"}):
        response = client.get("/api/decks", params=params)
        assert response.status_code == 200
        assert response.json()["total"] == 0
        assert response.json()["items"] == []


def test_deck_detail(client, seeded):
    response = client.get(f"/api/decks/{seeded.decks['mono_red']}")
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Mono Red"
    assert body["format"] == "Standard"
    assert body["maindeck_size"] == 4
    assert body["sideboard_size"] == 2
    assert {card["zone"] for card in body["cards"]} == {"main", "sideboard"}
    assert body["appearances"][0]["player_name"] == "Alice"
    assert body["appearances"][0]["final_placement"] == 2


def test_deck_detail_not_found(client, seeded):
    response = client.get("/api/decks/00000000-0000-0000-0000-000000000099")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"]


def test_list_tournaments(client, seeded):
    body = client.get("/api/tournaments").json()
    assert body["total"] == 2
    counts = {item["name"]: item["player_count"] for item in body["items"]}
    assert counts["Standard Showdown"] == 4
    assert counts["Pioneer Preliminary"] == 2
    # Newest first.
    assert body["items"][0]["name"] == "Pioneer Preliminary"


def test_list_tournaments_format_filter(client, seeded):
    body = client.get("/api/tournaments", params={"format": "Pioneer"}).json()
    assert body["total"] == 1
    assert body["items"][0]["name"] == "Pioneer Preliminary"


def test_tournament_detail_standings(client, seeded):
    response = client.get(f"/api/tournaments/{seeded.tournaments['standard']}")
    assert response.status_code == 200
    body = response.json()
    assert body["player_count"] == 4
    placements = [standing["final_placement"] for standing in body["standings"]]
    assert placements == sorted(placements)
    assert body["standings"][0]["player_name"] == "Bob"
    assert body["standings"][0]["deck_name"] == "Azorius Control"
    assert body["date"] == "2024-03-15"
    assert body["standings"][0]["tournament_id"] == body["id"]
    assert "entry_id" not in body["standings"][0]


@pytest.mark.parametrize("path", ["/api/decks/1", "/api/tournaments/1"])
def test_identifiers_must_be_uuids(client, path):
    assert client.get(path).status_code == 422


def test_tournament_detail_not_found(client, seeded):
    assert client.get("/api/tournaments/00000000-0000-0000-0000-000000000099").status_code == 404


def test_analytics_index(client, seeded):
    body = client.get("/api/analytics").json()
    assert body == {"endpoints": ["matchups", "summary", "meta"]}


def test_dashboard_summary(client):
    assert client.get("/api/analytics/summary").json() == {
        "tournament_count": 2,
        "decklist_count": 4,
        "player_count": 6,
        "match_count": 5,
    }
    assert client.get("/api/analytics/summary", params={"format": "Standard"}).json() == {
        "tournament_count": 1,
        "decklist_count": 2,
        "player_count": 4,
        "match_count": 4,
    }
    assert client.get("/api/analytics/summary", params={"format": "Vintage"}).json() == {
        "tournament_count": 0,
        "decklist_count": 0,
        "player_count": 0,
        "match_count": 0,
    }


def test_metagame_includes_unclassified_and_counts_each_distinct_deck(client, session, seeded):
    session.get(Deck, seeded.decks["control"]).archetype = None
    session.commit()
    response = client.get(
        "/api/analytics/meta", params={"tournament_id": seeded.tournaments["standard"]}
    )
    assert response.status_code == 200
    assert response.json() == {
        "items": [
            {"archetype": "Aggro", "deck_count": 1, "share": 0.5},
            {"archetype": "Unclassified", "deck_count": 1, "share": 0.5},
        ]
    }
    assert client.get("/api/analytics/meta", params={"format": "Vintage"}).json() == {"items": []}
    assert client.get("/api/analytics/matchups", params={"format": "Standard"}).json() == {
        "items": []
    }


def test_matchup_win_rates(client, session, seeded):
    session.add(
        TournamentMatch(
            done=True,
            tournament_id=seeded.tournaments["standard"],
            round_num=3,
            player_one_id=seeded.players["Bob"],
            player_two_id=seeded.players["Carol"],
            player_one_wins=2,
            player_two_wins=0,
        )
    )
    session.commit()
    body = client.get("/api/analytics/matchups").json()
    rows = {(row["archetype_a"], row["archetype_b"]): row for row in body["items"]}

    aggro_control = rows[("Aggro", "Control")]
    assert aggro_control["matches_played"] == 5
    assert aggro_control["wins_a"] == 2
    assert aggro_control["wins_b"] == 2
    assert aggro_control["draws"] == 1
    assert aggro_control["win_rate_a"] == 0.4

    # The bye is excluded; the Pioneer pair is included.
    assert set(rows) == {("Aggro", "Control"), ("Midrange", "Tempo")}


def test_matchup_win_rates_format_filter(client, seeded):
    body = client.get("/api/analytics/matchups", params={"format": "Pioneer"}).json()
    assert len(body["items"]) == 1
    row = body["items"][0]
    assert (row["archetype_a"], row["archetype_b"]) == ("Midrange", "Tempo")
    assert row["wins_b"] == 1
    assert row["win_rate_a"] == 0.0


def test_matchup_win_rates_tournament_filter(client, seeded):
    body = client.get(
        "/api/analytics/matchups", params={"tournament_id": seeded.tournaments["standard"]}
    ).json()
    assert len(body["items"]) == 1


def test_matchup_win_rates_min_matches(client, seeded):
    body = client.get("/api/analytics/matchups", params={"min_matches": 4}).json()
    assert [row["matches_played"] for row in body["items"]] == [4]
