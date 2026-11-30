"""Import MTG_decklistcache tournament files into the 17-table schema.

Source format (https://github.com/fbettega/MTG_decklistcache): one JSON file
per event with ``Tournament``, ``Decks``, ``Rounds``, and ``Standings``
sections. The importer is idempotent: tournaments, players, decks, and entries
are matched by their source identifiers or names, and a deck's card rows and a
tournament's matches are replaced on re-import.

Mapping rules:

* ``tournament.source_id`` is the event file's stem (it embeds the source
  site, event id, and date). ``num_rounds`` counts the round sections in the
  file; playoff rounds follow the swiss rounds.
* Players are deduplicated case-insensitively by name (decklistcache has no
  player ids). Each decklist becomes one deck keyed by its ``AnchorUri``.
  Duplicate player names inside one event are refused: the schema allows only
  one entry per (player, tournament).
* Deck cards must already exist in the catalog (import the Scryfall snapshot
  first). Names resolve case-insensitively against ``card.title`` and, for
  two-faced cards, the front part of the title.
* ``final_placement`` comes from the standings rank when the player has one.
* Match rows are deduplicated on (round, pair): the source lists unfinished
  and drawn matches once per participant. Byes (``Player2`` of ``"-"``)
  become matches without ``playerb``, always with ``winb = 0`` and
  ``draws = 0`` as the schema requires. A match is ``done`` when a winner is
  decided (unequal game scores) or a full three games were reported; the
  schema's analytics ignore unfinished matches and byes.
* Rounds named ``Quarterfinals``/``Semifinals``/``Finals`` are numbered
  after the last swiss round. Participants are stored in the schema's
  canonical ``playera > playerb`` UUID order with the game scores swapped
  to match.

CLI:
    python -m mtg_tracker.importers.decklistcache EVENT.json [EVENT.json ...]
    python -m mtg_tracker.importers.decklistcache --stats EVENT.json [...]
"""

import argparse
import json
import logging
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from sqlalchemy import func
from sqlalchemy.orm import Session

from mtg_tracker.db.session import get_session_factory
from mtg_tracker.models import (
    Card,
    CardInDeck,
    Deck,
    Format,
    Player,
    Tournament,
    TournamentEntry,
    TournamentMatch,
)

logger = logging.getLogger(__name__)

BYE_MARKERS = (None, "", "-")
ROUND_PATTERN = re.compile(r"^Round (\d+)$")
PLAYOFF_ROUNDS = {"Quarterfinals": 1, "Semifinals": 2, "Finals": 3}
RESULT_PATTERN = re.compile(r"^(\d+)-(\d+)-(\d+)$")


@dataclass
class SourceStats:
    """Numbers derived from a decklistcache file for verification."""

    name: str
    source_id: str
    format: str
    date: str
    players: int = 0
    decks: int = 0
    entries: int = 0
    raw_match_rows: int = 0
    matches: int = 0
    duplicate_rows: int = 0
    byes: int = 0
    finished: int = 0
    unfinished: int = 0
    main_total: int = 0
    sideboard_total: int = 0
    unique_cards: int = 0
    per_round: dict[str, int] = field(default_factory=dict)
    main_sizes: dict[int, int] = field(default_factory=dict)
    side_sizes: dict[int, int] = field(default_factory=dict)


def parse_result(result: str | None) -> tuple[int, int, int]:
    """Parse a ``wins-losses-draws`` result string from the player-one view."""
    if not result:
        return 0, 0, 0
    match = RESULT_PATTERN.match(result.strip())
    if not match:
        raise ValueError(f"Unrecognized match result {result!r}")
    return int(match[1]), int(match[2]), int(match[3])


def round_number(name: str, swiss_rounds: int) -> int:
    """Map a round name to its number; playoffs follow the swiss rounds."""
    swiss = ROUND_PATTERN.match(name)
    if swiss:
        return int(swiss[1])
    if name in PLAYOFF_ROUNDS:
        return swiss_rounds + PLAYOFF_ROUNDS[name]
    raise ValueError(f"Unrecognized round name {name!r}")


def is_done(wins_a: int, wins_b: int, draws: int) -> bool:
    """A match is complete when decided or a full three games were reported."""
    return wins_a != wins_b or wins_a + wins_b + draws >= 3


def distinct_matches(rounds: list[dict]) -> tuple[list[tuple[str, dict]], int]:
    """Drop rows the source lists once per participant.

    Returns the surviving (round name, match) rows in file order and the
    number of dropped duplicate rows.
    """
    seen: set = set()
    kept: list[tuple[str, dict]] = []
    duplicates = 0
    for round_ in rounds:
        name = round_["RoundName"]
        for match in round_["Matches"]:
            player_two = match["Player2"]
            if player_two in BYE_MARKERS:
                key = (name, match["Player1"])
            else:
                key = (name, tuple(sorted((match["Player1"], player_two))))
            if key in seen:
                duplicates += 1
                continue
            seen.add(key)
            kept.append((name, match))
    return kept, duplicates


def collect_stats(path: Path) -> SourceStats:
    """Compute verifiable source numbers without touching the database."""
    data = json.loads(path.read_text(encoding="utf-8"))
    info = data["Tournament"]
    decks = data.get("Decks") or []
    rounds_ = data.get("Rounds") or []

    stats = SourceStats(
        name=info["Name"],
        source_id=path.stem,
        format=info.get("Formats") or "Unknown",
        date=datetime.fromisoformat(info["Date"]).date().isoformat(),
    )
    stats.decks = len(decks)
    stats.players = len({deck["Player"] for deck in decks})
    stats.entries = stats.players  # one entry per decklist player

    names = Counter(deck["Player"] for deck in decks)
    repeated = [name for name, count in names.items() if count > 1]
    if repeated:
        raise ValueError(f"{path.name}: repeated player names need one entry each: {repeated}")

    main_sizes: Counter[int] = Counter()
    side_sizes: Counter[int] = Counter()
    unique_cards: set[str] = set()
    for deck in decks:
        main = sum(entry["Count"] for entry in deck["Mainboard"])
        side = sum(entry["Count"] for entry in deck.get("Sideboard") or [])
        main_sizes[main] += 1
        side_sizes[side] += 1
        stats.main_total += main
        stats.sideboard_total += side
        for entry in deck["Mainboard"] + (deck.get("Sideboard") or []):
            unique_cards.add(entry["CardName"])
    stats.main_sizes = dict(main_sizes)
    stats.side_sizes = dict(side_sizes)
    stats.unique_cards = len(unique_cards)

    kept, duplicates = distinct_matches(rounds_)
    stats.raw_match_rows = sum(len(round_["Matches"]) for round_ in rounds_)
    stats.duplicate_rows = duplicates
    stats.matches = len(kept)
    per_round: Counter[str] = Counter()
    for name, match in kept:
        per_round[name] += 1
        wins_a, wins_b, draws = parse_result(match.get("Result"))
        if match["Player2"] in BYE_MARKERS:
            stats.byes += 1
        elif is_done(wins_a, wins_b, draws):
            stats.finished += 1
        else:
            stats.unfinished += 1
    stats.per_round = dict(per_round)
    return stats


class DecklistcacheImporter:
    """Loads one decklistcache event file into the database."""

    def __init__(self, session: Session):
        self.session = session
        self._card_ids = self._load_card_index()

    def _load_card_index(self) -> dict[str, object]:
        """Index catalog cards by upper title and upper front-face title."""
        index: dict[str, object] = {}
        for card_id, title in self.session.query(Card.id, Card.name).all():
            index.setdefault(title.upper(), card_id)
            index.setdefault(title.split(" // ")[0].upper(), card_id)
        return index

    def resolve_card(self, name: str):
        """Map a decklist card name to its catalog record (see module docs)."""
        card_id = self._card_ids.get(name.upper())
        if card_id is None:
            raise ValueError(
                f"Card {name!r} is not in the catalog; import the Scryfall snapshot first "
                "(python -m mtg_tracker.importers.scryfall fetch/import)."
            )
        return card_id

    def get_format(self, name: str) -> Format:
        """Resolve the normalized format row, creating it when missing."""
        cleaned = (name or "").strip() or "Unknown"
        existing = (
            self.session.query(Format).filter(func.upper(Format.name) == cleaned.upper()).first()
        )
        if existing:
            return existing
        record = Format(name=cleaned)
        self.session.add(record)
        self.session.flush()
        return record

    def get_player(self, name: str) -> Player:
        """Resolve a player by case-insensitive name, creating when missing."""
        existing = (
            self.session.query(Player).filter(func.upper(Player.name) == name.upper()).first()
        )
        if existing:
            return existing
        record = Player(name=name)
        self.session.add(record)
        self.session.flush()
        return record

    def run(self, path: Path) -> SourceStats:
        """Import one event file; returns the source numbers for checks."""
        stats = collect_stats(path)
        data = json.loads(path.read_text(encoding="utf-8"))
        try:
            self._import_event(data, path, stats)
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        logger.info(
            "Imported %s: %d players, %d decks, %d matches (%d byes, %d unfinished)",
            stats.name,
            stats.players,
            stats.decks,
            stats.matches,
            stats.byes,
            stats.unfinished,
        )
        return stats

    def _import_event(self, data: dict, path: Path, stats: SourceStats) -> None:
        info = data["Tournament"]
        # Resolve the format first: get_format flushes, and a pending
        # Tournament insert would violate its NOT NULL format column.
        format_rule = self.get_format(info.get("Formats"))
        tournament = self.session.query(Tournament).filter_by(source_id=stats.source_id).first()
        if tournament is None:
            tournament = Tournament(
                source_id=stats.source_id,
                name=info["Name"],
                date=datetime.fromisoformat(info["Date"]).date(),
                source_url=info.get("Uri"),
                num_rounds=len(data.get("Rounds") or []),
                format_rule=format_rule,
            )
            self.session.add(tournament)
            self.session.flush()
        else:
            tournament.name = info["Name"]
            tournament.date = datetime.fromisoformat(info["Date"]).date()
            tournament.source_url = info.get("Uri")
            tournament.num_rounds = len(data.get("Rounds") or [])
            tournament.format_rule = format_rule

        standings = {s["Player"]: s for s in data.get("Standings") or []}
        for deck_data in data.get("Decks") or []:
            player = self.get_player(deck_data["Player"])
            deck = self._import_deck(deck_data, tournament)
            entry = self.session.get(TournamentEntry, (player.id, tournament.id))
            if entry is None:
                entry = TournamentEntry(player_id=player.id, tournament_id=tournament.id)
                self.session.add(entry)
            entry.deck_id = deck.id
            rank = standings.get(deck_data["Player"], {}).get("Rank")
            entry.final_placement = rank

        self.session.flush()
        self._import_matches(data, tournament, stats)

    def _import_deck(self, deck_data: dict, tournament: Tournament) -> Deck:
        source_id = deck_data.get("AnchorUri") or f"{tournament.source_id}:{deck_data['Player']}"
        title = f"{deck_data['Player']} ({deck_data.get('Result') or 'decklist'})"[:64]
        deck = self.session.query(Deck).filter_by(source_id=source_id).first()
        if deck is None:
            deck = Deck(source_id=source_id, name=title, format_rule=tournament.format_rule)
            self.session.add(deck)
            self.session.flush()
        else:
            deck.name = title
            deck.format_rule = tournament.format_rule

        # Replace card rows so re-imports stay idempotent.
        self.session.query(CardInDeck).filter_by(deck_id=deck.id).delete()
        for zone, entries in (
            ("main", deck_data.get("Mainboard") or []),
            ("sideboard", deck_data.get("Sideboard") or []),
        ):
            for entry in entries:
                self.session.add(
                    CardInDeck(
                        deck_id=deck.id,
                        card_id=self.resolve_card(entry["CardName"]),
                        zone=zone,
                        quantity=entry["Count"],
                    )
                )
        return deck

    def _import_matches(self, data: dict, tournament: Tournament, stats: SourceStats) -> None:
        rounds_ = data.get("Rounds") or []
        swiss_rounds = sum(1 for round_ in rounds_ if ROUND_PATTERN.match(round_["RoundName"]))
        kept, _duplicates = distinct_matches(rounds_)

        # Matches have no source ids; replace the tournament's rows wholesale.
        self.session.query(TournamentMatch).filter_by(tournament_id=tournament.id).delete()

        players = {player.name.upper(): player for player in self.session.query(Player).all()}
        for round_name, match in kept:
            wins_a, wins_b, draws = parse_result(match.get("Result"))
            player_one = players[match["Player1"].upper()]
            player_two = None
            if match["Player2"] not in BYE_MARKERS:
                player_two = players[match["Player2"].upper()]

            a, b = player_one, player_two
            if b is not None and a.id < b.id:
                a, b = b, a
                wins_a, wins_b = wins_b, wins_a
            if b is None:
                # Byes must satisfy the schema's bye_valid check.
                wins_b, draws = 0, 0

            self.session.add(
                TournamentMatch(
                    tournament_id=tournament.id,
                    round_num=round_number(round_name, swiss_rounds),
                    player_one_id=a.id,
                    player_two_id=b.id if b else None,
                    player_one_wins=wins_a,
                    player_two_wins=wins_b,
                    draws=draws,
                    done=b is None or is_done(wins_a, wins_b, draws),
                )
            )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("events", type=Path, nargs="+", help="Decklistcache event JSON files")
    parser.add_argument(
        "--stats",
        action="store_true",
        help="Print the source-derived numbers instead of importing",
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    if args.stats:
        for path in args.events:
            stats = collect_stats(path)
            print(f"{stats.name} ({stats.source_id})")
            for key, value in stats.__dict__.items():
                if key in ("name", "source_id"):
                    continue
                print(f"  {key}: {value}")
        return

    session_factory = get_session_factory()
    with session_factory() as session:
        importer = DecklistcacheImporter(session)
        for path in args.events:
            importer.run(path)


if __name__ == "__main__":
    main()
