# Section brief: remaining analytics endpoints

Add three backend analytics resources named in `database/queries/README.md`:
**metagame share**, **player leaderboards**, and **card frequency among
top-8 decklists**. This section is backend/API work only; the Statistics page
consumes whatever is ready.

## Current state

- `backend/mtg_tracker/api/analytics.py` — index endpoint plus
  `/analytics/matchups`.
- `backend/mtg_tracker/services/analytics.py` (`MatchupService`),
  `repositories/matchups.py`, `schemas/analytics.py`.
- `database/queries/matchup_win_rates.sql` is the convention template: bind
  parameters (`:format_filter`, `:tournament_id`, `:min_matches`), a header
  comment documenting how draws, byes, and unfinished matches are treated.

## What to build

For each resource: a repository query, a service method, a Pydantic response
model, a route under the existing `/analytics` router, the endpoint name in
the `GET /api/analytics` index, a matching reviewed SQL file in
`database/queries/`, a section in `docs/api-contract.md`, and API tests.

### 1. Metagame share — `GET /api/analytics/meta`

Parameters: `format` (optional), `tournament_id` (optional UUID). Returns
per-archetype deck counts and share of the field:

```json
{ "items": [
  { "archetype": "Izzet Phoenix", "deck_count": 24,
    "share": 0.0635, "win_rate": 0.5417 }
] }
```

- Group decks by `COALESCE(deck.archetype, deck.title)` (same key the
  matchup endpoint uses) over `tournamententry` in scope.
- `win_rate` is match wins over completed two-player matches involving that
  archetype (exclude byes and unfinished matches, same rules as
  `matchup_win_rates.sql`).
- `share` is rounded to four decimals; sum of shares is approximately 1.

### 2. Player leaderboard — `GET /api/analytics/players`

Parameters: `format` (optional), `min_matches` (default 5). One row per
player across in-scope tournaments:

```json
{ "items": [
  { "player_id": "…", "player_name": "…", "tournaments": 2,
    "matches_played": 19, "wins": 12, "draws": 1, "win_rate": 0.6316,
    "best_placement": 1 }
] }
```

- Count both `playera` and `playerb` participations; a player's match wins
  are the matches where their side has more game wins. Byes do not count as
  matches played. Drawn matches count as played, not won.
- `best_placement` is `MIN(final_placement)` over their entries (null-safe).
- Order by `win_rate` then `matches_played` descending.

### 3. Top-8 card frequency — `GET /api/analytics/cards`

Parameters: `format` (optional), `tournament_id` (optional UUID),
`top_n` (default 8, capped 64), `min_count` (default 1). Card copies across
main decks **and** sideboards of entries with `final_placement <= top_n`:

```json
{ "items": [
  { "card_name": "Fatal Push", "copies": 71, "deck_count": 31,
    "share_of_decks": 0.8158 }
] }
```

- `copies` sums `card_in_deck.amount` over both zones.
- `deck_count` / `share_of_decks` cover decks playing the card at all.
- Join `card` for `title`; order by `copies` descending.

## Caveats from the real data

- Archetypes are NULL until [`archetype-labels.md`](archetype-labels.md)
  lands; the meta endpoint will return one row per deck name until then.
  Build it anyway — it becomes correct the moment labels exist — and say so
  in the endpoint docstring.
- Entries without a placement (none in the current two events, but possible
  in future imports) must be excluded from top-8 counts, not crash them.
- Use `COALESCE`/`NULLIF` patterns from `matchup_win_rates.sql` for
  division; never divide by zero.
- Keep list responses in the shared `{ items, total, ... }` shape where a
  `total` is meaningful, or `{ items }` like matchups if it is not.

## Verification

With the real data loaded (see [`../handoff.md`](../handoff.md)):

- Meta, no filter: shares sum to ~1.0 over 684 entries; `format=Pioneer`
  gives 378 entries in one tournament.
- Players, no filter: 609 players; the 75 who played both events have
  `tournaments = 2`. Total completed two-player matches across all players'
  rows is 2 × 2891 = 5782 participations.
- Cards, Calgary (`tournament_id` of the Calgary tournament), `top_n=8`:
  8 entries in scope (ranks 1–8), 8 sideboards of 15; pick one deck from the
  source file and check a known card's copy count by hand.

Write API tests against the `client` fixture (six synthetic players, see
`tests/conftest.py::seed_sample_data` — it includes a bye and a draw, so
assert they are excluded), and one PostgreSQL test executing each new SQL
file against a migrated schema, mirroring
`test_documented_matchup_sql_runs_on_postgresql` in
`tests/test_migrations_postgres.py`. Finish with
`uv run ruff check . && uv run ruff format --check . && uv run pytest`.

## Out of scope

Time-filtered windows, head-to-head player queries, frontend charts.
