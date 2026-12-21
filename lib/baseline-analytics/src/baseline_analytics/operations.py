"""Named Ask/MCP operations implemented as Cube queries."""

from __future__ import annotations

import math
from typing import Any
from uuid import UUID

from baseline_analytics.cube_client import CubeClient
from baseline_analytics.errors import CubeError
from baseline_analytics.queries import (
    LEADERS_MIN_GAMES_SHARE,
    SEASON_LEADER_STATS,
    TEAM_STAT_SPLITS,
    TEAM_STATS,
    TREND_DIRECTIONS,
    biggest_upsets_query,
    current_nba_season,
    daily_highlights_query,
    game_odds_query,
    game_predictions_query,
    games_schedule_query,
    latest_highlight_date_query,
    mvp_ladder_query,
    mvp_seasons_query,
    normalize_mvp_season_type,
    play_by_play_query,
    player_back_to_backs_query,
    player_contract_season_query,
    player_game_log_query,
    player_ids_query,
    player_injuries_query,
    player_mvp_scores_query,
    player_profile_query,
    player_salary_query,
    player_season_stats_query,
    player_trend_query,
    project_compare_stats,
    reddit_posts_query,
    search_players_query,
    season_leaders_query,
    season_max_games_query,
    standings_query,
    standings_seasons_query,
    team_by_abbreviation_query,
    team_contracts_query,
    team_flow_games_query,
    team_flow_query,
    team_payroll_season_query,
    team_record_games_query,
    team_record_query,
    team_roster_query,
    team_stat_ranking_query,
    team_stats_query,
    teams_played_query,
    transaction_participants_query,
    transactions_query,
    trending_players_query,
    upset_seasons_query,
)


def _as_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(float(value))
    except TypeError, ValueError:
        return None


def _as_uuid(value: Any) -> UUID | None:
    if value is None or value == "":
        return None
    if isinstance(value, UUID):
        return value
    try:
        return UUID(str(value))
    except TypeError, ValueError, AttributeError:
        return None


def _as_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except TypeError, ValueError:
        return None


def _round_optional(value: Any, digits: int = 1) -> float | None:
    number = _as_float(value)
    if number is None:
        return None
    return round(number, digits)


class CubeAnalytics:
    def __init__(self, client: CubeClient) -> None:
        self.client = client

    def meta_summary(self) -> str:
        return self.client.meta_summary()

    def meta_index(self, exclude_prefixes: tuple[str, ...] = ()) -> str:
        return self.client.meta_index(exclude_prefixes)

    def describe_cubes(self, names: list[str] | None = None) -> str:
        """Members of the named cubes; with no names, the index of cubes."""
        return self.client.describe_cubes(names) if names else self.client.meta_index()

    def run_cube_query(self, query: dict[str, Any]) -> list[dict[str, Any]]:
        return self.client.load(query)

    def search_players(self, name: str) -> list[dict[str, Any]]:
        rows = self.client.load(search_players_query(name))
        return [_player_search_row(row) for row in rows]

    def get_player(self, player_id: UUID) -> dict[str, Any] | None:
        rows = self.client.load(player_profile_query(player_id))
        if not rows:
            return None
        return _player_profile_row(rows[0])

    def get_player_game_log(
        self,
        player_id: UUID,
        season: str | None = None,
    ) -> list[dict[str, Any]]:
        return self.client.load(player_game_log_query(player_id, season))

    def get_back_to_back_stats(
        self,
        player_id: UUID,
        season: str | None = None,
    ) -> dict[str, Any]:
        player = self.get_player(player_id)
        rows = self.client.load(player_back_to_backs_query(player_id, season))
        stats = rows[0] if rows else {}
        total = _as_int(stats.get("back_to_back_games")) or 0
        played = _as_int(stats.get("games_played_in_b2b"))
        sat = _as_int(stats.get("games_sat_in_b2b"))
        if played is None:
            played = 0
        if sat is None:
            sat = max(total - played, 0)
        return {
            "player_id": player_id,
            "player_name": (player or {}).get("full_name"),
            "season": season,
            "total_back_to_backs": total,
            "games_played_in_b2b": played,
            "games_sat_in_b2b": sat,
            "avg_pts_b2b": _round_optional(stats.get("avg_points_b2b")),
            "avg_pts_non_b2b": _round_optional(stats.get("avg_points_non_b2b")),
            "avg_pts_overall": _round_optional(stats.get("avg_points")),
        }

    def get_player_back_to_backs(
        self,
        player_id: UUID,
        season: str | None = None,
    ) -> dict[str, Any]:
        return self.get_back_to_back_stats(player_id, season)

    def get_career_stats(self, player_id: UUID) -> dict[str, Any] | None:
        player = self.get_player(player_id)
        if player is None:
            return None
        teams = self.client.load(teams_played_query([player_id]))
        teams_played = _as_int(teams[0].get("teams_played")) if teams else 0
        games = _as_int(player.get("career_games_played")) or 0
        ppg = _as_float(player.get("career_ppg"))
        total_points = None
        if ppg is not None:
            total_points = round(ppg * games)
        return {
            **player,
            "total_games": games,
            "total_points": total_points,
            "ppg": player.get("career_ppg"),
            "rpg": player.get("career_rpg"),
            "apg": player.get("career_apg"),
            "teams_played_for": teams_played,
        }

    def compare_players(
        self,
        player_ids: list[UUID],
        stats: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        if len(player_ids) < 2:
            raise ValueError("compare_players requires at least 2 player_ids")
        rows = self.client.load(player_ids_query(player_ids))
        teams_rows = self.client.load(teams_played_query(player_ids))
        teams_by_id = {
            _as_uuid(row.get("player_id")): _as_int(row.get("teams_played")) or 0
            for row in teams_rows
        }
        enriched = []
        for row in rows:
            profile = _player_profile_row(row)
            games = _as_int(profile.get("career_games_played")) or 0
            ppg = _as_float(profile.get("career_ppg"))
            total_points = round(ppg * games) if ppg is not None else None
            pid = _as_uuid(profile.get("player_id"))
            enriched.append(
                {
                    **profile,
                    "total_games": games,
                    "total_points": total_points,
                    "teams_played_for": teams_by_id.get(pid, 0),
                }
            )
        enriched.sort(
            key=lambda row: (
                -(_as_int(row.get("career_games_played")) or 0),
                str(row.get("full_name") or ""),
            )
        )
        return project_compare_stats(enriched, stats)

    def find_team(self, abbreviation: str) -> dict[str, Any] | None:
        rows = self.client.load(team_by_abbreviation_query(abbreviation))
        if not rows:
            return None
        row = rows[0]
        return {
            "team_id": _as_uuid(row.get("team_id")),
            "abbreviation": row.get("abbreviation"),
            "team_name": row.get("team_name"),
            "current_season_payroll": _as_int(row.get("current_season_payroll")),
            "current_remaining_guaranteed": _as_int(row.get("current_remaining_guaranteed")),
            "current_contract_season": row.get("current_contract_season"),
        }

    def get_team_record(
        self,
        team_abbreviation: str,
        opponent_abbreviation: str | None = None,
        location: str | None = None,
        since_season: str | None = None,
        season: str | None = None,
        arena_city: str | None = None,
    ) -> dict[str, Any]:
        query, applied = team_record_query(
            team_abbreviation,
            opponent_abbreviation=opponent_abbreviation,
            location=location,
            since_season=since_season,
            season=season,
            arena_city=arena_city,
        )
        summary_rows = self.client.load(query)
        games = self.client.load(
            team_record_games_query(
                team_abbreviation,
                opponent_abbreviation=opponent_abbreviation,
                location=location,
                since_season=since_season,
                season=season,
                arena_city=arena_city,
            )
        )
        summary = summary_rows[0] if summary_rows else {}
        wins = _as_int(summary.get("wins")) or 0
        losses = _as_int(summary.get("losses")) or 0
        total = _as_int(summary.get("games")) or (wins + losses)
        win_pct = round(wins / total, 3) if total else None
        abbreviation = summary.get("team_abbreviation") or team_abbreviation.upper()
        team_name = summary.get("team_name")
        team_id = _as_uuid(summary.get("team_id"))
        if not team_name:
            team = self.find_team(abbreviation)
            if team:
                team_name = team.get("team_name")
                team_id = team_id or team.get("team_id")
        return {
            "team_id": team_id,
            "abbreviation": abbreviation,
            "team_name": team_name,
            "wins": wins,
            "losses": losses,
            "win_pct": win_pct,
            "games": total,
            "game_list": games,
            "filters_applied": applied,
        }

    def get_team_flow(
        self,
        team_abbreviation: str,
        season: str | None = None,
        min_margin: int | None = None,
    ) -> dict[str, Any]:
        """Blown leads and comeback wins, at 10+ points unless min_margin says otherwise.

        With a margin, also lists the qualifying games biggest first
        (blown_lead_games / comeback_games: date, opponent, location, margin).
        """
        query, applied = team_flow_query(team_abbreviation, season=season)
        rows = self.client.load(query)
        row = rows[0] if rows else {}
        abbreviation = team_abbreviation.upper()
        team = self.find_team(abbreviation)
        flow: dict[str, Any] = {
            "abbreviation": abbreviation,
            "team_name": (team or {}).get("team_name"),
            "games": _as_int(row.get("games")) or 0,
            "min_margin": DEFAULT_FLOW_MARGIN,
            "blown_leads": _as_int(row.get("blown_leads")) or 0,
            "biggest_lead_blown": _as_int(row.get("biggest_lead_blown")),
            "comeback_wins": _as_int(row.get("comeback_wins")) or 0,
            "biggest_comeback": _as_int(row.get("biggest_comeback")),
            "filters_applied": applied,
        }
        if min_margin is None:
            return flow
        games = self.client.load(
            team_flow_games_query(abbreviation, min_margin=min_margin, season=season)
        )
        blown = _flow_games(games, "lead_blown", min_margin)
        comebacks = _flow_games(games, "comeback_from", min_margin)
        flow.update(
            {
                "min_margin": min_margin,
                "blown_leads": len(blown),
                "comeback_wins": len(comebacks),
                "blown_lead_games": blown,
                "comeback_games": comebacks,
                "filters_applied": {**applied, "min_margin": min_margin},
            }
        )
        return flow

    def get_player_contract(
        self,
        player_id: UUID,
        season: str | None = None,
    ) -> dict[str, Any] | None:
        if season:
            rows = self.client.load(player_contract_season_query(player_id, season))
            if not rows:
                return None
            row = rows[0]
            return {
                "player_id": _as_uuid(row.get("player_id")) or player_id,
                "full_name": row.get("player_name"),
                "current_contract_season": row.get("season") or season,
                "current_season_salary": _as_int(row.get("salary")),
                "current_remaining_guaranteed": _as_int(row.get("remaining_guaranteed")),
                "team_abbreviation": row.get("team_abbreviation"),
                "match_method": row.get("match_method"),
                "source": "player_contracts",
            }
        rows = self.client.load(player_salary_query(player_id))
        if not rows:
            return None
        row = rows[0]
        return {
            "player_id": _as_uuid(row.get("player_id")) or player_id,
            "full_name": row.get("full_name"),
            "current_contract_season": row.get("current_contract_season"),
            "current_season_salary": _as_int(row.get("current_season_salary")),
            "current_remaining_guaranteed": _as_int(row.get("current_remaining_guaranteed")),
        }

    def get_team_payroll(
        self,
        abbreviation: str,
        season: str | None = None,
    ) -> dict[str, Any] | None:
        if season:
            rows = self.client.load(team_payroll_season_query(abbreviation, season))
            if not rows:
                return None
            row = rows[0]
            return {
                "team_id": _as_uuid(row.get("team_id")),
                "abbreviation": row.get("abbreviation") or abbreviation.upper(),
                "team_name": row.get("team_name"),
                "current_season_payroll": _as_int(row.get("total_salary")),
                "current_remaining_guaranteed": _as_int(row.get("remaining_guaranteed")),
                "current_contract_season": row.get("season") or season,
                "source": "team_payroll",
            }
        return self.find_team(abbreviation)

    def get_team_contracts(
        self,
        abbreviation: str,
        season: str | None = None,
    ) -> list[dict[str, Any]] | None:
        """Every contract on a team for one season, largest salary first.

        None when the team is unknown; an empty list when it has no rows.
        """
        team = self.find_team(abbreviation)
        if team is None:
            return None
        contract_season = season or team.get("current_contract_season")
        if not contract_season:
            return []
        rows = self.client.load(team_contracts_query(abbreviation, contract_season))
        return [
            {
                "player_id": _as_uuid(row.get("player_id")),
                "full_name": row.get("player_name"),
                "team_abbreviation": row.get("team_abbreviation"),
                "current_contract_season": row.get("season") or contract_season,
                "current_season_salary": _as_int(row.get("salary")),
                "current_remaining_guaranteed": _as_int(row.get("remaining_guaranteed")),
            }
            for row in rows
        ]

    def get_player_season_stats(self, player_id: UUID) -> list[dict[str, Any]]:
        rows = self.client.load(player_season_stats_query(player_id))
        return [
            {
                "player_id": _as_uuid(row.get("player_id")) or player_id,
                "full_name": row.get("full_name"),
                "season": row.get("season"),
                "games_played": _as_int(row.get("games_played")) or 0,
                "ppg": _as_float(row.get("ppg")),
                "rpg": _as_float(row.get("rpg")),
                "apg": _as_float(row.get("apg")),
            }
            for row in rows
        ]

    def get_season_leaders(
        self,
        stat: str = "ppg",
        season: str | None = None,
        team_abbreviation: str | None = None,
        limit: int | None = None,
    ) -> dict[str, Any]:
        """Per-game leaders among players with at least 70% of the most games
        played (league-wide, or within the team when one is given)."""
        key = stat.strip().lower()
        if key not in SEASON_LEADER_STATS:
            raise ValueError(f"stat must be one of {sorted(SEASON_LEADER_STATS)}")
        resolved = season or current_nba_season()
        rows = self.client.load(season_max_games_query(resolved, team_abbreviation))
        most_games = _as_int(rows[0].get("max_games_played")) if rows else None
        if not most_games:
            return {"season": resolved, "stat": key, "min_games": None, "players": []}
        min_games = math.ceil(most_games * LEADERS_MIN_GAMES_SHARE)
        rows = self.client.load(
            season_leaders_query(key, resolved, min_games, team_abbreviation, limit)
        )
        return {
            "season": resolved,
            "stat": key,
            "min_games": min_games,
            "players": [
                {
                    "player_id": _as_uuid(row.get("player_id")),
                    "full_name": row.get("full_name"),
                    "team_abbreviation": row.get("abbreviation"),
                    "games_played": _as_int(row.get("games_played")),
                    "ppg": _as_float(row.get("ppg")),
                    "rpg": _as_float(row.get("rpg")),
                    "apg": _as_float(row.get("apg")),
                }
                for row in rows
            ],
        }

    def get_trending_players(
        self,
        direction: str = "up",
        team_abbreviation: str | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """Qualified players trending up (biggest riser first) or down."""
        if direction not in TREND_DIRECTIONS:
            raise ValueError(f"direction must be one of {list(TREND_DIRECTIONS)}")
        rows = self.client.load(trending_players_query(direction, team_abbreviation, limit))
        return [_trend_row(row) for row in rows]

    def get_player_trend(self, player_id: UUID) -> dict[str, Any] | None:
        """The player's trend row, qualified or not; None when they have none."""
        rows = self.client.load(player_trend_query(player_id))
        return _trend_row(rows[0]) if rows else None

    def get_team_stats(
        self, team_abbreviation: str, split: str = "season"
    ) -> dict[str, Any] | None:
        if split not in TEAM_STAT_SPLITS:
            raise ValueError(f"split must be one of {list(TEAM_STAT_SPLITS)}")
        rows = self.client.load(team_stats_query(team_abbreviation, split))
        return _team_stats_row(rows[0]) if rows else None

    def get_team_stat_ranking(
        self,
        stat: str,
        split: str = "season",
        worst: bool = False,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """Teams by one stat's league rank, best first (worst first when asked)."""
        if stat not in TEAM_STATS:
            raise ValueError(f"stat must be one of {list(TEAM_STATS)}")
        if split not in TEAM_STAT_SPLITS:
            raise ValueError(f"split must be one of {list(TEAM_STAT_SPLITS)}")
        rows = self.client.load(team_stat_ranking_query(stat, split, worst, limit))
        return [_team_stats_row(row) for row in rows]

    def get_team_roster(self, team_abbreviation: str) -> list[dict[str, Any]]:
        rows = self.client.load(team_roster_query(team_abbreviation))
        return [
            {
                "player_id": _as_uuid(row.get("player_id")),
                "full_name": row.get("full_name"),
                "position": row.get("position"),
                "team_abbreviation": row.get("abbreviation"),
            }
            for row in rows
        ]

    def get_mvp_ladder(
        self,
        season: str | None = None,
        season_type: str | None = None,
        limit: int | None = None,
    ) -> dict[str, Any]:
        resolved_type = normalize_mvp_season_type(season_type)
        resolved_season = season or self._latest_mvp_season()
        if resolved_season is None:
            return {"season": None, "season_type": resolved_type, "players": []}
        rows = self.client.load(mvp_ladder_query(resolved_season, resolved_type, limit))
        return {
            "season": resolved_season,
            "season_type": resolved_type,
            "players": [_mvp_row(row) for row in rows],
        }

    def get_player_mvp_scores(
        self,
        player_id: UUID,
        season: str | None = None,
    ) -> list[dict[str, Any]]:
        rows = self.client.load(player_mvp_scores_query(player_id, season))
        return [_mvp_row(row) for row in rows]

    def _latest_mvp_season(self) -> str | None:
        rows = self.client.load(mvp_seasons_query())
        return rows[0].get("season") if rows else None

    def get_games_schedule(
        self,
        season: str | None = None,
        status: str | None = None,
        limit: int | None = None,
        *,
        team_abbreviation: str | None = None,
        opponent_abbreviation: str | None = None,
        location: str | None = None,
        from_date: str | None = None,
        to_date: str | None = None,
    ) -> list[dict[str, Any]]:
        return self.client.load(
            games_schedule_query(
                season=season,
                status=status,
                limit=limit,
                team_abbreviation=team_abbreviation,
                opponent_abbreviation=opponent_abbreviation,
                location=location,
                from_date=from_date,
                to_date=to_date,
            )
        )

    def get_game_predictions(
        self,
        game_id: UUID | None = None,
        upcoming: bool = False,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        return self.client.load(
            game_predictions_query(game_id=game_id, upcoming=upcoming, limit=limit)
        )

    def get_player_injuries(
        self,
        player_id: UUID | None = None,
        team_abbreviation: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        return self.client.load(
            player_injuries_query(
                player_id=player_id,
                team_abbreviation=team_abbreviation,
                limit=limit,
            )
        )

    def get_game_odds(
        self,
        game_id: UUID | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        return self.client.load(game_odds_query(game_id=game_id, limit=limit))

    def get_play_by_play(
        self,
        game_id: UUID,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        return self.client.load(play_by_play_query(game_id, limit))

    def get_reddit_posts(
        self,
        search: str | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        return self.client.load(reddit_posts_query(search=search, limit=limit))

    def get_biggest_upsets(
        self,
        season: str | None = None,
        season_type: str | None = None,
        limit: int | None = None,
    ) -> dict[str, Any]:
        resolved_season = season or self._latest_upset_season()
        if resolved_season is None:
            return {"season": None, "season_type": season_type, "upsets": []}
        rows = self.client.load(biggest_upsets_query(resolved_season, season_type, limit))
        return {
            "season": resolved_season,
            "season_type": season_type,
            "upsets": [_upset_row(row) for row in rows],
        }

    def _latest_upset_season(self) -> str | None:
        rows = self.client.load(upset_seasons_query())
        return rows[0].get("season") if rows else None

    def get_daily_highlights(
        self,
        game_date: str | None = None,
        season: str | None = None,
        all_candidates: bool = False,
        limit: int | None = None,
    ) -> dict[str, Any]:
        resolved_date = (game_date or "").strip()[:10] or self._latest_highlight_date(season)
        if resolved_date is None:
            return {"game_date": None, "highlights": []}
        rows = self.client.load(
            daily_highlights_query(resolved_date, all_candidates=all_candidates, limit=limit)
        )
        return {
            "game_date": resolved_date,
            "highlights": [_highlight_row(row) for row in rows],
        }

    def _latest_highlight_date(self, season: str | None = None) -> str | None:
        rows = self.client.load(latest_highlight_date_query(season))
        latest = rows[0].get("game_date") if rows else None
        # Cube returns a time dimension as an ISO timestamp.
        return str(latest)[:10] if latest else None

    def get_transactions(
        self,
        season: str | None = None,
        search: str | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        return self.client.load(transactions_query(season=season, search=search, limit=limit))

    def get_transaction_participants(
        self,
        player_id: UUID | None = None,
        team_abbreviation: str | None = None,
        season: str | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        return self.client.load(
            transaction_participants_query(
                player_id=player_id,
                team_abbreviation=team_abbreviation,
                season=season,
                limit=limit,
            )
        )

    def list_standings(
        self,
        season: str | None = None,
        conference: str | None = None,
    ) -> list[dict[str, Any]]:
        resolved = self._resolve_standings_season(season)
        rows = self.client.load(standings_query(season=resolved, conference=conference))
        return [_standings_row(row) for row in rows]

    def _resolve_standings_season(self, season: str | None) -> str | None:
        if season is not None:
            return season
        return self.latest_season()

    def latest_season(self) -> str | None:
        """The newest season with standings: the one season production loads."""
        latest = self.client.load(standings_seasons_query())
        return latest[0].get("season") if latest else None

    def get_team_standing(
        self,
        team_id: UUID,
        season: str | None = None,
    ) -> dict[str, Any] | None:
        for row in self.list_standings(season=season, conference=None):
            if row.get("team_id") == team_id:
                return row
        return None


def _player_search_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "player_id": _as_uuid(row.get("player_id")),
        "full_name": row.get("full_name"),
        "position": row.get("position"),
        "team": row.get("abbreviation"),
        "is_active": row.get("is_active"),
    }


def _player_profile_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "player_id": _as_uuid(row.get("player_id")),
        "full_name": row.get("full_name"),
        "position": row.get("position"),
        "is_active": row.get("is_active"),
        "height": row.get("height"),
        "weight": _as_int(row.get("weight")),
        "birth_date": row.get("birth_date"),
        "first_season": row.get("first_season"),
        "last_season": row.get("last_season"),
        "career_games_played": _as_int(row.get("career_games_played")) or 0,
        "seasons_played": _as_int(row.get("seasons_played")) or 0,
        "career_ppg": _as_float(row.get("career_ppg")),
        "career_rpg": _as_float(row.get("career_rpg")),
        "career_apg": _as_float(row.get("career_apg")),
        "first_game_date": row.get("first_game_date"),
        "last_game_date": row.get("last_game_date"),
        "current_contract_season": row.get("current_contract_season"),
        "current_season_salary": _as_int(row.get("current_season_salary")),
        "current_remaining_guaranteed": _as_int(row.get("current_remaining_guaranteed")),
    }


def _standings_row(row: dict[str, Any]) -> dict[str, Any]:
    wins = _as_int(row.get("team_wins") if row.get("team_wins") is not None else row.get("wins"))
    losses = _as_int(
        row.get("team_losses") if row.get("team_losses") is not None else row.get("losses")
    )
    return {
        "team_id": _as_uuid(row.get("team_id")),
        "abbreviation": row.get("abbreviation"),
        "team_name": row.get("team_name"),
        "season": row.get("season"),
        "season_type": row.get("season_type"),
        "as_of_date": row.get("as_of_date"),
        "conference": row.get("conference"),
        "division": row.get("division"),
        "conference_rank": _as_int(row.get("conference_rank")),
        "division_rank": _as_int(row.get("division_rank")),
        "wins": wins,
        "losses": losses,
        "win_pct": _as_float(row.get("win_pct") or row.get("avg_win_pct")),
        "games_back": _as_float(row.get("games_back") or row.get("avg_games_back")),
        "streak": row.get("streak"),
        "last_10": row.get("last_10"),
        "record_source": row.get("record_source"),
    }


# Re-export for callers that catch any Cube failure from analytics.
CubeAnalyticsError = CubeError


def _highlight_row(row: dict[str, Any]) -> dict[str, Any]:
    game_date = row.get("game_date")
    return {
        "highlight_id": row.get("highlight_id"),
        "game_id": row.get("game_id"),
        "game_date": str(game_date)[:10] if game_date else None,
        "season": row.get("season"),
        "season_type": row.get("season_type"),
        "highlight_type": row.get("highlight_type"),
        "subject_type": row.get("subject_type"),
        "player_name": row.get("player_name"),
        "team_abbreviation": row.get("team_abbreviation"),
        "away_team_abbreviation": row.get("away_team_abbreviation"),
        "home_team_abbreviation": row.get("home_team_abbreviation"),
        "away_score": _as_int(row.get("away_score")),
        "home_score": _as_int(row.get("home_score")),
        "headline": row.get("headline"),
        "detail": row.get("detail"),
        "stat_name": row.get("stat_name"),
        "stat_value": _as_float(row.get("stat_value")),
        "score": _as_float(row.get("score")),
        "game_rank": _as_int(row.get("game_rank")),
        "day_rank": _as_int(row.get("day_rank")),
        "is_featured": row.get("is_featured"),
    }


def _upset_row(row: dict[str, Any]) -> dict[str, Any]:
    called = row.get("model_called_upset")
    return {
        "game_id": row.get("game_id"),
        "season": row.get("season"),
        "season_type": row.get("season_type"),
        "game_date": row.get("game_date"),
        "away_team_abbreviation": row.get("away_team_abbreviation"),
        "home_team_abbreviation": row.get("home_team_abbreviation"),
        "away_score": _as_int(row.get("away_score")),
        "home_score": _as_int(row.get("home_score")),
        "underdog_team_abbreviation": row.get("underdog_team_abbreviation"),
        "underdog_market_wp": _as_float(row.get("underdog_market_wp")),
        "underdog_fair_moneyline": _as_int(row.get("underdog_fair_moneyline")),
        "underdog_best_moneyline": _as_int(row.get("underdog_best_moneyline")),
        "bookmaker_count": _as_int(row.get("bookmaker_count")),
        "upset_magnitude": _as_float(row.get("upset_magnitude")),
        "upset_rank": _as_int(row.get("upset_rank")),
        "model_winner_wp": _as_float(row.get("model_winner_wp")),
        # Cube returns booleans as true/false or "true"/"false" depending on driver.
        "model_called_upset": None if called is None else str(called).lower() == "true",
    }


def _trend_row(row: dict[str, Any]) -> dict[str, Any]:
    qualified = row.get("is_qualified")
    return {
        "player_id": _as_uuid(row.get("player_id")),
        "full_name": row.get("full_name"),
        "team_abbreviation": row.get("abbreviation"),
        "season": row.get("season"),
        "games_played": _as_int(row.get("games_played")),
        "is_qualified": qualified is True or str(qualified).lower() == "true",
        "trend_direction": row.get("trend_direction"),
        "trend_rank": _as_int(row.get("trend_rank")),
        **{
            key: _as_float(row.get(key))
            for key in (
                "mvp_game_score_last_10",
                "mvp_game_score_baseline",
                "mvp_game_score_change",
                "points_last_10",
                "points_change",
                "rebounds_last_10",
                "rebounds_change",
                "assists_last_10",
                "assists_change",
            )
        },
    }


def _team_stats_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "team_id": _as_uuid(row.get("team_id")),
        "abbreviation": row.get("abbreviation"),
        "team_name": row.get("team_name"),
        "season": row.get("season"),
        "split": row.get("split"),
        **{
            key: _as_int(row.get(key))
            for key in ("games", "wins", "losses", "games_with_possessions", "team_count")
        },
        **{stat: _as_float(row.get(stat)) for stat in TEAM_STATS},
        **{f"{stat}_rank": _as_int(row.get(f"{stat}_rank")) for stat in TEAM_STATS},
    }


def _mvp_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "player_id": _as_uuid(row.get("player_id")),
        "full_name": row.get("full_name"),
        "team_abbreviation": row.get("abbreviation"),
        "season": row.get("season"),
        "season_type": row.get("season_type"),
        "mvp_rank": _as_int(row.get("mvp_rank")),
        "mvp_score": _as_float(row.get("mvp_score")),
        "avg_game_score": _as_float(row.get("avg_game_score")),
        "avg_box_score": _as_float(row.get("avg_box_score")),
        "availability_multiplier": _as_float(row.get("availability_multiplier")),
        "games_played": _as_int(row.get("games_played")),
        "team_games": _as_int(row.get("team_games")),
        "games_missed_pct": _as_float(row.get("games_missed_pct")),
        "wins": _as_int(row.get("wins")),
        "losses": _as_int(row.get("losses")),
        "win_pct": _as_float(row.get("win_pct")),
    }


# The cube's blown_leads / comeback_wins measures count 10+ point swings.
DEFAULT_FLOW_MARGIN = 10


def _flow_games(rows: list[dict[str, Any]], member: str, min_margin: int) -> list[dict[str, Any]]:
    """Games where `member` (lead_blown or comeback_from) reached min_margin, biggest first."""
    games = []
    for row in rows:
        margin = _as_int(row.get(member))
        if margin is None or margin < min_margin:
            continue
        game_date = row.get("game_date")
        games.append(
            {
                "game_id": row.get("game_id"),
                "game_date": str(game_date)[:10] if game_date else None,
                "opponent_abbreviation": row.get("opponent_abbreviation"),
                "location": row.get("location"),
                "margin": margin,
            }
        )
    return sorted(games, key=lambda game: (-game["margin"], game["game_date"] or ""))
