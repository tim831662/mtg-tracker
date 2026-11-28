# Section brief: Tournament & Matchup Statistics page

Build the Statistics screen (`/tournaments`), which is currently two
placeholder panels: "Final standings" and "Matchup win rates". Both backend
endpoints you need **already exist and are tested**; this section is frontend
work. The matchup grid becomes meaningful only after
[`archetype-labels.md`](archetype-labels.md) — read that caveat before
promising the matchup panel.

## Current state

- `frontend/src/App.jsx` — `Statistics()` (around line 117) renders the two
  placeholder panels.
- `frontend/src/api.js` — no tournament or analytics calls exist yet.

## The contracts you consume

- `GET /api/tournaments?format=&limit=&offset=` — list, newest first, items
  with `id`, `name`, `format`, `date` (`YYYY-MM-DD`), `location` (nullable),
  `num_rounds`, `player_count`.
- `GET /api/tournaments/{tournament_id}` — those fields plus `standings`:
  rows ordered by `final_placement` (nulls last) with `player_id`,
  `player_name`, `deck_id`, `deck_name`, `archetype` (nullable), `seed`,
  `final_placement`.
- `GET /api/analytics/matchups?format=&tournament_id=&min_matches=` —
  `{ items: [...] }`, each item `archetype_a`, `archetype_b`,
  `matches_played`, `wins_a`, `wins_b`, `draws`, `win_rate_a` (0–1, four
  decimals). Only completed two-player matches count; byes and unfinished
  matches are excluded; drawn matches count in `matches_played` but neither
  side's wins. **Rows are directional** — A/B follows canonical player UUID
  order, not archetype order, so the same archetype pair can appear in both
  directions.

Full definitions: `docs/api-contract.md`; implementations:
`api/tournaments.py`, `api/analytics.py`, `repositories/matchups.py`.

## What to build

1. API client functions in `api.js`: `getTournaments({ format, signal })`,
   `getTournament(id, { signal })`, `getMatchups({ format, tournamentId,
   minMatches, signal })`, following `getDecks`'s style.
2. **Standings panel**: a tournament picker (a select fed by
   `getTournaments`, newest first) and, for the selected tournament, a
   standings table: rank, player, deck name, archetype (or
   "Unclassified"), finish. Use the existing `Panel`/`table-scroll` classes.
3. **Matchup panel**: fetch matchups with a `minMatches` filter (start at 5
   so the table is not enormous) and render a table sorted by
   `matches_played` descending. Merge the two directions of a pair into one
   row (e.g. "Aggro vs Control — 12 matches, 55% / 45%") or clearly label
   directional rows; document your choice in a code comment. Handle the
   no-archetype case below before polishing this panel.
4. Loading, error, and empty states for both panels, matching the notice
   pattern used in `DeckBrowser`.

## Caveats from the real data

- **Archetypes are NULL for imported decks.** The matchup endpoint groups by
  `COALESCE(archetype, deck.title)`, so until archetype labels exist every
  deck is its own "archetype": Calgary alone yields hundreds of one-match
  pairs. Ship the standings panel first — it is fully usable now — and gate
  or defer the matchup grid on [`archetype-labels.md`](archetype-labels.md).
- Imported deck names are `"Player (Result)"` strings; the standings table
  will read "1. Randall Litman — Randall Litman (1st Place)". That is the
  data we have; showing archetype once labeled improves it.
- Calgary standings are ranks 1–378 with no gaps (verify your nulls-last
  ordering does not hide them); Ottawa is 1–306.
- The format filter should offer only formats that exist in the data
  (`Pioneer`, `Standard`) — either hardcode those two or derive the list
  from `getTournaments` items.

## Verification

- `cd frontend && npm test && npm run build`; extend `api.test.js` for the
  three new client functions.
- Manual check with real data loaded (see [`../handoff.md`](../handoff.md)):
  select the Calgary tournament — 378 standings rows, rank 1 is the player
  named in the event's winning deck. With `minMatches=5` and no labels, the
  matchup panel should show few or zero rows (each synthetic "archetype" is
  one deck); after archetype labeling it should show real pairs.
- Backend is unchanged; no new pytest coverage is required.
