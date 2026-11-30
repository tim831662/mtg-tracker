-- PostgreSQL matchup query for the selected schema.
-- Only completed, non-bye matches with two labeled decks count. Equal game scores
-- are a draw. Order distinct archetypes by name and swap game scores with them.
-- Bind :format_filter (text or NULL), :tournament_id (UUID or NULL), :min_matches.
WITH ordered_matches AS (
    SELECT
        LEAST(da.archetype, db.archetype) AS archetype_a,
        GREATEST(da.archetype, db.archetype) AS archetype_b,
        CASE WHEN da.archetype <= db.archetype THEN m.wina ELSE m.winb END AS score_a,
        CASE WHEN da.archetype <= db.archetype THEN m.winb ELSE m.wina END AS score_b
    FROM tournament_match m
    JOIN tournamententry ea ON ea.player = m.playera AND ea.tournament = m.tournament
    JOIN tournamententry eb ON eb.player = m.playerb AND eb.tournament = m.tournament
    JOIN deck da ON da.pk_deck = ea.deck
    JOIN deck db ON db.pk_deck = eb.deck
    JOIN tournament t ON t.pk_tournament = m.tournament
    JOIN format f ON f.pk_format = t.format
    WHERE m.done = TRUE AND m.playerb IS NOT NULL
      AND da.archetype IS NOT NULL AND db.archetype IS NOT NULL
      AND (CAST(:format_filter AS TEXT) IS NULL OR f.name_format = :format_filter)
      AND (CAST(:tournament_id AS UUID) IS NULL OR t.pk_tournament = :tournament_id)
), matchups AS (
    SELECT archetype_a, archetype_b, COUNT(*) AS matches_played,
        COUNT(*) FILTER (WHERE score_a > score_b) AS wins_a,
        COUNT(*) FILTER (WHERE score_b > score_a) AS wins_b,
        COUNT(*) FILTER (WHERE score_a = score_b) AS draws
    FROM ordered_matches
    GROUP BY archetype_a, archetype_b
    HAVING COUNT(*) >= :min_matches
)
SELECT *, ROUND(wins_a::numeric / NULLIF(matches_played, 0), 4) AS win_rate_a
FROM matchups
ORDER BY matches_played DESC, archetype_a, archetype_b;
