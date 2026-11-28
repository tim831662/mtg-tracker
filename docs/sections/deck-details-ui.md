# Section brief: Deck Details page

Build the Deck Details screen (`/decks/:deckId`) that the navigation already
routes to. The backend endpoint it needs is **already complete and tested** —
this section is frontend work plus tests.

## Current state

- `frontend/src/App.jsx` — `DeckDetails()` (around line 107) renders a
  placeholder panel. It currently only works when navigated to with router
  `state` from the Deck Browser; a direct URL load shows nothing.
- `frontend/src/api.js` — only `getDecks()` exists. Add a `getDeck(id)`.
- The route `decks/:deckId` is already registered in `App.jsx`.

## The contract you consume

`GET /api/decks/{deck_id}` (see `docs/api-contract.md`) returns:

- `id`, `name`, `format`, `archetype` (nullable),
- `cards`: array of `{ name, quantity, zone ("main"|"sideboard"), mana_cost }`
  ordered by zone then name,
- `maindeck_size`, `sideboard_size`: summed quantities per zone,
- `appearances`: array of `{ tournament_id, tournament_name, tournament_date,
  player_id, player_name, final_placement (nullable) }`, most recent first.

Unknown UUIDs return 404. Reference implementation: `api/decks.py`,
`services/decks.py`, `repositories/decks.py`.

## What to build

1. `getDeck(deckId, { signal })` in `api.js`, following `getDecks`'s error
   handling style (throw with status, let the page show a notice).
2. Replace the `DeckDetails` placeholder with a data-fetching component:
   - Header: deck name, format, archetype (or "Unclassified").
   - Two lists or a two-column layout: main deck and sideboard. Show
     `quantity × name`; `mana_cost` is available as original Scryfall text
     (for example `"{2}{R} // {1}{R}"`) if you want to display it — it is
     null for some cards, so treat it as optional.
   - Deck sizes (`maindeck_size` / `sideboard_size`) near each list.
   - Appearances table: event name, date, player, finish
     (`final_placement`, nulls shown as "—").
   - A loading state and a 404/not-found state (direct URL loads must work —
     do not rely on router `state`).
3. Keep the existing visual language: `Panel`, `table-scroll`, `notice`,
   `empty` classes from `styles.css`. No new dependencies.

## Caveats from the real data

- Imported deck names are `"Player (Result)"` strings like
  `"Randall Litman (1st Place)"` — the source has no deck titles. Showing the
  appearances table makes the page useful despite this.
- `archetype` is NULL for every imported deck until
  [`archetype-labels.md`](archetype-labels.md) lands; always render the
  fallback.
- Sideboards are present for all imported decks (15 cards each in the current
  events), so the sideboard column will not be empty.
- A card can appear in both zones with different quantities; the API returns
  one row per zone.

## Verification

- `cd frontend && npm test && npm run build` must pass; extend
  `frontend/src/api.test.js` for `getDeck` (mock `fetch`, assert URL and
  error path) the way the existing tests cover `getDecks`.
- Manual check against real data: load the data (see
  [`../handoff.md`](../handoff.md)), start the backend, browse
  `/decks`, open a deck, and reload the details URL directly. Every Calgary
  deck should show 60/80/81 main cards and a 15-card sideboard.
- Backend is unchanged, so `uv run pytest` needs no new coverage unless you
  want a regression test for `deck_appearances` ordering.
