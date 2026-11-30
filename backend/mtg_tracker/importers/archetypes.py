"""Apply curated labels to imported decklists by their source IDs."""

import argparse
import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from mtg_tracker.db.session import get_session_factory
from mtg_tracker.models import Deck


def apply_labels(session: Session, labels: dict[str, str]) -> tuple[int, int]:
    """Return the number of matching and newly labeled decks."""
    decks = session.scalars(select(Deck).where(Deck.source_id.in_(labels))).all()
    changed = 0
    for deck in decks:
        if deck.archetype is None:
            deck.archetype = labels[deck.source_id]
            changed += 1
    return len(decks), changed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mapping", type=Path, help="JSON object mapping deck source IDs to labels")
    args = parser.parse_args()
    labels = json.loads(args.mapping.read_text(encoding="utf-8"))
    if not isinstance(labels, dict) or any(
        not isinstance(label, str) or not label.strip() or len(label) > 255
        for label in labels.values()
    ):
        parser.error("the mapping must contain nonblank archetype labels up to 255 characters")

    session_factory = get_session_factory()
    with session_factory.begin() as session:
        matched, changed = apply_labels(session, labels)
    print(f"Matched {matched}/{len(labels)} decklists and assigned {changed} archetype labels.")


if __name__ == "__main__":
    main()
