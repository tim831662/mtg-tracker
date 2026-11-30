# Current implementation scope

Included: a React frontend with four navigation targets, Dashboard and Deck
Browser layouts, labeled placeholder features, FastAPI database-backed deck and
tournament endpoints, matchup analytics, and the selected 17-table UUID
PostgreSQL schema with ORM mappings, initialization, and a legacy-data
migration.

Card catalog and real tournament data are now imported: a committed Scryfall
snapshot loads 1202 cards into the catalog tables, and the MTG_decklistcache
importer loads events with players, decks, entries, placements, and
deduplicated matches (Calgary Pioneer RC and Ottawa Standard RC so far).
Archetype labels are not populated yet, which the matchup and metagame
analytics depend on.

The remaining feature sections — Dashboard live aggregates, Deck Details UI,
Statistics UI, the remaining analytics endpoints, and archetype labeling —
each have a brief under `docs/sections/`, indexed in `docs/handoff.md`.

Still out of scope: authentication, community submissions, deployment, and
server-side text search.

Use `docs/schema-integration.md` and `docs/api-contract.md` as the current
schema and API references. Older Task 3 implementation/checklist files predate
this integration and carry deprecation banners; do not use them to infer
current feature completion.
