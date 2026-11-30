"""Database aggregates for the dashboard and metagame breakdown."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mtg_tracker.models import Deck, Format, Tournament, TournamentEntry, TournamentMatch


class AnalyticsRepository:
    @staticmethod
    def summary(session: Session, format_filter: str | None = None) -> dict:
        tournaments = select(Tournament.id)
        decks = select(func.count(Deck.id))
        players = select(func.count(TournamentEntry.player_id.distinct()))
        matches = select(func.count(TournamentMatch.id)).where(
            TournamentMatch.done.is_(True), TournamentMatch.player_two_id.is_not(None)
        )
        if format_filter:
            tournaments = tournaments.where(
                Tournament.format_rule.has(Format.name == format_filter)
            )
            decks = decks.where(Deck.format_rule.has(Format.name == format_filter))
            players = players.where(TournamentEntry.tournament_id.in_(tournaments))
            matches = matches.where(TournamentMatch.tournament_id.in_(tournaments))

        tournament_count = select(func.count()).select_from(tournaments.subquery())
        statement = select(
            tournament_count.scalar_subquery().label("tournament_count"),
            decks.scalar_subquery().label("decklist_count"),
            players.scalar_subquery().label("player_count"),
            matches.scalar_subquery().label("match_count"),
        )
        return dict(session.execute(statement).mappings().one())

    @staticmethod
    def archetype_counts(
        session: Session, *, format_filter: str | None = None, tournament_id: UUID | None = None
    ) -> list:
        archetype = func.coalesce(Deck.archetype, "Unclassified")
        deck_count = func.count(Deck.id)
        statement = select(archetype.label("archetype"), deck_count.label("deck_count"))
        if format_filter:
            statement = statement.where(Deck.format_rule.has(Format.name == format_filter))
        if tournament_id:
            event_decks = select(TournamentEntry.deck_id).where(
                TournamentEntry.tournament_id == tournament_id
            )
            statement = statement.where(Deck.id.in_(event_decks))

        return session.execute(
            statement.group_by(archetype).order_by(deck_count.desc(), archetype)
        ).all()
