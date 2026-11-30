# Section brief: Dashboard live aggregates

Replace the Dashboard's hardcoded sample numbers with live database
aggregates. This is one small new endpoint plus frontend changes; the recent
tournaments table can use the existing tournament list endpoint unchanged.

## Current state

- `frontend/src/App.jsx` — `Dashboard()` (around line 18) renders three
  summary tiles ("Tournaments 48", "Decklists 1,284", "Matches 3,820"), a
  "Most played deck archetypes" panel from `sampleMeta`, and a recent
  tournaments table from `sampleEvents`. All numbers are imports from
  `frontend/src/sampleData.js`.
- No summary endpoint exists. `GET /api/tournaments` already returns
  `{ items: [...], total }` with `player_count` per event, newest first.

## What to build

1. **Backend** — `GET /api/analytics/summary` (optional `format` filter):
   - `tournament_count`: count of `tournament` rows,
   - `decklist_count`: count of `deck` rows,
   - `player_count`: count of distinct players across `tournamententry`,
   - `match_count`: count of `tournament_match` rows that are complete
     (`done = true`) and have two players — byes are excluded, matching the
     matchup analytics; document the choice in the docstring.
   Follow the existing layering exactly: a query function in
   `repositories/` (or extend `matchups.py`'s repository with a new module),
   logic in `services/analytics.py`, the route in `api/analytics.py`, and a
   Pydantic response model in `schemas/analytics.py`. Add the endpoint name
   to the list returned by `GET /api/analytics`.
2. **Frontend** — fetch the summary on mount and render the three tiles from
   it (labels: Tournaments / Decklists / Players or Matches — your choice,
   but the numbers must come from the API). Replace the sample recent
   tournaments table with `GET /api/tournaments` data (name, date,
   `player_count`). Keep the fallback pattern: on fetch error show the
   notice and the existing sample values, like `DeckBrowser` does.
3. **Docs** — add the endpoint to `docs/api-contract.md`.

## The meta-share panel (do this last or defer)

The "Most played deck archetypes" panel needs `deck.archetype`, which is NULL
for all imported decks until [`archetype-labels.md`](archetype-labels.md)
lands. Until then, either keep the sample panel with its "Sample meta share"
label (honest and shippable), or wire it to the metagame endpoint from
[`analytics-endpoints.md`](analytics-endpoints.md) once both sections exist.
Do not fake it from deck names — imported names are `"Player (Result)"`
strings and would produce a nonsense chart.

## Verification

With the real data loaded (see [`../handoff.md`](../handoff.md)) and both
events imported, the summary endpoint must return exactly:

- no format filter: tournaments 2, decklists 684, distinct players 609,
  finished matches 2891 (1578 Calgary + 1313 Ottawa),
- `format=Pioneer`: tournaments 1, decklists 378, players 378, matches 1578.

Write these as API tests (extend `tests/test_api.py`; the `client` fixture
seeds six synthetic players — assert against that fixture's numbers, then
spot-check the real numbers manually). Also
`uv run ruff check . && uv run ruff format --check . && uv run pytest`, and
`npm test && npm run build` in `frontend/`.

## Out of scope

Authentication, time-series charts, per-format breakdown tiles. Keep the
endpoint one round-trip.
