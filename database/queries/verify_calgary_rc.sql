-- Verification checks for the imported Calgary Round 7 Regional Championship
-- (Pioneer, 2024-11-16, melee.gg tournament 124117, 378 players).
--
-- Every expected value below was computed independently from the source file
-- data/mtg_decklistcache/Tournaments/MTGmelee/2024/11/16/
-- calgary-round-7-regional-championship-pioneer-124117-2024-11-16.json by
--   python -m mtg_tracker.importers.decklistcache --stats <file>
-- The importer derives them without touching the database, so agreement here
-- means the import preserved the source, not that it copied its own output.
--
-- Matching rules the numbers encode:
--   * players/decks/entries: one decklist per player; players deduplicated
--     case-insensitively by name, so the entry count equals distinct players.
--   * matches: deduplicated on (round, player pair) because the source lists
--     unfinished and drawn matches once per participant (31 duplicate rows).
--     Byes (opponent "-") count as matches without playerb.
--   * finished: winner decided (unequal game scores) or three games reported;
--     byes and unfinished matches are excluded.
--   * rounds: swiss rounds 1-13, then Quarterfinals=14, Semifinals=15, Finals=16.
--   * deck sizes: SUM(quantity) per zone; a card in both zones counts in each.
--   * standings: final_placement from the source standings ranks, which are
--     contiguous 1..378 with no gaps or ties.
--
-- Run after loading the catalog snapshot and the event import:
--   psql "$DATABASE_URL" -f database/queries/verify_calgary_rc.sql
-- Every row must show ok = t.

WITH params AS (
    SELECT 'calgary-round-7-regional-championship-pioneer-124117-2024-11-16'
        ::text AS source_id
),
tournament_id AS (
    SELECT t.pk_tournament AS tid FROM tournament t, params p WHERE t.id = p.source_id
),
deck_sizes AS (
    SELECT e.deck,
        COALESCE(SUM(c.amount) FILTER (WHERE c.zone = 'main'), 0) AS main_cards,
        COALESCE(SUM(c.amount) FILTER (WHERE c.zone = 'sideboard'), 0) AS side_cards
    FROM tournamententry e
    JOIN tournament_id t ON e.tournament = t.tid
    LEFT JOIN card_in_deck c ON c.deck = e.deck
    GROUP BY e.deck
),
rounds AS (
    SELECT m.round, COUNT(*) AS matches
    FROM tournament_match m, tournament_id t
    WHERE m.tournament = t.tid
    GROUP BY m.round
),
per_round_expected(round, matches) AS (
    VALUES (1, 189), (2, 189), (3, 188), (4, 182), (5, 172), (6, 155),
           (7, 133), (8, 111), (9, 65), (10, 62), (11, 56), (12, 49),
           (13, 43), (14, 4), (15, 2), (16, 1)
),
checks(name, expected, actual) AS (
    SELECT 'players', 378,
        (SELECT COUNT(DISTINCT e.player) FROM tournamententry e, tournament_id t
         WHERE e.tournament = t.tid)
    UNION ALL
    SELECT 'decks', 378,
        (SELECT COUNT(DISTINCT e.deck) FROM tournamententry e, tournament_id t
         WHERE e.tournament = t.tid)
    UNION ALL
    SELECT 'entries', 378,
        (SELECT COUNT(*) FROM tournamententry e, tournament_id t WHERE e.tournament = t.tid)
    UNION ALL
    SELECT 'entries_with_standing', 378,
        (SELECT COUNT(*) FROM tournamententry e, tournament_id t
         WHERE e.tournament = t.tid AND e.placement IS NOT NULL)
    UNION ALL
    SELECT 'standings_contiguous_1_to_378', 378,
        (SELECT COUNT(DISTINCT e.placement) FROM tournamententry e, tournament_id t
         WHERE e.tournament = t.tid)
    UNION ALL
    SELECT 'matches', 1601,
        (SELECT COUNT(*) FROM tournament_match m, tournament_id t WHERE m.tournament = t.tid)
    UNION ALL
    SELECT 'byes', 5,
        (SELECT COUNT(*) FROM tournament_match m, tournament_id t
         WHERE m.tournament = t.tid AND m.playerb IS NULL)
    UNION ALL
    SELECT 'finished_non_bye_matches', 1578,
        (SELECT COUNT(*) FROM tournament_match m, tournament_id t
         WHERE m.tournament = t.tid AND m.done AND m.playerb IS NOT NULL)
    UNION ALL
    SELECT 'unfinished_matches', 18,
        (SELECT COUNT(*) FROM tournament_match m, tournament_id t
         WHERE m.tournament = t.tid AND NOT m.done)
    UNION ALL
    SELECT 'distinct_rounds', 16,
        (SELECT COUNT(*) FROM rounds)
    UNION ALL
    SELECT 'decks_with_60_main', 357,
        (SELECT COUNT(*) FROM deck_sizes WHERE main_cards = 60)
    UNION ALL
    SELECT 'decks_with_61_main', 1,
        (SELECT COUNT(*) FROM deck_sizes WHERE main_cards = 61)
    UNION ALL
    SELECT 'decks_with_80_main', 17,
        (SELECT COUNT(*) FROM deck_sizes WHERE main_cards = 80)
    UNION ALL
    SELECT 'decks_with_81_main', 3,
        (SELECT COUNT(*) FROM deck_sizes WHERE main_cards = 81)
    UNION ALL
    SELECT 'decks_with_15_sideboard', 378,
        (SELECT COUNT(*) FROM deck_sizes WHERE side_cards = 15)
    UNION ALL
    SELECT 'main_cards_total', 23084,
        (SELECT SUM(main_cards) FROM deck_sizes)
    UNION ALL
    SELECT 'sideboard_cards_total', 5670,
        (SELECT SUM(side_cards) FROM deck_sizes)
)
SELECT name, expected, actual, expected = actual AS ok FROM checks
UNION ALL
SELECT 'per_round_counts', p.matches, COALESCE(r.matches, 0), p.matches = COALESCE(r.matches, 0)
FROM per_round_expected p
LEFT JOIN rounds r ON r.round = p.round
ORDER BY name;
