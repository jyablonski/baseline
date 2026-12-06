from __future__ import annotations

import re
from uuid import UUID

from baseline_analytics.queries import fold_accents
from sqlalchemy.orm import Session

from queries.players import (
    BACK_TO_BACK_STATS,
    COMPARE_STAT_COLUMNS,
    HEAD_TO_HEAD_LOGS,
    LIST_GAME_LOGS_COUNT,
    LIST_PLAYER_VALUE,
    LIST_PLAYERS_COUNT,
    LIST_SEASON_STATS,
    LIST_SEASON_STATS_COUNT,
    PLAYER_BY_ID,
    PLAYER_EXISTS,
    PLAYER_NAME,
    PLAYER_TREND,
    PLAYERS_BY_IDS,
    compare_players_stmt,
    list_game_logs_stmt,
    list_players_stmt,
    trend_from_row,
)

__all__ = ["COMPARE_STAT_COLUMNS", "PlayersRepository"]


# The same characters LIST_PLAYERS strips from full_name_ascii. Matching on
# letters, digits and spaces lets "oneale" (the /players/royce-oneale slug's
# search) find "O'Neale", and drops ILIKE's own % and _ from the query.
_NOT_SEARCHABLE = re.compile(r"[^A-Za-z0-9 ]")


def _search_pattern(search: str | None) -> str | None:
    if not search:
        return None
    term = _NOT_SEARCHABLE.sub("", fold_accents(search))
    return f"%{term}%" if term else None


class PlayersRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def player_exists(self, player_id: UUID) -> bool:
        row = self.db.execute(PLAYER_EXISTS, {"player_id": player_id}).first()
        return row is not None

    def list_players(
        self,
        *,
        search: str | None,
        active: bool | None,
        team_id: UUID | None = None,
        season: str | None = None,
        sort: str = "name",
        position: str | None = None,
        played: bool | None = None,
        limit: int,
        offset: int,
    ) -> tuple[int, list[dict]]:
        search_pattern = _search_pattern(search)
        params = {
            "search": search_pattern,
            "active": active,
            "team_id": team_id,
            "season": season,
            "position": position,
            "played": played,
            # The Trending sort lists up / down players only, in the count too.
            "trending": sort == "trend",
            "limit": limit,
            "offset": offset,
        }
        total = self.db.execute(LIST_PLAYERS_COUNT, params).scalar_one()
        rows = self.db.execute(list_players_stmt(sort), params)
        return int(total), [dict(row._mapping) for row in rows]

    def list_player_value(self, season: str | None = None) -> list[dict]:
        rows = self.db.execute(LIST_PLAYER_VALUE, {"season": season})
        return [dict(row._mapping) for row in rows]

    def get_player(self, player_id: UUID) -> dict | None:
        row = (
            self.db.execute(PLAYER_BY_ID, {"player_id": player_id, "season": None})
            .mappings()
            .first()
        )
        return dict(row) if row is not None else None

    def get_player_trend(self, player_id: UUID) -> dict | None:
        row = self.db.execute(PLAYER_TREND, {"player_id": player_id}).mappings().first()
        return trend_from_row(dict(row)) if row is not None else None

    def compare_players(
        self, player_ids: list[UUID], order_column: str, season: str | None = None
    ) -> list[dict]:
        stmt = compare_players_stmt(order_column)
        params = {"player_ids": player_ids, "season": season}
        return [dict(row._mapping) for row in self.db.execute(stmt, params)]

    def list_players_by_ids(self, player_ids: list[UUID]) -> list[dict]:
        return [
            dict(row._mapping)
            for row in self.db.execute(PLAYERS_BY_IDS, {"player_ids": player_ids})
        ]

    def list_head_to_head_logs(self, player_a: UUID, player_b: UUID) -> list[dict]:
        return [
            dict(row._mapping)
            for row in self.db.execute(
                HEAD_TO_HEAD_LOGS, {"player_a": player_a, "player_b": player_b}
            )
        ]

    def get_player_name(self, player_id: UUID) -> dict | None:
        row = self.db.execute(PLAYER_NAME, {"player_id": player_id}).mappings().first()
        return dict(row) if row is not None else None

    def list_game_logs(
        self,
        player_id: UUID,
        *,
        season: str | None,
        is_back_to_back: bool | None = None,
        order_column: str = "game_date",
        descending: bool = True,
        limit: int,
        offset: int,
    ) -> tuple[int, list[dict]]:
        params = {
            "player_id": player_id,
            "season": season,
            "is_back_to_back": is_back_to_back,
            "limit": limit,
            "offset": offset,
        }
        total = self.db.execute(LIST_GAME_LOGS_COUNT, params).scalar_one()
        rows = self.db.execute(list_game_logs_stmt(order_column, descending), params)
        return int(total), [dict(row._mapping) for row in rows]

    def list_season_stats(
        self,
        player_id: UUID,
        *,
        limit: int,
        offset: int,
    ) -> tuple[int, list[dict]]:
        params = {"player_id": player_id, "limit": limit, "offset": offset}
        total = self.db.execute(LIST_SEASON_STATS_COUNT, params).scalar_one()
        rows = self.db.execute(LIST_SEASON_STATS, params)
        return int(total), [dict(row._mapping) for row in rows]

    def get_back_to_back_stats(self, player_id: UUID, season: str | None) -> dict:
        row = (
            self.db.execute(
                BACK_TO_BACK_STATS,
                {"player_id": player_id, "season": season},
            )
            .mappings()
            .one()
        )
        return dict(row)
