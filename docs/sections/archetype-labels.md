# Section brief: archetype labels for imported decks

Every deck imported from MTG_decklistcache has `deck.archetype = NULL`,
because the source publishes raw decklists with no classification. The
matchup and metagame analytics group by `COALESCE(archetype, title)`, so
without labels each deck is its own "archetype" and those features degrade to
noise. This section supplies labels; it unblocks the matchup grid in
[`statistics-ui.md`](statistics-ui.md) and the meta-share panel in
[`dashboard-ui.md`](dashboard-ui.md).

## Current state

- `deck.archetype` is `VARCHAR(255)`, nullable (`models/tournament.py`).
- No labeling code exists. The decklistcache importer
  (`importers/decklistcache.py`) never sets it, deliberately: labeling is a
  curation step, not part of loading.
- 684 decks across the two imported events (378 Calgary, 306 Ottawa).

## What to build

A small, idempotent CLI that assigns `deck.archetype` from a committed
mapping, plus the mapping itself. Suggested shape:

1. **Mapping file** — `database/seeds/archetypes.json` (the seeds directory
   is the established home for committed curation data):

   ```json
   {
     "by_anchor_uri": {
       "https://melee.gg/Decklist/View/450658": "Rakdos Midrange"
     },
     "by_card_signature": [
       { "archetype": "Izzet Phoenix", "all_of": ["Arclight Phoenix", "Brazen Borrower"],
         "any_of": ["Consider", "Quick-Draw Teammate"] },
       { "archetype": "Mono Red Aggro", "any_of": ["Monastery Swiftspear", "Goblin Chainwhirler"] }
     ]
   }
   ```

   `by_anchor_uri` wins (exact deck); `by_card_signature` classifies by
   main-deck contents (`all_of` required, `any_of` at least one). Evaluate
   signatures in file order; first match wins; unmatched decks stay NULL.
2. **CLI** — `python -m mtg_tracker.importers.archetypes
   database/seeds/archetypes.json [--dry-run]`. Load the mapping, iterate
   decks (optionally `--format Pioneer`), set `archetype`, commit. Re-running
   must be safe and not fight manual edits: only overwrite when the new value
   differs, and print a per-archetype summary. `--dry-run` prints the
   assignments without writing.
3. **Tests** — mirror `tests/test_importers.py`: signature matching
   (all_of/any_of precedence), anchor-URI precedence, idempotency, and
   unmatched decks left NULL.

## Suggested approach for the mapping content

Real Pioneer/Standard archetype names come from the events' coverage; do not
invent a taxonomy. A workable v1: derive candidate archetypes from
color identity plus the most distinguishing cards, aim to cover the top of
the standings first (players will look at winners), and accept "Unclassified"
for the tail. A partial mapping that is honest beats a fabricated complete
one; report coverage in the CLI summary (for example
"214/378 Calgary decks labeled").

Card names in signatures must match `card.title` exactly as decklists do
(`"Bonecrusher Giant"` matches `"Bonecrusher Giant // Stomp"` — resolution
rules are in `docs/schema-integration.md`).

## Verification

- `uv run pytest tests/test_importers.py` (extended) and the full
  `ruff check` / `ruff format --check` / `pytest` gate.
- With real data loaded (see [`../handoff.md`](../handoff.md)): run the CLI,
  then `GET /api/analytics/matchups?min_matches=5` must return real
  archetype pairs instead of per-deck rows, and
  `SELECT COUNT(*) FROM deck WHERE archetype IS NULL` should match the
  reported unmatched count.
- Re-run the decklistcache importer afterwards and confirm it does not clear
  labels (it updates `name`/`format` fields only — if you change that, keep
  it true).

## Out of scope

ML classification, editing labels through the API, per-format unique
constraints on archetype names.
