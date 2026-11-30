"""Importer behavior for the Scryfall catalog and decklistcache event files.

The fixtures mirror the real source shapes: Scryfall card objects (including
two-faced and split cards) and MTG_decklistcache event JSON. The Calgary and
Ottawa verification numbers live in database/queries/verify_calgary_rc.sql
because their source files stay outside version control under data/.
"""

import json
from uuid import UUID

import pytest
from mtg_tracker.importers.archetypes import apply_labels
from mtg_tracker.importers.decklistcache import DecklistcacheImporter, collect_stats
from mtg_tracker.importers.scryfall import ScryfallCatalogImporter, parse_mana_cost
from mtg_tracker.models import (
    Artist,
    Card,
    CardInDeck,
    CardManaCost,
    Deck,
    Keyword,
    Player,
    Subtype,
    TournamentEntry,
    TournamentMatch,
)
from sqlalchemy import func

BOLT_ID = UUID("00000000-0000-0000-0000-000000000001")
GIANT_ID = UUID("b5b71cd2-de35-451f-b16e-2e3936169407")  # Bonecrusher Giant // Stomp
WEAR_ID = UUID("e01cc65a-0e38-4f41-b9ed-796ef0355d0b")  # Wear // Tear
PANCOAST_ID = UUID("89cc9475-dda2-4d13-bf88-54b92867a25c")

# Minimal Scryfall card objects covering the three shapes the importer must
# handle: a plain card, an adventure card with two faces, and a split card.
CATALOG_CARDS = [
    {
        "id": str(BOLT_ID),
        "name": "Lightning Bolt",
        "mana_cost": "{R}",
        "type_line": "Instant",
        "color_identity": ["R"],
        "power": None,
        "toughness": None,
        "rarity": "common",
        "produced_mana": None,
        "promo": False,
        "set": "ltr",
        "oracle_text": "Lightning Bolt deals 3 damage to any target.",
        "keywords": [],
        "artist_ids": [str(PANCOAST_ID)],
        "artist": "Ryan Pancoast",
    },
    {
        "id": str(GIANT_ID),
        "name": "Bonecrusher Giant // Stomp",
        "mana_cost": "{2}{R} // {1}{R}",
        "type_line": "Creature — Giant // Instant — Adventure",
        "color_identity": ["R"],
        "power": "4",
        "toughness": "3",
        "rarity": "rare",
        "produced_mana": None,
        "promo": False,
        "set": "eld",
        "oracle_text": None,
        "keywords": [],
        "artist_ids": [str(PANCOAST_ID)],
        "artist": "Ryan Pancoast",
        "card_faces": [
            {
                "name": "Bonecrusher Giant",
                "mana_cost": "{2}{R}",
                "type_line": "Creature — Giant",
                "artist": "Ryan Pancoast",
                "artist_id": str(PANCOAST_ID),
                "oracle_text": None,
                "produced_mana": None,
            },
            {
                "name": "Stomp",
                "mana_cost": "{1}{R}",
                "type_line": "Instant — Adventure",
                "artist": "Ryan Pancoast",
                "artist_id": str(PANCOAST_ID),
                "oracle_text": None,
                "produced_mana": None,
            },
        ],
    },
    {
        "id": str(WEAR_ID),
        "name": "Wear // Tear",
        "mana_cost": "{1}{R} // {W}",
        "type_line": "Instant // Instant",
        "color_identity": ["R", "W"],
        "power": None,
        "toughness": None,
        "rarity": "uncommon",
        "produced_mana": None,
        "promo": False,
        "set": "moc",
        "oracle_text": None,
        "keywords": ["Fuse"],
        "artist_ids": [str(PANCOAST_ID)],
        "artist": "Ryan Pancoast",
    },
]


def seed_rarities(session):
    from mtg_tracker.models import Rarity

    session.add_all(
        [
            Rarity(id=1, name="common"),
            Rarity(id=2, name="uncommon"),
            Rarity(id=3, name="rare"),
            Rarity(id=4, name="mythic"),
            Rarity(id=5, name="special"),
            Rarity(id=6, name="bonus"),
        ]
    )
    session.commit()


@pytest.fixture
def catalog(session):
    seed_rarities(session)
    ScryfallCatalogImporter(session).run(CATALOG_CARDS)
    return session


def mini_event(path, *, carol_name="Carol"):
    """Write a small decklistcache event covering every import rule.

    Expected after import: 3 players, 3 decks, 4 matches (one per (round, pair)
    — the source lists the unfinished Round 2 match once per participant), one
    bye, one unfinished match, Quarterfinals numbered after the two swiss
    rounds, and placements from the standings.
    """
    event = {
        "Tournament": {
            "Name": "Mini Open",
            "Date": "2026-01-10T12:00:00",
            "Formats": "Pioneer",
            "Uri": "https://example.com/t/1",
        },
        "Decks": [
            {
                "Player": "Alice",
                "Result": "1st Place",
                "AnchorUri": "https://example.com/d/1",
                "Mainboard": [
                    {"CardName": "Bonecrusher Giant", "Count": 2},
                    {"CardName": "Lightning Bolt", "Count": 4},
                ],
                "Sideboard": [{"CardName": "Wear // Tear", "Count": 1}],
            },
            {
                "Player": "Bob",
                "Result": "3rd Place",
                "AnchorUri": "https://example.com/d/2",
                "Mainboard": [{"CardName": "Bonecrusher Giant", "Count": 4}],
                "Sideboard": [],
            },
            {
                "Player": carol_name,
                "Result": "2nd Place",
                "AnchorUri": "https://example.com/d/3",
                "Mainboard": [{"CardName": "Lightning Bolt", "Count": 3}],
                "Sideboard": [],
            },
        ],
        "Rounds": [
            {
                "RoundName": "Round 1",
                "Matches": [
                    {"Player1": "Alice", "Player2": "Bob", "Result": "2-1-0"},
                    # Same match from Bob's side; must be dropped as a duplicate.
                    {"Player1": "Bob", "Player2": "Alice", "Result": "1-2-0"},
                ],
            },
            {
                "RoundName": "Round 2",
                "Matches": [
                    # Bye: playerb is NULL with winb = 0 and draws = 0.
                    {"Player1": carol_name, "Player2": "-", "Result": "2-0-0"},
                    # Unfinished drawn match listed once per participant.
                    {"Player1": "Alice", "Player2": "Bob", "Result": "1-1-0"},
                    {"Player1": "Bob", "Player2": "Alice", "Result": "1-1-0"},
                ],
            },
            {
                "RoundName": "Quarterfinals",
                "Matches": [{"Player1": "Alice", "Player2": carol_name, "Result": "2-0-0"}],
            },
        ],
        "Standings": [
            {"Rank": 1, "Player": "Alice"},
            {"Rank": 2, "Player": carol_name},
            {"Rank": 3, "Player": "Bob"},
        ],
    }
    path.write_text(json.dumps(event), encoding="utf-8")
    return path


class TestScryfallImporter:
    def test_creates_catalog_rows_from_card_objects(self, catalog):
        bolt = catalog.get(Card, BOLT_ID)
        assert bolt.name == "Lightning Bolt"
        assert bolt.mana_cost == "{R}"
        assert bolt.color_identity == 0x08  # R
        assert bolt.rarity_id == 1
        assert bolt.power is None

        giant = catalog.get(Card, GIANT_ID)
        assert giant.name == "Bonecrusher Giant // Stomp"
        assert giant.power == "4"
        # Front face {2}{R}: one generic (any) plus one red.
        costs = {
            (row.mana_type, row.amount)
            for row in catalog.query(CardManaCost).filter_by(card_id=GIANT_ID)
        }
        assert costs == {(0x3F, 1), (0x08, 1)}

        wear = catalog.get(Card, WEAR_ID)
        assert wear.color_identity == 0x08 | 0x01  # R | W
        keywords = {row.word for row in catalog.query(Keyword).filter_by(card_id=WEAR_ID)}
        assert keywords == {"FUSE"}  # Check constraint: uppercase.
        subtypes = {row.name for row in catalog.query(Subtype).filter_by(card_id=GIANT_ID)}
        assert subtypes == {"GIANT"}

    def test_artist_rows_and_links(self, catalog):
        from mtg_tracker.models import ArtistWorkedOnCard

        artist = catalog.get(Artist, PANCOAST_ID)
        assert artist.name == "Ryan Pancoast"
        links = {row.card_id for row in catalog.query(ArtistWorkedOnCard)}
        assert links == {BOLT_ID, GIANT_ID, WEAR_ID}

    def test_import_is_idempotent(self, catalog):
        before = {
            table: catalog.query(table).count()
            for table in (Card, CardManaCost, Keyword, Subtype, Artist)
        }
        ScryfallCatalogImporter(catalog).run(CATALOG_CARDS)
        after = {
            table: catalog.query(table).count()
            for table in (Card, CardManaCost, Keyword, Subtype, Artist)
        }
        assert before == after

    def test_existing_title_keeps_its_primary_key(self, catalog):
        """A re-import under a different Scryfall id must not duplicate a title."""
        rebolt = dict(CATALOG_CARDS[0], id="00000000-0000-0000-0000-0000000000ff")
        ScryfallCatalogImporter(catalog).run([rebolt])
        assert catalog.query(Card).filter(func.upper(Card.name) == "LIGHTNING BOLT").count() == 1


class TestManaCostParsing:
    def test_symbols(self):
        assert parse_mana_cost("{2}{R}") == {0x3F: 1, 0x08: 1}
        assert parse_mana_cost("{W/U}{W/U}") == {0x03: 2}  # Hybrid ORs its colors.
        assert parse_mana_cost("{G/W/P}") == {0x11: 1}  # Phyrexian counts once.
        assert parse_mana_cost(None) == {}
        # Split cards contribute only the front face's cost.
        assert parse_mana_cost("{1}{R} // {W}") == {0x3F: 1, 0x08: 1}


class TestDecklistcacheImporter:
    def test_source_stats_derive_expected_numbers(self, tmp_path):
        stats = collect_stats(mini_event(tmp_path / "mini.json"))
        assert stats.players == 3
        assert stats.decks == 3
        assert stats.matches == 4  # 31-row style duplicates dropped.
        assert stats.duplicate_rows == 2
        assert stats.byes == 1
        assert stats.unfinished == 1
        assert stats.finished == 2
        assert stats.per_round == {
            "Round 1": 1,
            "Round 2": 2,
            "Quarterfinals": 1,
        }
        assert stats.main_sizes == {6: 1, 4: 1, 3: 1}
        assert stats.side_sizes == {1: 1, 0: 2}
        assert stats.unique_cards == 3

    def test_event_import_matches_source_stats(self, session, catalog, tmp_path):
        importer = DecklistcacheImporter(session)
        stats = importer.run(mini_event(tmp_path / "mini.json"))

        matches = (
            session.query(TournamentMatch)
            .order_by(TournamentMatch.round_num, TournamentMatch.player_one_wins)
            .all()
        )
        assert len(matches) == stats.matches == 4

        bye = next(m for m in matches if m.player_two_id is None)
        player = session.get(Player, bye.player_one_id)
        assert player.name == "Carol"
        assert bye.done is True

        unfinished = next(m for m in matches if not m.done)
        assert (unfinished.player_one_wins, unfinished.player_two_wins) == (1, 1)
        assert unfinished.round_num == 2

        playoff = next(m for m in matches if m.round_num == 3)
        winner_id = (
            playoff.player_one_id
            if playoff.player_one_wins > playoff.player_two_wins
            else playoff.player_two_id
        )
        assert session.get(Player, winner_id).name == "Alice"
        assert playoff.done is True

        # Canonical order with scores swapped to match.
        for match in matches:
            if match.player_two_id is not None:
                assert match.player_one_id > match.player_two_id

        placements = {
            entry.player.name: entry.final_placement for entry in session.query(TournamentEntry)
        }
        assert placements == {"Alice": 1, "Bob": 3, "Carol": 2}

    def test_event_import_is_idempotent(self, session, catalog, tmp_path):
        path = mini_event(tmp_path / "mini.json")
        importer = DecklistcacheImporter(session)
        importer.run(path)
        counts = {
            "players": session.query(Player).count(),
            "matches": session.query(TournamentMatch).count(),
            "deck_cards": session.query(CardInDeck).count(),
            "entries": session.query(TournamentEntry).count(),
        }
        importer.run(path)
        assert {
            "players": session.query(Player).count(),
            "matches": session.query(TournamentMatch).count(),
            "deck_cards": session.query(CardInDeck).count(),
            "entries": session.query(TournamentEntry).count(),
        } == counts

    def test_players_deduplicated_across_events_by_case(self, session, catalog, tmp_path):
        importer = DecklistcacheImporter(session)
        importer.run(mini_event(tmp_path / "a.json", carol_name="Carol"))
        importer.run(mini_event(tmp_path / "b.json", carol_name="carol"))
        assert session.query(Player).filter(func.upper(Player.name) == "CAROL").count() == 1

    def test_decklist_card_names_resolve_against_catalog(self, session, catalog, tmp_path):
        importer = DecklistcacheImporter(session)
        importer.run(mini_event(tmp_path / "mini.json"))
        cards = {row.card_id for row in session.query(CardInDeck)}
        assert cards == {GIANT_ID, BOLT_ID, WEAR_ID}

    def test_missing_catalog_card_is_refused(self, session, catalog, tmp_path):
        path = mini_event(tmp_path / "mini.json")
        event = json.loads(path.read_text(encoding="utf-8"))
        event["Decks"][0]["Mainboard"].append({"CardName": "Black Lotus", "Count": 1})
        path.write_text(json.dumps(event), encoding="utf-8")
        with pytest.raises(ValueError, match="Black Lotus"):
            DecklistcacheImporter(session).run(path)
        # The failed event must not leave rows behind.
        assert session.query(TournamentMatch).count() == 0
        assert session.query(TournamentEntry).count() == 0

    def test_repeated_player_names_refused(self, session, catalog, tmp_path):
        path = mini_event(tmp_path / "mini.json")
        event = json.loads(path.read_text(encoding="utf-8"))
        event["Decks"][2]["Player"] = "Alice"
        path.write_text(json.dumps(event), encoding="utf-8")
        with pytest.raises(ValueError, match="repeated player"):
            DecklistcacheImporter(session).run(path)


def test_archetype_labels_match_source_ids_and_preserve_existing_labels(session, seeded):
    deck = session.get(Deck, seeded.decks["phoenix"])
    deck.source_id = "curated"
    deck.archetype = None
    existing = session.get(Deck, seeded.decks["control"])
    existing.source_id = "existing"
    session.flush()

    labels = {"curated": "Izzet Phoenix", "existing": "Different", "missing": "No match"}
    assert apply_labels(session, labels) == (2, 1)
    session.commit()
    assert deck.archetype == "Izzet Phoenix"
    assert existing.archetype == "Control"
    assert apply_labels(session, labels) == (2, 0)
