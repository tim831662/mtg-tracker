"""Dashboard totals, metagame share, and matchup win rates."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from mtg_tracker.db.session import get_session
from mtg_tracker.schemas.analytics import ArchetypeShareList, DashboardSummary, MatchupWinRateList
from mtg_tracker.services.analytics import AnalyticsService, MatchupService

router = APIRouter(prefix="/analytics", tags=["analytics"])

SessionDep = Annotated[Session, Depends(get_session)]


@router.get("")
def analytics_index() -> dict[str, list[str]]:
    """List the available analytics resources."""
    return {"endpoints": ["matchups", "summary", "meta"]}


@router.get("/summary", response_model=DashboardSummary)
def dashboard_summary(session: SessionDep, format: str | None = None) -> DashboardSummary:
    """Count events, decklists, distinct entrants, and completed non-bye matches."""
    return AnalyticsService.summary(session, format_filter=format)


@router.get("/meta", response_model=ArchetypeShareList)
def metagame_share(
    session: SessionDep, format: str | None = None, tournament_id: UUID | None = None
) -> ArchetypeShareList:
    """Break down decklists by archetype, including an Unclassified bucket."""
    items = AnalyticsService.metagame(session, format_filter=format, tournament_id=tournament_id)
    return ArchetypeShareList(items=items)


@router.get("/matchups", response_model=MatchupWinRateList)
def matchup_win_rates(
    session: SessionDep,
    format: Annotated[str | None, Query(description="Filter by format, e.g. Standard")] = None,
    tournament_id: Annotated[UUID | None, Query(description="Restrict to one tournament")] = None,
    min_matches: Annotated[
        int, Query(ge=1, description="Exclude archetype pairs with fewer matches")
    ] = 1,
) -> MatchupWinRateList:
    """Matchup win rates by archetype pair, most-played pairs first.

    Complete matches between two labeled decks count, including draws.
    Archetype names determine the order, so both player orders share a row.
    """
    items = MatchupService.matchup_win_rates(
        session, format_filter=format, tournament_id=tournament_id, min_matches=min_matches
    )
    return MatchupWinRateList(items=items)
