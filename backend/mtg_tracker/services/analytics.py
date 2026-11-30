"""Matchup and metagame analytics business logic."""

from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from mtg_tracker.repositories.analytics import AnalyticsRepository
from mtg_tracker.repositories.matchups import MatchupRepository
from mtg_tracker.schemas.analytics import ArchetypeShare, DashboardSummary


class AnalyticsService:
    @staticmethod
    def summary(session: Session, format_filter: str | None = None) -> DashboardSummary:
        return DashboardSummary(**AnalyticsRepository.summary(session, format_filter))

    @staticmethod
    def metagame(
        session: Session, *, format_filter: str | None = None, tournament_id: UUID | None = None
    ) -> list[ArchetypeShare]:
        rows = AnalyticsRepository.archetype_counts(
            session, format_filter=format_filter, tournament_id=tournament_id
        )
        total = sum(row.deck_count for row in rows)
        return [
            ArchetypeShare(
                archetype=row.archetype,
                deck_count=row.deck_count,
                share=round(row.deck_count / total, 4),
            )
            for row in rows
        ]


class MatchupService:
    """Business logic for matchup win-rate analytics."""

    @staticmethod
    def matchup_win_rates(
        session: Session,
        *,
        format_filter: str | None = None,
        tournament_id: UUID | None = None,
        min_matches: int = 1,
    ) -> list[dict]:
        """Return one win-rate row per archetype pair.

        Byes (matches without an opponent) are excluded by the repository
        query. Drawn matches count toward matches_played but toward neither
        side's wins, so win_rate_a = wins_a / matches_played.
        """
        rows = MatchupRepository.matchup_rows(
            session,
            format_filter=format_filter,
            tournament_id=tournament_id,
            min_matches=min_matches,
        )
        results = []
        for row in rows:
            matches_played = row.matches_played
            wins_a = row.wins_a
            win_rate_a = (Decimal(wins_a) / matches_played).quantize(
                Decimal("0.0001"), rounding=ROUND_HALF_UP
            )
            results.append(
                {
                    "archetype_a": row.archetype_a,
                    "archetype_b": row.archetype_b,
                    "matches_played": matches_played,
                    "wins_a": wins_a,
                    "wins_b": row.wins_b,
                    "draws": row.draws,
                    "win_rate_a": float(win_rate_a),
                }
            )
        return results
