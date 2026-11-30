# Team handoff: remaining sections

This document indexes the remaining project sections and the briefs for each.
Every brief under `docs/sections/` is self-contained: it states the goal, the
exact files involved, the data contracts and caveats that apply with the real
tournament data, and how to verify the finished work. Read your section's
brief end to end before starting; the caveats come from verified imports of
real events and will save you a debugging session.

## What is already done

- **Schema**: the 17-table UUID PostgreSQL schema is live, with ORM mappings,
  Alembic revisions 001–003, and a standalone initializer
  (`docs/schema-integration.md`).
- **Card catalog and real tournament data** (branch `feat/card-catalog-import`):
  a committed Scryfall snapshot (1202 cards) and two real events imported from
  MTG_decklistcache — Calgary Round 7 RC (Pioneer, 378 players) and Ottawa
  Round 12 RC (Standard, 306 players). Import commands and the verification
  query are in the README and `docs/schema-integration.md`.
- **API**: deck list/detail, tournament list/detail with standings, and
  matchup win rates (`docs/api-contract.md`).
- **Frontend**: app shell, Dashboard and Deck Browser layouts (the Dashboard
  numbers are still sample data), placeholder pages for Deck Details and
  Statistics.

## Section briefs

| Brief | Section | Primarily |
| --- | --- | --- |
| [`sections/deck-details-ui.md`](sections/deck-details-ui.md) | Deck Details page | Frontend |
| [`sections/dashboard-ui.md`](sections/dashboard-ui.md) | Dashboard live aggregates | Frontend + a small endpoint |
| [`sections/statistics-ui.md`](sections/statistics-ui.md) | Tournament & Matchup Statistics page | Frontend |
| [`sections/analytics-endpoints.md`](sections/analytics-endpoints.md) | Metagame share, player leaderboards, top-8 card frequency | Backend/API |
| [`sections/archetype-labels.md`](sections/archetype-labels.md) | Archetype classification for imported decks | Data, unblocks statistics |

The archetype-labels section is a prerequisite for the matchup grid in the
Statistics page and the meta-share panel on the Dashboard; everything else can
proceed in parallel.

## Working with the real data

After normal setup (README), load the catalog and the two events:

```powershell
uv run python -m mtg_tracker.importers.scryfall import database/snapshots/scryfall-cards.json
git clone https://github.com/fbettega/MTG_decklistcache data/mtg_decklistcache
uv run python -m mtg_tracker.importers.decklistcache data/mtg_decklistcache/Tournaments/MTGmelee/2024/11/16/calgary-round-7-regional-championship-pioneer-124117-2024-11-16.json data/mtg_decklistcache/Tournaments/MTGmelee/2026/05/16/ottawa-round-12-regional-championship-standard-416522-2026-05-16.json
```

Reference numbers for checking your work against a loaded database
(the SQL behind each is `database/queries/verify_calgary_rc.sql`):

| Measure | Calgary (Pioneer) | Ottawa (Standard) |
| --- | --- | --- |
| Players / decks / entries | 378 each | 306 each |
| Matches (after dedup) | 1601 | 1334 |
| Byes / unfinished | 5 / 18 | 9 / 12 |
| Rounds | 16 (13 swiss + playoffs at 14–16) | 17 swiss |
| Main deck sizes | 60:357, 61:1, 80:17, 81:3 | 60:300, 61:5, 62:1 |
| Sideboard sizes | 15:378 | 15:306 |

Both events together: 609 distinct players (75 played both), 684 decks, 684
entries, 1202 catalog cards. Formats present are exactly `Pioneer` and
`Standard`.

## Shared conventions

- Layers: routers (HTTP validation) → services (business logic) →
  repositories (SQL). API response models are Pydantic, separate from ORM
  models. Match these when adding endpoints (`backend/mtg_tracker/api/`,
  `services/`, `repositories/`, `schemas/`).
- List responses are `{ "items": [...], "total": n, "limit": 20, "offset": 0 }`;
  IDs are UUID strings; dates are `YYYY-MM-DD`.
- SQL for analytics goes in `database/queries/` with bind parameters and a
  comment documenting how draws, byes, and unfinished matches are treated;
  the portable version lives in `repositories/`.
- Tests: API contract tests go in `tests/test_api.py` style (fixtures in
  `tests/conftest.py`); run `uv run ruff check .`,
  `uv run ruff format --check .`, and `uv run pytest` before committing.
  With `TEST_DATABASE_URL` set, the same suite exercises PostgreSQL.
- Frontend: plain React + CSS in `frontend/src/`, API calls in `api.js`
  mirroring `docs/api-contract.md`, no new UI frameworks.
- The importer CLIs are idempotent; re-running them is always safe.

## Superseded files

The `TASK3_*.md`, `TASK3_*.txt`, and `README_TASK3.md` files in the repository
root document the original normalized-JSON sample importer and predate the
current schema. Do not use them to infer current state; each now carries a
deprecation banner pointing here.
