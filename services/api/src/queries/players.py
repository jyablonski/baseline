"""SQL against gold player dims, game logs, and season stats."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import bindparam, text

COMPARE_STAT_COLUMNS = {
    "games_played": "career_games_played",
    "career_games_played": "career_games_played",
    "ppg": "career_ppg",
    "career_ppg": "career_ppg",
    "rpg": "career_rpg",
    "career_rpg": "career_rpg",
    "apg": "career_apg",
    "career_apg": "career_apg",
    "plus_minus": "career_avg_plus_minus",
    "career_plus_minus": "career_avg_plus_minus",
    "career_avg_plus_minus": "career_avg_plus_minus",
    "mvp": "mvp_score",
    "mvp_score": "mvp_score",
}

COMPARE_ORDER_EXPR = {
    "career_games_played": "dim_players.career_games_played",
    "career_ppg": "dim_players.career_ppg",
    "career_rpg": "dim_players.career_rpg",
    "career_apg": "dim_players.career_apg",
    "career_avg_plus_minus": "career_plus_minus.career_avg_plus_minus",
    "mvp_score": "regular_season_mvp.mvp_score",
}

# TS% sorts only players with this many games; a two-game 80% would top it otherwise.
TS_PCT_SORT_MIN_GAMES = 5

PLAYER_SORT_ORDERS = {
    "name": ["dim_players.full_name"],
    "mvp": ["regular_season_mvp.mvp_rank NULLS LAST", "dim_players.full_name"],
    # Risers by league rank, then fallers biggest drop first. The route also
    # limits this sort to up / down players (:trending).
    "trend": [
        "(player_trends.trend_direction = 'up') DESC",
        "CASE WHEN player_trends.trend_direction = 'up' THEN player_trends.trend_rank END",
        "player_trends.mvp_game_score_change",
        "dim_players.full_name",
    ],
    "games": ["dim_players.career_games_played DESC", "dim_players.full_name"],
    "mpg": ["dim_players.career_mpg DESC NULLS LAST", "dim_players.full_name"],
    "ppg": ["dim_players.career_ppg DESC NULLS LAST", "dim_players.full_name"],
    "rpg": ["dim_players.career_rpg DESC NULLS LAST", "dim_players.full_name"],
    "apg": ["dim_players.career_apg DESC NULLS LAST", "dim_players.full_name"],
    "ts_pct": [
        f"CASE WHEN dim_players.career_games_played >= {TS_PCT_SORT_MIN_GAMES}"
        " THEN dim_players.career_ts_pct END DESC NULLS LAST",
        "dim_players.full_name",
    ],
}

# One season of the Regular Season MVP ladder: :season, else the latest season
# scored. Play-in and the Cup final are never in the ladder.
REGULAR_SEASON_MVP_CTES = """
    mvp_season AS (
        SELECT coalesce(:season, max(fct_player_mvp_scores.season)) AS season
        FROM gold.fct_player_mvp_scores
    ),
    regular_season_mvp AS (
        SELECT
            fct_player_mvp_scores.player_id,
            fct_player_mvp_scores.mvp_score,
            fct_player_mvp_scores.mvp_rank
        FROM gold.fct_player_mvp_scores
        INNER JOIN mvp_season ON fct_player_mvp_scores.season = mvp_season.season
        WHERE fct_player_mvp_scores.season_type = 'Regular Season'
    )"""

GAME_LOG_SORT_COLUMNS = {
    "game_date": "game_date",
    "date": "game_date",
    "opponent": "opponent_abbreviation",
    "opponent_abbreviation": "opponent_abbreviation",
    "location": "location",
    "result": "result",
    "minutes": "minutes",
    "points": "points",
    "rebounds": "rebounds",
    "assists": "assists",
    "steals": "steals",
    "blocks": "blocks",
    "turnovers": "turnovers",
    "plus_minus": "plus_minus",
    "mvp_game_score": "mvp_game_score",
    "is_back_to_back": "is_back_to_back",
}

PLAYER_EXISTS = text("SELECT 1 FROM gold.dim_players WHERE player_id = :player_id")

# Shared by the directory list and its count so pagination totals match.
LIST_PLAYERS_JOINS = """
    LEFT JOIN gold.dim_teams ON dim_players.team_id = dim_teams.team_id
    LEFT JOIN gold.fct_player_trends AS player_trends
        ON dim_players.player_id = player_trends.player_id
        AND player_trends.is_qualified"""

# :played keys on minutes, not logs: a DNP-only player has logs but no game.
LIST_PLAYERS_WHERE = """
    WHERE
        (:search IS NULL OR regexp_replace(dim_players.full_name_ascii, '[^A-Za-z0-9 ]', '', 'g') ILIKE :search)
        AND (:active IS NULL OR dim_players.is_active = :active)
        AND (:team_id IS NULL OR dim_players.team_id = :team_id)
        AND (:position IS NULL OR dim_players.position = :position)
        AND (:played IS NULL OR (dim_players.career_mpg IS NOT NULL) = :played)
        AND (NOT :trending OR player_trends.trend_direction IN ('up', 'down'))"""

LIST_PLAYERS_COUNT = text(
    f"SELECT count(*) AS total FROM gold.dim_players {LIST_PLAYERS_JOINS} {LIST_PLAYERS_WHERE}"
)


def list_players_stmt(sort: str):
    order = PLAYER_SORT_ORDERS.get(sort)
    if order is None:
        raise ValueError(f"Unsupported player sort '{sort}'")
    order_by = ",\n        ".join(order)
    return text(
        f"""
    WITH {REGULAR_SEASON_MVP_CTES}
    SELECT
        dim_players.player_id,
        dim_players.full_name,
        dim_players.position,
        dim_teams.abbreviation AS team_abbreviation,
        dim_players.is_active,
        coalesce(dim_players.career_games_played, 0) AS career_games_played,
        dim_players.career_mpg,
        dim_players.career_ppg,
        dim_players.career_rpg,
        dim_players.career_apg,
        dim_players.career_ts_pct,
        mvp_season.season AS mvp_season,
        regular_season_mvp.mvp_score,
        regular_season_mvp.mvp_rank,
        player_trends.trend_direction,
        player_trends.trend_rank,
        player_trends.mvp_game_score_last_10,
        player_trends.mvp_game_score_baseline,
        current_injuries.injury_status,
        current_injuries.injury_detail
    FROM gold.dim_players
    CROSS JOIN mvp_season
    {LIST_PLAYERS_JOINS}
    LEFT JOIN regular_season_mvp ON dim_players.player_id = regular_season_mvp.player_id
    -- Newest note when two teams list the player, as PLAYER_BY_ID.
    LEFT JOIN LATERAL (
        SELECT fct_player_injuries.injury_status, fct_player_injuries.injury_detail
        FROM gold.fct_player_injuries
        WHERE fct_player_injuries.player_id = dim_players.player_id
        ORDER BY fct_player_injuries.update_date DESC NULLS LAST
        LIMIT 1
    ) AS current_injuries ON TRUE
    {LIST_PLAYERS_WHERE}
    ORDER BY
        {order_by}
    LIMIT :limit OFFSET :offset
    """
    )


PLAYER_BY_ID = text(
    f"""
    WITH {REGULAR_SEASON_MVP_CTES}
    SELECT
        dim_players.player_id,
        dim_players.full_name,
        dim_players.position,
        dim_teams.abbreviation AS team_abbreviation,
        dim_players.is_active,
        dim_players.first_name,
        dim_players.last_name,
        dim_players.jersey_number,
        dim_players.height,
        dim_players.weight,
        dim_players.birth_date,
        coalesce(dim_players.career_games_played, 0) AS career_games_played,
        coalesce(dim_players.seasons_played, 0) AS seasons_played,
        dim_players.first_season,
        dim_players.last_season,
        dim_players.career_ppg,
        dim_players.career_rpg,
        dim_players.career_apg,
        dim_players.current_season_salary,
        dim_players.current_remaining_guaranteed,
        dim_players.current_contract_season,
        mvp_season.season AS mvp_season,
        regular_season_mvp.mvp_score,
        regular_season_mvp.mvp_rank,
        current_injuries.injury_status,
        current_injuries.injury_detail,
        current_injuries.description AS injury_description,
        current_injuries.update_date AS injury_update_date
    FROM gold.dim_players
    CROSS JOIN mvp_season
    LEFT JOIN gold.dim_teams ON dim_players.team_id = dim_teams.team_id
    LEFT JOIN regular_season_mvp ON dim_players.player_id = regular_season_mvp.player_id
    -- The mart is unique on player and team; a player listed by two teams
    -- shows the newer note.
    LEFT JOIN LATERAL (
        SELECT
            fct_player_injuries.injury_status,
            fct_player_injuries.injury_detail,
            fct_player_injuries.description,
            fct_player_injuries.update_date
        FROM gold.fct_player_injuries
        WHERE fct_player_injuries.player_id = dim_players.player_id
        ORDER BY fct_player_injuries.update_date DESC NULLS LAST
        LIMIT 1
    ) AS current_injuries ON TRUE
    WHERE dim_players.player_id = :player_id
    """
)

# Every player on the season's Regular Season MVP ladder who has a salary on
# file, for the value plot. Salary is the current contract season's, which is
# not always the MVP season (in the offseason it is the one about to start), so
# salary_season rides along and the page says which it is.
#
# A season with no scores yet falls back to the latest one that has them. The
# site defaults to the newest season on the schedule, which before opening
# night is one nobody has played a game in, and an empty plot helps no one.
LIST_PLAYER_VALUE = text(
    """
    WITH mvp_season AS (
        SELECT
            coalesce(
                max(fct_player_mvp_scores.season) FILTER (
                    WHERE fct_player_mvp_scores.season = :season
                ),
                max(fct_player_mvp_scores.season)
            ) AS season
        FROM gold.fct_player_mvp_scores
        WHERE fct_player_mvp_scores.season_type = 'Regular Season'
    )
    SELECT
        dim_players.player_id,
        dim_players.full_name,
        dim_players.position,
        dim_teams.team_id,
        dim_teams.abbreviation AS team_abbreviation,
        fct_player_mvp_scores.season AS mvp_season,
        fct_player_mvp_scores.mvp_score,
        fct_player_mvp_scores.mvp_rank,
        fct_player_mvp_scores.games_played,
        dim_players.current_season_salary AS salary,
        dim_players.current_contract_season AS salary_season
    FROM gold.fct_player_mvp_scores
    INNER JOIN mvp_season ON fct_player_mvp_scores.season = mvp_season.season
    INNER JOIN gold.dim_players ON fct_player_mvp_scores.player_id = dim_players.player_id
    LEFT JOIN gold.dim_teams ON dim_players.team_id = dim_teams.team_id
    WHERE
        fct_player_mvp_scores.season_type = 'Regular Season'
        AND dim_players.current_season_salary IS NOT NULL
    ORDER BY
        fct_player_mvp_scores.mvp_rank,
        dim_players.full_name
    """
)

PLAYER_NAME = text(
    """
    SELECT
        player_id,
        full_name
    FROM gold.dim_players
    WHERE player_id = :player_id
    """
)

GAME_LOG_FILTERS = """
    player_id = :player_id
      AND (:season IS NULL OR season = :season)
      AND (:is_back_to_back IS NULL OR is_back_to_back = :is_back_to_back)
"""

LIST_GAME_LOGS_COUNT = text(
    f"""
    SELECT count(*) AS total
    FROM gold.fct_player_game_logs
    WHERE {GAME_LOG_FILTERS}
    """
)

LIST_SEASON_STATS_COUNT = text(
    """
    SELECT count(*) AS total
    FROM gold.fct_player_season_stats
    WHERE player_id = :player_id
    """
)

LIST_SEASON_STATS = text(
    """
    SELECT
        player_id,
        season,
        games_played,
        ppg,
        rpg,
        apg
    FROM gold.fct_player_season_stats
    WHERE player_id = :player_id
    ORDER BY season
    LIMIT :limit OFFSET :offset
    """
)

BACK_TO_BACK_STATS = text(
    """
    SELECT
        count(*) FILTER (WHERE is_back_to_back) AS total_back_to_backs,
        count(*) FILTER (
            WHERE
        is_back_to_back
        AND coalesce(minutes, 0) > 0
        ) AS games_played_in_b2b,
        count(*) FILTER (
            WHERE
        is_back_to_back
        AND coalesce(minutes, 0) = 0
        ) AS games_sat_in_b2b,
        round(
            avg(points) FILTER (WHERE is_back_to_back)::numeric, 1
        ) AS avg_pts_b2b,
        round(
            avg(points) FILTER (
                WHERE NOT coalesce(is_back_to_back, false)
            )::numeric,
            1
        ) AS avg_pts_non_b2b
    FROM gold.fct_player_game_logs
    WHERE player_id = :player_id
      AND (:season IS NULL OR season = :season)
    """
)


def list_game_logs_stmt(order_column: str, descending: bool):
    direction = "DESC" if descending else "ASC"
    return text(
        f"""
        SELECT
            game_id,
            game_date,
            season,
            season_type,
            coalesce(opponent_abbreviation, '') AS opponent_abbreviation,
            coalesce(location, '') AS location,
            coalesce(result, '') AS result,
            minutes,
            points,
            rebounds,
            assists,
            steals,
            blocks,
            turnovers,
            plus_minus,
            mvp_game_score,
            coalesce(is_back_to_back, false) AS is_back_to_back
        FROM gold.fct_player_game_logs
        WHERE {GAME_LOG_FILTERS}
        ORDER BY
        {order_column} {direction} NULLS LAST,
        career_game_number DESC
        LIMIT :limit OFFSET :offset
        """
    )


PLAYERS_BY_IDS = text(
    """
    SELECT
        dim_players.player_id,
        dim_players.full_name
    FROM gold.dim_players
    WHERE dim_players.player_id IN :player_ids
    """
).bindparams(bindparam("player_ids", expanding=True))

# Opposite-team meetings only (same game_id, not teammates). Warehouse logs start 2010-11.
HEAD_TO_HEAD_LOGS = text(
    """
    WITH left_logs AS (
        SELECT
            player_id,
            game_id,
            team_id
        FROM gold.fct_player_game_logs
        WHERE player_id = :player_a
    ),
    right_logs AS (
        SELECT
            player_id,
            game_id,
            team_id
        FROM gold.fct_player_game_logs
        WHERE player_id = :player_b
    ),
    opposed AS (
        SELECT left_logs.game_id
        FROM left_logs
        INNER JOIN right_logs ON left_logs.game_id = right_logs.game_id
        WHERE left_logs.team_id IS DISTINCT FROM right_logs.team_id
    )
    SELECT
        fct_player_game_logs.player_id,
        coalesce(fct_player_game_logs.player_name, '') AS full_name,
        fct_player_game_logs.game_id,
        fct_player_game_logs.game_date,
        fct_player_game_logs.season,
        coalesce(fct_player_game_logs.matchup, '') AS matchup,
        coalesce(fct_player_game_logs.team_abbreviation, '') AS team_abbreviation,
        coalesce(fct_player_game_logs.opponent_abbreviation, '') AS opponent_abbreviation,
        coalesce(fct_player_game_logs.location, '') AS location,
        coalesce(fct_player_game_logs.result, '') AS result,
        fct_player_game_logs.minutes,
        fct_player_game_logs.points,
        fct_player_game_logs.rebounds,
        fct_player_game_logs.assists,
        fct_player_game_logs.steals,
        fct_player_game_logs.blocks,
        fct_player_game_logs.turnovers,
        fct_player_game_logs.plus_minus
    FROM gold.fct_player_game_logs
    INNER JOIN opposed ON fct_player_game_logs.game_id = opposed.game_id
    WHERE fct_player_game_logs.player_id IN (:player_a, :player_b)
    ORDER BY
        fct_player_game_logs.game_date DESC,
        fct_player_game_logs.game_id,
        fct_player_game_logs.player_id
    """
)


def _mean(values: list[float | int | None]) -> float | None:
    present = [float(value) for value in values if value is not None]
    if not present:
        return None
    return round(sum(present) / len(present), 1)


def build_head_to_head(
    players: list[dict],
    logs: list[dict],
    player_ids: list[UUID],
) -> dict:
    names = {row["player_id"]: row["full_name"] for row in players}
    by_player: dict[UUID, list[dict]] = {player_id: [] for player_id in player_ids}
    games: list[dict] = []
    grouped: dict[str, dict] = {}

    for row in logs:
        player_id = row["player_id"]
        if player_id in by_player:
            by_player[player_id].append(row)
        game_id = row["game_id"]
        game = grouped.get(game_id)
        if game is None:
            game = {
                "game_id": game_id,
                "game_date": row["game_date"],
                "season": row["season"],
                "matchup": row["matchup"],
                "lines": [],
            }
            grouped[game_id] = game
            games.append(game)
        game["lines"].append(
            {
                "player_id": player_id,
                "full_name": names.get(player_id) or row["full_name"],
                "team_abbreviation": row["team_abbreviation"],
                "opponent_abbreviation": row["opponent_abbreviation"],
                "location": row["location"],
                "result": row["result"],
                "minutes": row["minutes"],
                "points": row["points"],
                "rebounds": row["rebounds"],
                "assists": row["assists"],
                "steals": row.get("steals"),
                "blocks": row.get("blocks"),
                "turnovers": row.get("turnovers"),
                "plus_minus": row.get("plus_minus"),
            }
        )

    for game in games:
        game["lines"].sort(key=lambda line: player_ids.index(line["player_id"]))

    averages = []
    for player_id in player_ids:
        rows = by_player[player_id]
        averages.append(
            {
                "player_id": player_id,
                "full_name": names[player_id],
                "games": len(rows),
                "mpg": _mean([row["minutes"] for row in rows]),
                "ppg": _mean([row["points"] for row in rows]),
                "rpg": _mean([row["rebounds"] for row in rows]),
                "apg": _mean([row["assists"] for row in rows]),
                "plus_minus": _mean([row.get("plus_minus") for row in rows]),
            }
        )

    return {
        "games_played": len(games),
        "players": averages,
        "games": games,
    }


def compare_players_stmt(order_column: str):
    order_expr = COMPARE_ORDER_EXPR.get(order_column)
    if order_expr is None:
        raise ValueError(f"Unsupported compare order column '{order_column}'")
    return text(
        f"""
        WITH career_plus_minus AS (
            SELECT
                player_id,
                round(avg(plus_minus)::numeric, 1) AS career_avg_plus_minus
            FROM gold.fct_player_game_logs
            WHERE player_id IN :player_ids
            GROUP BY player_id
        ),
        {REGULAR_SEASON_MVP_CTES},
        playoff_mvp AS (
            SELECT
                fct_player_mvp_scores.player_id,
                fct_player_mvp_scores.mvp_score,
                fct_player_mvp_scores.mvp_rank
            FROM gold.fct_player_mvp_scores
            INNER JOIN mvp_season ON fct_player_mvp_scores.season = mvp_season.season
            WHERE fct_player_mvp_scores.season_type = 'Playoffs'
        )
        SELECT
            dim_players.player_id,
            dim_players.full_name,
            dim_teams.abbreviation AS team_abbreviation,
            dim_players.position,
            coalesce(dim_players.career_games_played, 0) AS career_games_played,
            coalesce(dim_players.seasons_played, 0) AS seasons_played,
            dim_players.first_season,
            dim_players.last_season,
            dim_players.career_ppg,
            dim_players.career_rpg,
            dim_players.career_apg,
            career_plus_minus.career_avg_plus_minus,
            mvp_season.season AS mvp_season,
            regular_season_mvp.mvp_score,
            regular_season_mvp.mvp_rank,
            playoff_mvp.mvp_score AS playoff_mvp_score,
            playoff_mvp.mvp_rank AS playoff_mvp_rank
        FROM gold.dim_players
        CROSS JOIN mvp_season
        LEFT JOIN gold.dim_teams ON dim_players.team_id = dim_teams.team_id
        LEFT JOIN career_plus_minus ON dim_players.player_id = career_plus_minus.player_id
        LEFT JOIN regular_season_mvp ON dim_players.player_id = regular_season_mvp.player_id
        LEFT JOIN playoff_mvp ON dim_players.player_id = playoff_mvp.player_id
        WHERE dim_players.player_id IN :player_ids
        ORDER BY
        {order_expr} DESC NULLS LAST,
        dim_players.full_name
        """
    ).bindparams(bindparam("player_ids", expanding=True))


# Display order: the overall number first, then the box score, then context.
PLAYER_TREND_STATS = (
    "mvp_game_score",
    "game_score",
    "points",
    "rebounds",
    "assists",
    "steals",
    "blocks",
    "three_pointers_made",
    "turnovers",
    "true_shooting_pct",
    "plus_minus",
    "minutes",
)

# `<stat>_<field>` columns of fct_player_trends, folded into one entry per stat.
PLAYER_TREND_WINDOWS = ("last_10", "baseline", "season", "change", "z", "changed", "games")

_PLAYER_TREND_STAT_COLUMNS = tuple(
    f"{stat}_{window}" for stat in PLAYER_TREND_STATS for window in PLAYER_TREND_WINDOWS
)

PLAYER_TREND_COLUMNS = ",\n        ".join(
    [
        "fct_player_trends.player_id",
        "dim_players.full_name",
        "fct_player_trends.team_id",
        "fct_player_trends.season",
        "fct_player_trends.games_played",
        "fct_player_trends.window_games",
        "fct_player_trends.baseline_games",
        "fct_player_trends.window_start_date",
        "fct_player_trends.window_end_date",
        "fct_player_trends.trend_direction",
        "fct_player_trends.trend_rank",
    ]
    + [f"fct_player_trends.{column}" for column in _PLAYER_TREND_STAT_COLUMNS]
)

# The mart holds only the current Regular Season. An unqualified player has a
# row but no trend, so the route reports nothing rather than a half-empty one.
PLAYER_TREND = text(
    f"""
    SELECT
        {PLAYER_TREND_COLUMNS}
    FROM gold.fct_player_trends
    INNER JOIN gold.dim_players
        ON fct_player_trends.player_id = dim_players.player_id
    WHERE
        fct_player_trends.player_id = :player_id
        AND fct_player_trends.is_qualified
    """
)


def trend_from_row(row: dict) -> dict:
    """Fold the mart's wide `<stat>_<window>` columns into one entry per stat."""
    trend = {key: value for key, value in row.items() if key not in _PLAYER_TREND_STAT_COLUMNS}
    trend["stats"] = [
        {"stat": stat, **{window: row[f"{stat}_{window}"] for window in PLAYER_TREND_WINDOWS}}
        for stat in PLAYER_TREND_STATS
    ]
    for stat in trend["stats"]:
        stat["games"] = stat["games"] or []
    return trend
