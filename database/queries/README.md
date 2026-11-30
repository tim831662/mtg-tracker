# Analytical SQL

Reviewed PostgreSQL queries.

| File | Purpose |
| --- | --- |
| `matchup_win_rates.sql` | Win rates for completed matches between labeled decks, aggregated by archetype pair. Binds `:format_filter`, `:tournament_id`, and `:min_matches`. [Calgary verification](../../docs/calgary-matchup-verification.md) |
| `verify_calgary_rc.sql` | Import verification for the Calgary Round 7 Regional Championship (Pioneer, 2024-11-16). Compares database-derived counts against values computed independently from the source file by `python -m mtg_tracker.importers.decklistcache --stats`. Run with `psql "$DATABASE_URL" -f database/queries/verify_calgary_rc.sql`; every row must show `ok = t`. |

The verification query documents how it treats byes (matches without `playerb`),
duplicate source rows (deduplicated on round and player pair), unfinished matches
(`done = false`), playoff rounds (numbered after the swiss rounds), and deck
sizes (`SUM(quantity)` per zone).
