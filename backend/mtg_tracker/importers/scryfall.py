"""Import Scryfall card data into the catalog tables of the 17-table schema.

Card identity (agreed with the tournament importer):
  * ``card.pk_card`` is the Scryfall card ``id`` (a UUID), matching revision
    002, which already adopted Scryfall UUIDs as card primary keys.
  * ``card.title`` is the full Scryfall name, for example
    ``"Bonecrusher Giant // Stomp"``. Decklist names that use only a front
    face (``"Bonecrusher Giant"``) resolve to the same record through the
    unique index on ``upper(title)`` or, for two-faced names, its front part.
  * When an existing row already holds the title under a different primary
    key (for example cards created by older sample imports), the row keeps
    its key and only the catalog fields are updated.

Field mapping:
  * ``mana_cost``/``type_line`` keep Scryfall's original text on ``card``.
  * ``card_mana_cost`` normalizes the *front face* mana cost into the
    schema-branch bitmask: W=1, U=2, B=4, R=8, G=16, C=32. Generic symbols
    (``{2}``, ``{X}``, snow, energy) use 63 ("any"); hybrid and Phyrexian
    symbols OR their color letters together.
  * ``coloridentity`` ORs the same bits over Scryfall's ``color_identity``
    (empty identity is 0).
  * ``mana_production_type`` ORs bits over ``produced_mana``;
    ``mana_production_amount`` counts the mana symbols in the first
    ``Add ...`` clause of the oracle text, or 1 when the amount is variable.
  * ``card_is_type`` lists the front-face types (Scryfall capitalization;
    the schema does not constrain case there) and ``subtype`` the front-face
    subtypes (uppercased, as the check constraint requires).
  * ``keyword`` stores Scryfall's ``keywords`` uppercased.
  * ``rarity`` resolves to the seeded lookup (1 common ... 6 bonus).
  * ``artist`` rows use Scryfall ``artist_ids`` as primary keys; the combined
    ``artist`` string backs up face-level names for multi-artist cards.

CLI:
    python -m mtg_tracker.importers.scryfall fetch EVENT.json [...] -o SNAPSHOT.json
    python -m mtg_tracker.importers.scryfall import SNAPSHOT.json

``fetch`` asks the Scryfall API for every card name appearing in the given
MTG_decklistcache event files and writes the returned card objects to a
snapshot that ``import`` loads. The snapshot is the reproducible source for
catalog loads; re-fetching later may return different printings with
different Scryfall ids.
"""

import argparse
import json
import logging
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from collections.abc import Iterable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.orm import Session

from mtg_tracker.db.session import get_session_factory
from mtg_tracker.models import (
    Artist,
    ArtistWorkedOnCard,
    Card,
    CardIsType,
    CardManaCost,
    Keyword,
    Rarity,
    Subtype,
)

logger = logging.getLogger(__name__)

API_HEADERS = {
    "User-Agent": "mtg-tracker-catalog/1.0",
    "Accept": "application/json",
}
COLLECTION_URL = "https://api.scryfall.com/cards/collection"
NAMED_URL = "https://api.scryfall.com/cards/named"
BATCH_SIZE = 75  # Scryfall's /cards/collection limit per request.
REQUEST_DELAY_SECONDS = 0.15

# Schema-branch mana bitmask. 63 marks generic/"any" mana.
MANA_BITS = {"W": 0x01, "U": 0x02, "B": 0x04, "R": 0x08, "G": 0x10, "C": 0x20}
ANY_MANA = 0x3F

RARITY_IDS = {"common": 1, "uncommon": 2, "rare": 3, "mythic": 4, "special": 5, "bonus": 6}

SYMBOL_PATTERN = re.compile(r"\{([^}]+)\}")
ADD_CLAUSE_PATTERN = re.compile(r"[Aa]dd ([^.]*)\.?")
NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
}


def color_bits(letters: Iterable[str]) -> int:
    """OR the schema-branch bits of the given color letters."""
    bits = 0
    for letter in letters:
        bits |= MANA_BITS.get(letter.upper(), 0)
    return bits


def symbol_bits(symbol: str) -> int:
    """Map one mana symbol such as ``2``, ``R``, ``W/U`` or ``G/W/P`` to a bitmask."""
    if symbol.isdigit():
        return ANY_MANA
    bits = color_bits(symbol.replace("/", ""))
    return bits or ANY_MANA


def front_face(joined: str | None, separator: str = "//") -> str:
    """Return the front face of a Scryfall joined string such as ``A // B``."""
    if not joined:
        return ""
    return joined.split(separator)[0].strip()


def parse_mana_cost(mana_cost: str | None) -> dict[int, int]:
    """Normalize a front-face mana cost into ``{bitmask: amount}``."""
    amounts: Counter[int] = Counter()
    for symbol in SYMBOL_PATTERN.findall(front_face(mana_cost)):
        amounts[symbol_bits(symbol)] += 1
    return dict(amounts)


def split_type_line(type_line: str | None) -> tuple[list[str], list[str]]:
    """Split a front-face type line into (types, subtypes)."""
    front = front_face(type_line)
    if "—" in front:
        types_part, subtypes_part = front.split("—", 1)
    else:
        types_part, subtypes_part = front, ""
    types = [t for t in types_part.split() if t]
    subtypes = [s for s in subtypes_part.split() if s]
    return types, subtypes


def parse_produced_amount(oracle_text: str | None) -> int | None:
    """Count mana produced by the first ``Add ...`` clause, if determinable."""
    if not oracle_text:
        return None
    match = ADD_CLAUSE_PATTERN.search(oracle_text)
    if not match:
        return None
    clause = match.group(1)
    symbols = SYMBOL_PATTERN.findall(clause)
    if symbols:
        return len(symbols)
    for word, value in NUMBER_WORDS.items():
        if re.search(rf"\b{word}\b", clause, re.IGNORECASE):
            return value
    return None


def artist_names(card: dict) -> list[tuple[str, str]]:
    """Pair Scryfall artist ids with names, preferring face-level credits."""
    ids = card.get("artist_ids") or []
    faces = card.get("card_faces") or []
    face_artists = [face.get("artist_id") for face in faces if face.get("artist_id")]
    if len(face_artists) == len(ids) and len(ids) > 1:
        by_id = {face.get("artist_id"): face.get("artist") for face in faces}
        return [(artist_id, by_id.get(artist_id) or "") for artist_id in ids]
    combined = card.get("artist") or ""
    if len(ids) == 1:
        return [(ids[0], combined)]
    split = [name.strip() for name in combined.split("&")]
    if len(split) == len(ids) and all(split):
        return list(zip(ids, split, strict=True))
    return []


def collect_event_card_names(event_paths: Iterable[Path | str]) -> list[str]:
    """Gather every unique card name used by decklistcache event files."""
    names: set[str] = set()
    for raw in event_paths:
        path = Path(raw)
        data = json.loads(path.read_text(encoding="utf-8"))
        for deck in data.get("Decks") or []:
            for entry in deck.get("Mainboard") or []:
                names.add(entry["CardName"])
            for entry in deck.get("Sideboard") or []:
                names.add(entry["CardName"])
    return sorted(names)


def _request_json(url: str, payload: bytes | None = None) -> dict:
    headers = dict(API_HEADERS)
    if payload is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(
        url, data=payload, headers=headers, method="POST" if payload else "GET"
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def fetch_cards(names: Iterable[str]) -> Iterator[dict]:
    """Resolve card names through the Scryfall API, yielding card objects."""
    pending = list(names)
    for start in range(0, len(pending), BATCH_SIZE):
        batch = pending[start : start + BATCH_SIZE]
        body = json.dumps({"identifiers": [{"name": name} for name in batch]}).encode("utf-8")
        result = _request_json(COLLECTION_URL, body)
        yield from result.get("data", [])
        # Split cards and unusual names need the single-card endpoint.
        for missing in result.get("not_found", []):
            url = f"{NAMED_URL}?exact={urllib.parse.quote(missing['name'])}"
            try:
                yield _request_json(url)
            except urllib.error.HTTPError as error:
                raise ValueError(
                    f"Scryfall could not resolve card name {missing['name']!r}"
                ) from error
        time.sleep(REQUEST_DELAY_SECONDS)


def write_snapshot(cards: Iterable[dict], output: Path) -> None:
    """Save card objects with provenance for reproducible catalog loads."""
    snapshot = {
        "source": "scryfall-api",
        "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "cards": list(cards),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with open(output, "w", encoding="utf-8") as handle:
        json.dump(snapshot, handle, ensure_ascii=False)
        handle.write("\n")
    logger.info("Wrote snapshot with %d cards to %s", len(snapshot["cards"]), output)


def read_snapshot(path: Path) -> list[dict]:
    """Read a snapshot written by ``fetch`` or a Scryfall bulk-data array."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and "cards" in data:
        return data["cards"]
    if isinstance(data, list):
        return data
    raise ValueError(f"{path} is neither a snapshot object nor an array of Scryfall cards")


class ScryfallCatalogImporter:
    """Loads Scryfall card objects into the catalog tables."""

    def __init__(self, session: Session):
        self.session = session
        self._rarity_ids = {
            name.lower(): pk for pk, name in session.query(Rarity.id, Rarity.name).all()
        }

    def import_card(self, card: dict) -> Card:
        """Insert or update one Scryfall card object and its child rows."""
        scryfall_id = UUID(card["id"])
        title = card["name"]
        existing = self.session.get(Card, scryfall_id)
        if existing is None:
            existing = (
                self.session.query(Card).filter(func.upper(Card.name) == title.upper()).first()
            )
        if existing is None:
            record = Card(id=scryfall_id, name=title)
            self.session.add(record)
        else:
            if existing.id != scryfall_id:
                logger.warning(
                    "Card %r already exists under primary key %s; updating fields in place",
                    title,
                    existing.id,
                )
            record = existing
            record.name = title

        types, subtypes = split_type_line(card.get("type_line"))
        rarity = self._rarity_ids.get((card.get("rarity") or "").lower())
        if card.get("rarity") and rarity is None:
            raise ValueError(f"Unknown Scryfall rarity {card['rarity']!r} for {title}")

        record.mana_cost = card.get("mana_cost") or None
        record.card_type = card.get("type_line") or None
        record.color_identity = color_bits(card.get("color_identity") or [])
        record.power = card.get("power")
        record.toughness = card.get("toughness")
        record.rarity_id = rarity
        produced = color_bits(card.get("produced_mana") or [])
        record.mana_production_type = produced
        if produced:
            record.mana_production_amount = parse_produced_amount(card.get("oracle_text")) or 1
        else:
            record.mana_production_amount = 0
        record.is_promo = bool(card.get("promo"))
        record.set_code = card.get("set")
        record.description = card.get("oracle_text") or None
        self.session.flush()

        self._replace_children(record, card, types, subtypes)
        return record

    def _replace_children(self, record: Card, card: dict, types: list[str], subtypes: list[str]):
        card_id = record.id
        self.session.query(CardManaCost).filter_by(card_id=card_id).delete()
        for bitmask, amount in parse_mana_cost(card.get("mana_cost")).items():
            self.session.add(CardManaCost(card_id=card_id, mana_type=bitmask, amount=amount))

        self.session.query(CardIsType).filter_by(card_id=card_id).delete()
        for name in types:
            self.session.add(CardIsType(card_id=card_id, name=name))

        self.session.query(Subtype).filter_by(card_id=card_id).delete()
        for name in subtypes:
            self.session.add(Subtype(card_id=card_id, name=name.upper()))

        self.session.query(Keyword).filter_by(card_id=card_id).delete()
        for word in card.get("keywords") or []:
            self.session.add(Keyword(card_id=card_id, word=word.upper()))

        self.session.query(ArtistWorkedOnCard).filter_by(card_id=card_id).delete()
        for artist_id, name in artist_names(card):
            if not name:
                logger.warning("Skipping artist %s of %r without a name", artist_id, card["name"])
                continue
            artist = self.session.get(Artist, UUID(artist_id))
            if artist is None:
                artist = Artist(id=UUID(artist_id), name=name)
                self.session.add(artist)
            elif artist.name != name:
                logger.warning(
                    "Artist %s already stored as %r; keeping the stored name",
                    artist_id,
                    artist.name,
                )
            self.session.add(ArtistWorkedOnCard(card_id=card_id, artist_id=artist.id))

    def run(self, cards: Iterable[dict]) -> dict[str, int]:
        """Import every card object and return simple counts."""
        imported = 0
        for card in cards:
            self.import_card(card)
            imported += 1
            if imported % 250 == 0:
                self.session.flush()
        self.session.commit()
        counts = {
            "cards": self.session.query(Card).count(),
            "artists": self.session.query(Artist).count(),
            "mana_costs": self.session.query(CardManaCost).count(),
            "keywords": self.session.query(Keyword).count(),
            "subtypes": self.session.query(Subtype).count(),
            "types": self.session.query(CardIsType).count(),
        }
        logger.info("Imported %d Scryfall cards; catalog totals: %s", imported, counts)
        return counts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)

    fetch = commands.add_parser("fetch", help="Resolve event card names through the Scryfall API")
    fetch.add_argument("events", type=Path, nargs="+", help="MTG_decklistcache event JSON files")
    fetch.add_argument("-o", "--output", type=Path, required=True, help="Snapshot JSON to write")

    import_parser = commands.add_parser("import", help="Load a snapshot into the catalog tables")
    import_parser.add_argument(
        "snapshot", type=Path, help="Snapshot JSON written by fetch, or bulk data"
    )

    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    if args.command == "fetch":
        names = collect_event_card_names(args.events)
        logger.info("Fetching %d unique card names from Scryfall", len(names))
        write_snapshot(fetch_cards(names), args.output)
        return

    cards = read_snapshot(args.snapshot)
    logger.info("Loading %d cards from %s", len(cards), args.snapshot)
    session_factory = get_session_factory()
    with session_factory() as session:
        ScryfallCatalogImporter(session).run(cards)


if __name__ == "__main__":
    main()
