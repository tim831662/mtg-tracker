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
The dashboard summary, metagame share, database-wide deck search, and combined
matchup rates are available. The curated label command covers the published
Calgary top eight. Additional decks can be labeled by their source IDs.

The open follow-ups include Deck Details navigation and broader label coverage.
The [handoff](handoff.md) indexes the original implementation briefs.

Authentication, community submissions, and deployment are outside the project scope.

Use `docs/schema-integration.md` and `docs/api-contract.md` as the current
schema and API references. Older Task 3 implementation/checklist files predate
this integration and carry deprecation banners; do not use them to infer
current feature completion.
