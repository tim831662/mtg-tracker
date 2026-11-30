# Scryfall card snapshots

`scryfall-cards.json` holds the Scryfall card objects for every card name used
by the imported tournament decklists (1202 cards across the Calgary Pioneer RC
and Ottawa Standard RC). It is committed so a fresh database can load the
catalog offline and reproduce identical rows; re-fetching from the API may
return different printings with different Scryfall ids.

Format: `{"source": "scryfall-api", "fetched_at": <ISO timestamp>,
"cards": [<Scryfall card object>, ...]}`.

## Load it

Requires the migrations to be applied (see the README setup):

```powershell
uv run python -m mtg_tracker.importers.scryfall import database/snapshots/scryfall-cards.json
```

The import is idempotent: re-running updates catalog fields in place and
replaces each card's child rows (mana costs, types, subtypes, keywords,
artists) without duplicating them.

## Regenerate it

Only needed when importing events that use cards missing from this snapshot.
The MTG_decklistcache clone lives outside version control under
`data/mtg_decklistcache` (see its README):

```powershell
git clone https://github.com/fbettega/MTG_decklistcache data/mtg_decklistcache
uv run python -m mtg_tracker.importers.scryfall fetch <event.json> [<event.json> ...] `
  -o database/snapshots/scryfall-cards.json
```

`fetch` resolves names through `POST /cards/collection` (75 names per request)
and falls back to `GET /cards/named?exact=` for split and multi-face cards,
which the collection endpoint does not find by name.
