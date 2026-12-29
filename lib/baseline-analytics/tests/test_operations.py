"""Named Cube operations with a scripted client (no live Cube)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from uuid import UUID

import pytest
from baseline_analytics.errors import UnknownMemberError
from baseline_analytics.operations import CubeAnalytics
from baseline_analytics.queries import (
    PLAYER_COMPARE_DIMENSIONS,
    PLAYER_SALARY_DIMENSIONS,
    biggest_upsets_query,
    current_nba_season,
    daily_highlights_query,
    game_odds_query,
    game_predictions_query,
    games_schedule_query,
    mvp_ladder_query,
    normalize_conference,
    normalize_mvp_season_type,
    play_by_play_query,
    player_back_to_backs_query,
    player_game_log_query,
    player_ids_query,
    player_injuries_query,
    player_mvp_scores_query,
    player_salary_query,
    player_season_stats_query,
    project_compare_stats,
    reddit_posts_query,
    resolve_location_filters,
    search_players_query,
    standings_query,
    team_contracts_query,
    team_record_query,
    transaction_participants_query,
    transactions_query,
)


class ScriptedCubeClient:
    def __init__(self, loads: list[list[dict]]):
        self.loads = list(loads)
        self.queries: list[dict] = []

    def load(self, query: dict) -> list[dict]:
        self.queries.append(query)
        if not self.loads:
            return []
        return self.loads.pop(0)

    def meta_summary(self) -> str:
        return "## players\n"


PLAYER_CURRY = UUID("00000000-0000-4000-8000-000000000001")
PLAYER_LEBRON = UUID("00000000-0000-4000-8000-000000000002")
PLAYER_KAWHI = UUID("00000000-0000-4000-8000-000000000003")
TEAM_GSW = UUID("7bf8726a-a852-452d-b81f-14839127c5fb")
TEAM_OKC = UUID("bc007f7f-f88d-4699-8325-e2f5a3e32183")
TEAM_LAL = UUID("8cbd46d2-8092-4b1e-8b24-f31c7692cadd")
GAME_ONE = UUID("00000000-0000-4000-8000-000000000101")


@pytest.mark.unit
def test_analytics_named_operations() -> None:
    client = ScriptedCubeClient(
        [
            [{"player_id": PLAYER_CURRY, "full_name": "Stephen Curry", "abbreviation": "GSW"}],
            [
                {
                    "player_id": PLAYER_CURRY,
                    "full_name": "Stephen Curry",
                    "career_games_played": 10,
                    "career_ppg": 30,
                    "seasons_played": 2,
                    "current_season_salary": "55772427",
                }
            ],
            [{"teams_played": 1}],
            [
                {
                    "player_id": PLAYER_CURRY,
                    "full_name": "Stephen Curry",
                    "career_games_played": 10,
                    "career_ppg": 30,
                }
            ],
            [
                {
                    "back_to_back_games": 3,
                    "games_played_in_b2b": 2,
                    "games_sat_in_b2b": 1,
                    "avg_points_b2b": "24.0",
                    "avg_points_non_b2b": "27.0",
                    "avg_points": "26.0",
                }
            ],
            [
                {
                    "player_id": PLAYER_LEBRON,
                    "full_name": "LeBron James",
                    "career_games_played": 20,
                    "career_ppg": 27,
                },
                {
                    "player_id": PLAYER_CURRY,
                    "full_name": "Stephen Curry",
                    "career_games_played": 10,
                    "career_ppg": 30,
                },
            ],
            [
                {"player_id": PLAYER_LEBRON, "teams_played": 2},
                {"player_id": PLAYER_CURRY, "teams_played": 1},
            ],
            [
                {
                    "team_id": TEAM_GSW,
                    "abbreviation": "GSW",
                    "team_name": "Golden State Warriors",
                    "current_season_payroll": 180000000,
                }
            ],
            [
                {
                    "team_id": TEAM_GSW,
                    "team_abbreviation": "GSW",
                    "team_name": "Golden State Warriors",
                    "wins": 3,
                    "losses": 1,
                    "games": 4,
                }
            ],
            [{"game_id": GAME_ONE, "result": "W"}],
            [{"season": "2024-25"}],
            [
                {
                    "team_id": TEAM_OKC,
                    "abbreviation": "OKC",
                    "team_name": "Thunder",
                    "conference": "West",
                    "conference_rank": 1,
                    "team_wins": 50,
                    "team_losses": 10,
                    "win_pct": 0.833,
                    "games_back": 0,
                }
            ],
            [{"season": "2024-25"}],
            [
                {
                    "team_id": TEAM_OKC,
                    "abbreviation": "OKC",
                    "team_name": "Thunder",
                    "conference": "West",
                    "conference_rank": 1,
                    "team_wins": 50,
                    "team_losses": 10,
                    "win_pct": 0.833,
                    "games_back": 0,
                }
            ],
        ]
    )
    analytics = CubeAnalytics(client)
    assert analytics.search_players("Curry")[0]["full_name"] == "Stephen Curry"
    career = analytics.get_career_stats(PLAYER_CURRY)
    assert career is not None
    assert career["total_points"] == 300
    assert career["teams_played_for"] == 1
    b2b = analytics.get_back_to_back_stats(PLAYER_CURRY, "2024-25")
    assert b2b["total_back_to_backs"] == 3
    assert b2b["games_played_in_b2b"] == 2
    assert b2b["games_sat_in_b2b"] == 1
    assert b2b["avg_pts_b2b"] == 24.0
    assert "total_b2b_games" not in b2b
    assert "avg_pts_in_b2b" not in b2b
    compared = analytics.compare_players([PLAYER_LEBRON, PLAYER_CURRY])
    assert compared[0]["full_name"] == "LeBron James"
    assert compared[0]["teams_played_for"] == 2
    team = analytics.find_team("GSW")
    assert team is not None
    assert team["current_season_payroll"] == 180000000
    record = analytics.get_team_record("GSW", arena_city="Chicago")
    assert record["wins"] == 3
    assert record["win_pct"] == 0.75
    assert record["game_list"]
    standings = analytics.list_standings()
    assert standings[0]["abbreviation"] == "OKC"
    assert standings[0]["wins"] == 50
    assert analytics.get_team_standing(TEAM_OKC)["abbreviation"] == "OKC"
    assert analytics.get_player_game_log(GAME_ONE) == []
    assert analytics.get_player(PLAYER_KAWHI) is None
    assert analytics.get_career_stats(PLAYER_KAWHI) is None
    with pytest.raises(ValueError):
        analytics.compare_players([PLAYER_CURRY])


@pytest.mark.unit
def test_team_record_fills_name_when_no_games() -> None:
    client = ScriptedCubeClient(
        [
            [],
            [],
            [
                {
                    "team_id": TEAM_GSW,
                    "abbreviation": "GSW",
                    "team_name": "Golden State Warriors",
                }
            ],
        ]
    )
    analytics = CubeAnalytics(client)
    record = analytics.get_team_record("GSW", arena_city="Chicago", since_season="2010-11")
    assert record["games"] == 0
    assert record["wins"] == 0
    assert record["abbreviation"] == "GSW"
    assert record["team_name"] == "Golden State Warriors"
    assert record["game_list"] == []


@pytest.mark.unit
def test_run_cube_query_rejects_unknown() -> None:
    class Rejecting:
        def load(self, query):
            raise UnknownMemberError("Unknown Cube member(s): mystery.ppg")

        def meta_summary(self) -> str:
            return ""

    analytics = CubeAnalytics(Rejecting())  # type: ignore[arg-type]
    with pytest.raises(UnknownMemberError):
        analytics.run_cube_query({"measures": ["mystery.ppg"]})
    assert analytics.meta_summary() == ""


@pytest.mark.unit
def test_query_builders() -> None:
    assert current_nba_season(date(2025, 10, 1)) == "2025-26"
    assert current_nba_season(date(2026, 2, 1)) == "2025-26"
    search = search_players_query("kawhi")
    assert search["filters"][0]["operator"] == "contains"
    # Accented or not, the search hits the folded column with a folded needle.
    assert search_players_query("Jokić")["filters"] == search_players_query("Jokic")["filters"]
    assert search_players_query("Jokić")["filters"][0] == {
        "member": "players.full_name_ascii",
        "operator": "contains",
        "values": ["Jokic"],
    }
    b2b = player_back_to_backs_query(PLAYER_CURRY, "2024-25")
    assert "player_game_logs.avg_points_b2b" in b2b["measures"]
    assert "player_game_logs.games_played_in_b2b" in b2b["measures"]
    assert "player_game_logs.games_sat_in_b2b" in b2b["measures"]
    assert "player_season_stats.ppg" in player_season_stats_query(PLAYER_CURRY)["dimensions"]
    assert games_schedule_query(season="2024-25", status="Scheduled")["filters"][0]["values"] == [
        "2024-25"
    ]
    assert game_predictions_query(upcoming=True)["filters"][0]["operator"] == "notEquals"
    assert (
        player_injuries_query(player_id=PLAYER_CURRY)["filters"][0]["member"]
        == "player_injuries.player_id"
    )
    assert game_odds_query()["dimensions"][0] == "game_odds.odds_event_id"
    upcoming = game_odds_query(now=datetime(2026, 10, 20, 23, 30, tzinfo=UTC))
    assert upcoming["filters"] == [
        {
            "member": "game_odds.commence_time",
            "operator": "afterDate",
            "values": ["2026-10-20T23:30:00"],
        }
    ]
    by_game = game_odds_query(game_id=UUID("00000000-0000-0000-0000-000000000001"))
    assert [f["member"] for f in by_game["filters"]] == ["game_odds.game_id"]
    pbp = play_by_play_query(GAME_ONE, 999)
    assert pbp["limit"] == 500
    assert pbp["filters"][0]["values"] == [str(GAME_ONE)]
    reddit = reddit_posts_query("thread", 10)
    assert reddit["limit"] == 10
    assert "standings.division_rank" in standings_query()["dimensions"]
    query, applied = team_record_query(
        "gsw",
        opponent_abbreviation="chi",
        location="home",
        since_season="2010-11",
        season="2024-25",
        arena_city="Chicago",
    )
    assert applied["team_abbreviation"] == "GSW"
    assert applied["arena_city"] == "Chicago"
    assert applied["since_season"] == "2010-11"
    assert applied["season"] == "2024-25"
    assert applied["location"] == "home"
    assert query["measures"] == ["team_games.wins", "team_games.losses", "team_games.games"]
    assert resolve_location_filters("home", None) == ("home", None)
    assert resolve_location_filters("Chicago", None) == (None, "Chicago")
    assert normalize_conference("western") == "West"
    assert normalize_conference("  ") is None
    assert normalize_conference("Central") == "Central"
    standings = standings_query(season="2024-25", conference="east")
    assert standings["filters"][1]["values"] == ["East"]
    rows = [
        {"player_id": PLAYER_CURRY, "full_name": "A", "career_ppg": 20, "career_games_played": 10}
    ]
    projected = project_compare_stats(rows, ["ppg", "games", "ppg"])
    assert "career_ppg" in projected[0]
    defaulted = project_compare_stats(rows)
    assert defaulted[0]["player_id"] == PLAYER_CURRY
    compare_query = player_ids_query([PLAYER_LEBRON, PLAYER_CURRY])
    assert compare_query["dimensions"] == list(PLAYER_COMPARE_DIMENSIONS)
    assert "players.height" not in compare_query["dimensions"]
    salary_query = player_salary_query(PLAYER_CURRY)
    assert salary_query["dimensions"] == list(PLAYER_SALARY_DIMENSIONS)
    season_query = player_season_stats_query(PLAYER_CURRY)
    assert "players.full_name" in season_query["dimensions"]
    assert "player_season_stats.first_game_date" not in season_query["dimensions"]


@pytest.mark.unit
def test_new_named_cube_operations() -> None:
    client = ScriptedCubeClient(
        [
            [{"player_id": PLAYER_CURRY, "season": "2024-25", "ppg": 24.5, "games_played": 70}],
            [
                {
                    "player_id": PLAYER_CURRY,
                    "player_name": "Stephen Curry",
                    "season": "2024-25",
                    "salary": "100",
                    "remaining_guaranteed": "100",
                }
            ],
            [
                {
                    "team_id": TEAM_GSW,
                    "team_abbreviation": "GSW",
                    "team_name": "Warriors",
                    "season": "2024-25",
                    "total_salary": 180000000,
                }
            ],
            [{"game_id": GAME_ONE, "status": "Scheduled"}],
            [{"game_id": GAME_ONE, "model_wp": 0.58, "model_version": "elo-v0"}],
            [{"player_name": "Kawhi Leonard", "description": "knee"}],
            [{"game_id": GAME_ONE, "market": "h2h"}],
            [{"game_id": GAME_ONE, "action_number": 1}],
            [{"reddit_id": "abc", "title": "thread"}],
        ]
    )
    analytics = CubeAnalytics(client)
    assert analytics.get_player_season_stats(PLAYER_CURRY)[0]["ppg"] == 24.5
    contract = analytics.get_player_contract(PLAYER_CURRY, "2024-25")
    assert contract is not None
    assert contract["source"] == "player_contracts"
    payroll = analytics.get_team_payroll("GSW", "2024-25")
    assert payroll is not None
    assert payroll["source"] == "team_payroll"
    assert analytics.get_games_schedule(status="Scheduled")[0]["status"] == "Scheduled"
    assert analytics.get_game_predictions(upcoming=True)[0]["model_wp"] == 0.58
    assert analytics.get_player_injuries(team_abbreviation="LAC")[0]["description"] == "knee"
    assert analytics.get_game_odds()[0]["market"] == "h2h"
    assert analytics.get_play_by_play(GAME_ONE)[0]["action_number"] == 1
    assert analytics.get_reddit_posts("thread")[0]["reddit_id"] == "abc"


@pytest.mark.unit
def test_player_contract_snapshot_omits_profile_dims() -> None:
    client = ScriptedCubeClient(
        [
            [
                {
                    "player_id": PLAYER_CURRY,
                    "full_name": "Stephen Curry",
                    "current_contract_season": "2026-27",
                    "current_season_salary": 62587158,
                    "current_remaining_guaranteed": 62587158,
                }
            ]
        ]
    )
    analytics = CubeAnalytics(client)
    contract = analytics.get_player_contract(PLAYER_CURRY)
    assert contract == {
        "player_id": PLAYER_CURRY,
        "full_name": "Stephen Curry",
        "current_contract_season": "2026-27",
        "current_season_salary": 62587158,
        "current_remaining_guaranteed": 62587158,
    }
    assert "height" not in contract
    assert client.queries[0]["dimensions"] == list(PLAYER_SALARY_DIMENSIONS)


@pytest.mark.unit
def test_list_standings_reads_derived_rows_from_standings() -> None:
    client = ScriptedCubeClient(
        [
            [{"season": "2026-27"}],
            [
                {
                    "team_id": TEAM_OKC,
                    "abbreviation": "OKC",
                    "team_name": "Oklahoma City Thunder",
                    "season": "2026-27",
                    "conference": "West",
                    "conference_rank": 1,
                    "team_wins": 2,
                    "team_losses": 0,
                    "win_pct": 1.0,
                    "games_back": 0,
                    "streak": "W2",
                    "last_10": "2-0",
                    "record_source": "games",
                }
            ],
        ]
    )
    analytics = CubeAnalytics(client)
    rows = analytics.list_standings(conference="West")
    assert rows[0]["abbreviation"] == "OKC"
    assert rows[0]["season"] == "2026-27"
    assert rows[0]["conference_rank"] == 1
    assert rows[0]["streak"] == "W2"
    assert rows[0]["record_source"] == "games"
    assert client.queries[0]["dimensions"] == ["standings.season"]
    assert client.queries[1]["filters"][0]["values"] == ["2026-27"]
    # fct_standings already covers seasons without a scrape; nothing reads team_games.
    assert all("team_games" not in str(query) for query in client.queries)


@pytest.mark.unit
def test_list_standings_empty_without_any_season() -> None:
    client = ScriptedCubeClient([[], []])
    assert CubeAnalytics(client).list_standings() == []
    assert len(client.queries) == 2


def equals_filter(member: str, value: str) -> dict:
    return {"member": member, "operator": "equals", "values": [value]}


@pytest.mark.unit
def test_games_schedule_query_team_filters() -> None:
    home = equals_filter("games_schedule.home_team", "DET")
    away = equals_filter("games_schedule.away_team", "DET")
    assert games_schedule_query(team_abbreviation="det")["filters"] == [{"or": [home, away]}]
    # "In Chicago" is the team's away game against the Bulls.
    assert games_schedule_query(
        team_abbreviation="DET", opponent_abbreviation="CHI", location="away"
    )["filters"] == [away, equals_filter("games_schedule.home_team", "CHI")]
    assert games_schedule_query(
        team_abbreviation="DET", opponent_abbreviation="CHI", location="home"
    )["filters"] == [home, equals_filter("games_schedule.away_team", "CHI")]
    either = games_schedule_query(team_abbreviation="DET", opponent_abbreviation="CHI")["filters"]
    assert either == [
        {
            "or": [
                {"and": [home, equals_filter("games_schedule.away_team", "CHI")]},
                {"and": [equals_filter("games_schedule.home_team", "CHI"), away]},
            ]
        }
    ]
    # An opponent alone is that team's schedule; a team against itself is too.
    assert games_schedule_query(opponent_abbreviation="DET")["filters"] == [{"or": [home, away]}]
    assert games_schedule_query(team_abbreviation="DET", opponent_abbreviation="DET")[
        "filters"
    ] == [{"or": [home, away]}]
    assert games_schedule_query(team_abbreviation="DET", limit=1)["limit"] == 1
    assert games_schedule_query(team_abbreviation="DET")["limit"] == 50
    dated = games_schedule_query(from_date="2026-10-09", to_date="2026-10-31")["filters"]
    assert [item["operator"] for item in dated] == ["afterOrOnDate", "beforeOrOnDate"]
    assert dated[0]["values"] == ["2026-10-09"]


@pytest.mark.unit
def test_team_contracts_default_to_the_current_contract_season() -> None:
    team = {"team_id": TEAM_GSW, "abbreviation": "GSW", "current_contract_season": "2026-27"}
    contract = {
        "player_id": PLAYER_CURRY,
        "player_name": "Stephen Curry",
        "team_abbreviation": "GSW",
        "season": "2026-27",
        "salary": "62587158",
        "remaining_guaranteed": "62587158",
    }
    client = ScriptedCubeClient([[team], [contract], [team], [], [], [{"team_id": TEAM_GSW}]])
    analytics = CubeAnalytics(client)

    rows = analytics.get_team_contracts("gsw")
    assert rows == [
        {
            "player_id": PLAYER_CURRY,
            "full_name": "Stephen Curry",
            "team_abbreviation": "GSW",
            "current_contract_season": "2026-27",
            "current_season_salary": 62587158,
            "current_remaining_guaranteed": 62587158,
        }
    ]
    assert client.queries[1] == team_contracts_query("GSW", "2026-27")
    assert client.queries[1]["order"] == {"player_contracts.salary": "desc"}

    assert analytics.get_team_contracts("GSW", "2030-31") == []
    assert client.queries[3]["filters"][1]["values"] == ["2030-31"]
    # Unknown team, then a team with no contract season on file.
    assert analytics.get_team_contracts("ZZZ") is None
    assert analytics.get_team_contracts("GSW") == []


@pytest.mark.unit
def test_transactions_queries_build_optional_filters() -> None:
    bare = transactions_query()
    assert bare["filters"] == []
    assert bare["order"] == {"transactions.transaction_date": "desc"}

    filtered = transactions_query(season="2025-26", search=" traded ", limit=500)
    members = [item["member"] for item in filtered["filters"]]
    assert members == ["transactions.season", "transactions.description"]
    # Whitespace-only input is not a filter, and the limit is clamped.
    assert filtered["filters"][1]["values"] == ["traded"]
    assert filtered["limit"] == 200
    assert transactions_query(season="   ", search="  ")["filters"] == []

    participants = transaction_participants_query(
        player_id=PLAYER_CURRY,
        team_abbreviation="atl",
        season="2025-26",
    )
    assert [item["member"] for item in participants["filters"]] == [
        "transaction_participants.player_id",
        "transaction_participants.team_abbreviation",
        "transaction_participants.season",
    ]
    # Abbreviations are upper-cased so a lowercase tool argument still matches.
    assert participants["filters"][1]["values"] == ["ATL"]
    assert transaction_participants_query()["filters"] == []


@pytest.mark.unit
def test_mvp_queries_and_season_types() -> None:
    assert normalize_mvp_season_type(None) == "Regular Season"
    assert normalize_mvp_season_type(" regular ") == "Regular Season"
    assert normalize_mvp_season_type("Playoffs") == "Playoffs"
    assert normalize_mvp_season_type("postseason") == "Playoffs"
    # Play-in and the Cup final are never scored, so asking for them is an error, not [].
    with pytest.raises(ValueError, match="not scored"):
        normalize_mvp_season_type("PlayIn")

    ladder = mvp_ladder_query("2025-26", "Playoffs", limit=500)
    assert ladder["filters"] == [
        {"member": "player_mvp_scores.season", "operator": "equals", "values": ["2025-26"]},
        {"member": "player_mvp_scores.season_type", "operator": "equals", "values": ["Playoffs"]},
    ]
    assert ladder["order"] == {"player_mvp_scores.mvp_rank": "asc"}
    assert ladder["limit"] == 100
    assert mvp_ladder_query("2025-26")["limit"] == 25

    history = player_mvp_scores_query(PLAYER_CURRY)
    assert [item["member"] for item in history["filters"]] == ["player_mvp_scores.player_id"]
    assert list(history["order"]) == ["player_mvp_scores.season", "player_mvp_scores.season_type"]
    assert len(player_mvp_scores_query(PLAYER_CURRY, "2024-25")["filters"]) == 2

    log_dims = player_game_log_query(PLAYER_CURRY, "2025-26")["dimensions"]
    assert "player_game_logs.mvp_game_score" in log_dims
    assert "player_game_logs.season_type" in log_dims
    assert "player_game_logs.injury_status" in log_dims


@pytest.mark.unit
def test_mvp_ladder_resolves_latest_season() -> None:
    client = ScriptedCubeClient(
        [
            [{"season": "2025-26", "count": "450"}],
            [
                {
                    "player_id": str(PLAYER_CURRY),
                    "full_name": "Stephen Curry",
                    "abbreviation": "GSW",
                    "season": "2025-26",
                    "season_type": "Regular Season",
                    "mvp_rank": "1",
                    "mvp_score": "27.4",
                    "availability_multiplier": "0.994",
                    "games_played": "70",
                    "team_games": "82",
                    "win_pct": "0.643",
                }
            ],
            [
                {
                    "player_id": str(PLAYER_CURRY),
                    "full_name": "Stephen Curry",
                    "season": "2024-25",
                    "season_type": "Playoffs",
                    "mvp_rank": 3,
                    "mvp_score": 25.0,
                }
            ],
        ]
    )
    analytics = CubeAnalytics(client)

    ladder = analytics.get_mvp_ladder(season_type="regular")
    assert ladder["season"] == "2025-26"
    assert ladder["season_type"] == "Regular Season"
    leader = ladder["players"][0]
    assert leader["player_id"] == PLAYER_CURRY
    assert leader["team_abbreviation"] == "GSW"
    assert leader["mvp_rank"] == 1
    assert leader["mvp_score"] == 27.4
    assert leader["team_games"] == 82
    assert leader["wins"] is None
    assert client.queries[1]["filters"][0]["values"] == ["2025-26"]

    history = analytics.get_player_mvp_scores(PLAYER_CURRY, "2024-25")
    assert history[0]["season_type"] == "Playoffs"
    assert history[0]["mvp_rank"] == 3

    empty = CubeAnalytics(ScriptedCubeClient([]))
    assert empty.get_mvp_ladder() == {
        "season": None,
        "season_type": "Regular Season",
        "players": [],
    }
    explicit = ScriptedCubeClient([[]])
    CubeAnalytics(explicit).get_mvp_ladder(season="2023-24", season_type="Playoffs")
    # An explicit season skips the latest-season lookup.
    assert len(explicit.queries) == 1


@pytest.mark.unit
def test_biggest_upsets_resolves_latest_season() -> None:
    client = ScriptedCubeClient(
        [
            [{"season": "2026-27", "upsets": "12"}],
            [
                {
                    "game_id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
                    "season": "2026-27",
                    "season_type": "Regular Season",
                    "game_date": "2026-10-25T00:00:00.000",
                    "away_team_abbreviation": "GSW",
                    "home_team_abbreviation": "LAC",
                    "away_score": "115",
                    "home_score": "118",
                    "underdog_team_abbreviation": "LAC",
                    "underdog_market_wp": "0.3699",
                    "underdog_fair_moneyline": "170",
                    "underdog_best_moneyline": "160",
                    "bookmaker_count": "1",
                    "upset_magnitude": "0.9945",
                    "upset_rank": "1",
                    "model_winner_wp": "0.47",
                    "model_called_upset": False,
                }
            ],
        ]
    )
    result = CubeAnalytics(client).get_biggest_upsets(limit=500)
    assert result["season"] == "2026-27"
    top = result["upsets"][0]
    assert top["underdog_team_abbreviation"] == "LAC"
    assert top["underdog_fair_moneyline"] == 170
    assert top["upset_rank"] == 1
    assert top["model_called_upset"] is False
    assert client.queries[0]["filters"][0]["member"] == "game_upsets.is_upset"
    ladder = client.queries[1]
    assert ladder["limit"] == 50
    assert ladder["order"] == {"game_upsets.upset_magnitude": "desc"}
    assert {"member": "game_upsets.season", "operator": "equals", "values": ["2026-27"]} in ladder[
        "filters"
    ]

    empty = CubeAnalytics(ScriptedCubeClient([]))
    assert empty.get_biggest_upsets() == {"season": None, "season_type": None, "upsets": []}

    explicit = ScriptedCubeClient([[{"model_called_upset": None}]])
    rows = CubeAnalytics(explicit).get_biggest_upsets(season="2026-27", season_type=" Playoffs ")
    assert rows["upsets"][0]["model_called_upset"] is None
    assert len(explicit.queries) == 1
    assert biggest_upsets_query("2026-27", "Playoffs")["filters"][-1]["values"] == ["Playoffs"]
    assert biggest_upsets_query("2026-27")["limit"] == 10


@pytest.mark.unit
def test_daily_highlights_resolves_latest_day() -> None:
    client = ScriptedCubeClient(
        [
            [{"game_date": "2026-01-12T00:00:00.000"}],
            [
                {
                    "highlight_id": "abc",
                    "game_id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
                    "game_date": "2026-01-12T00:00:00.000",
                    "season": "2025-26",
                    "season_type": "Regular Season",
                    "highlight_type": "win_streak",
                    "subject_type": "team",
                    "player_name": None,
                    "team_abbreviation": "OKC",
                    "away_team_abbreviation": "OKC",
                    "home_team_abbreviation": "UTA",
                    "away_score": "131",
                    "home_score": "101",
                    "headline": "Thunder win 15th straight",
                    "detail": "OKC 131, UTA 101.",
                    "stat_name": "games",
                    "stat_value": "15",
                    "score": "16.00",
                    "game_rank": "1",
                    "day_rank": "1",
                    "is_featured": True,
                }
            ],
        ]
    )
    result = CubeAnalytics(client).get_daily_highlights(season="2025-26", limit=500)
    assert result["game_date"] == "2026-01-12"
    top = result["highlights"][0]
    assert top["headline"] == "Thunder win 15th straight"
    assert top["game_date"] == "2026-01-12"
    assert top["stat_value"] == 15.0
    assert top["score"] == 16.0
    assert top["day_rank"] == 1
    assert top["away_score"] == 131
    assert top["is_featured"] is True

    latest, day = client.queries
    assert latest["order"] == {"daily_highlights.game_date": "desc"}
    assert latest["limit"] == 1
    assert latest["filters"] == [
        {"member": "daily_highlights.season", "operator": "equals", "values": ["2025-26"]}
    ]
    assert day["limit"] == 100
    assert day["order"] == {"daily_highlights.score": "desc"}
    assert day["filters"] == [
        {
            "member": "daily_highlights.game_date",
            "operator": "inDateRange",
            "values": ["2026-01-12", "2026-01-12"],
        },
        {"member": "daily_highlights.game_rank", "operator": "equals", "values": ["1"]},
    ]


@pytest.mark.unit
def test_daily_highlights_explicit_date_and_empty_warehouse() -> None:
    # An explicit date skips the lookup, and a timestamp is cut to its day.
    explicit = ScriptedCubeClient([[{"game_date": None, "headline": "x"}]])
    result = CubeAnalytics(explicit).get_daily_highlights(
        game_date="2025-12-25T00:00:00.000", all_candidates=True
    )
    assert result["game_date"] == "2025-12-25"
    assert result["highlights"][0]["game_date"] is None
    assert len(explicit.queries) == 1
    # Runners-up included: no game_rank filter.
    assert [item["member"] for item in explicit.queries[0]["filters"]] == [
        "daily_highlights.game_date"
    ]

    empty = CubeAnalytics(ScriptedCubeClient([[]]))
    assert empty.get_daily_highlights() == {"game_date": None, "highlights": []}
    assert empty.client.queries[0]["filters"] == []

    assert daily_highlights_query("2026-01-12")["limit"] == 15


@pytest.mark.unit
def test_team_flow_reads_blown_leads_and_comebacks() -> None:
    client = ScriptedCubeClient(
        [
            [{"games": "82", "blown_leads": "9", "biggest_lead_blown": "21", "comeback_wins": "7"}],
            [{"team_id": TEAM_GSW, "abbreviation": "GSW", "team_name": "Warriors"}],
        ]
    )
    flow = CubeAnalytics(client).get_team_flow("gsw", "2025-26")
    assert flow["abbreviation"] == "GSW"
    assert flow["team_name"] == "Warriors"
    assert (flow["games"], flow["blown_leads"], flow["comeback_wins"]) == (82, 9, 7)
    assert flow["biggest_comeback"] is None
    assert flow["filters_applied"] == {"team_abbreviation": "GSW", "season": "2025-26"}
    assert client.queries[0]["filters"][1]["values"] == ["2025-26"]


@pytest.mark.unit
def test_team_flow_counts_games_at_a_chosen_margin() -> None:
    client = ScriptedCubeClient(
        [
            [{"games": "20", "blown_leads": "1", "biggest_lead_blown": "18", "comeback_wins": "3"}],
            [{"team_id": TEAM_GSW, "abbreviation": "GSW", "team_name": "Warriors"}],
            [
                {
                    "game_id": "g1",
                    "game_date": "2026-11-01T00:00:00.000",
                    "opponent_abbreviation": "BOS",
                    "location": "home",
                    "lead_blown": "0",
                    "comeback_from": "16",
                },
                {
                    "game_id": "g2",
                    "game_date": "2026-10-28T00:00:00.000",
                    "opponent_abbreviation": "SAC",
                    "location": "away",
                    "lead_blown": "18",
                    "comeback_from": "0",
                },
                {
                    "game_id": "g3",
                    "game_date": "2026-10-25T00:00:00.000",
                    "opponent_abbreviation": "UTA",
                    "location": "home",
                    "lead_blown": "0",
                    "comeback_from": "22",
                },
            ],
        ]
    )
    flow = CubeAnalytics(client).get_team_flow("GSW", min_margin=15)
    assert (flow["min_margin"], flow["blown_leads"], flow["comeback_wins"]) == (15, 1, 2)
    # Biggest first, dates trimmed to the day.
    assert [(game["game_date"], game["margin"]) for game in flow["comeback_games"]] == [
        ("2026-10-25", 22),
        ("2026-11-01", 16),
    ]
    assert flow["blown_lead_games"][0]["opponent_abbreviation"] == "SAC"
    games_query = client.queries[-1]
    assert games_query["filters"][1]["or"][0] == {
        "member": "team_game_flow.lead_blown",
        "operator": "gte",
        "values": ["15"],
    }
    assert flow["filters_applied"]["min_margin"] == 15


@pytest.mark.unit
def test_team_flow_defaults_to_the_ten_point_measures() -> None:
    client = ScriptedCubeClient([[{"games": "5"}], []])
    flow = CubeAnalytics(client).get_team_flow("GSW")
    assert (flow["min_margin"], flow["blown_leads"]) == (10, 0)
    assert "comeback_games" not in flow
    assert len(client.queries) == 2


@pytest.mark.unit
def test_season_leaders_qualify_on_seventy_percent_of_the_most_games() -> None:
    client = ScriptedCubeClient(
        [
            [{"max_games_played": "20"}],
            [
                {
                    "player_id": str(PLAYER_CURRY),
                    "full_name": "Stephen Curry",
                    "abbreviation": "GSW",
                    "games_played": "18",
                    "ppg": "30.1",
                }
            ],
        ]
    )
    result = CubeAnalytics(client).get_season_leaders(
        "PPG", season="2025-26", team_abbreviation="gsw"
    )

    assert result["min_games"] == 14
    assert result["players"][0]["ppg"] == 30.1
    assert result["players"][0]["games_played"] == 18
    max_query, leaders_query = client.queries
    assert {"member": "teams.abbreviation", "operator": "equals", "values": ["GSW"]} in max_query[
        "filters"
    ]
    assert {
        "member": "player_season_stats.games_played",
        "operator": "gte",
        "values": ["14"],
    } in leaders_query["filters"]
    assert next(iter(leaders_query["order"])) == "player_season_stats.ppg"


@pytest.mark.unit
def test_season_leaders_without_games_and_unknown_stats() -> None:
    analytics = CubeAnalytics(ScriptedCubeClient([[{"max_games_played": None}]]))
    assert analytics.get_season_leaders("rpg", season="2025-26")["players"] == []
    with pytest.raises(ValueError, match="stat must be one of"):
        analytics.get_season_leaders("blocks")


@pytest.mark.unit
def test_trends_filter_qualified_rows_and_order_by_direction() -> None:
    row = {
        "player_id": str(PLAYER_CURRY),
        "full_name": "Stephen Curry",
        "is_qualified": "true",
        "trend_direction": "up",
        "trend_rank": "1",
        "mvp_game_score_change": "5.5",
    }
    client = ScriptedCubeClient([[row], [], [row], []])
    analytics = CubeAnalytics(client)

    up = analytics.get_trending_players("up", team_abbreviation="gsw")
    assert up[0]["is_qualified"] is True
    assert up[0]["trend_rank"] == 1
    assert up[0]["mvp_game_score_change"] == 5.5
    assert analytics.get_trending_players("down") == []
    assert analytics.get_player_trend(PLAYER_CURRY)["full_name"] == "Stephen Curry"
    assert analytics.get_player_trend(PLAYER_LEBRON) is None

    up_query, down_query = client.queries[:2]
    assert {
        "member": "player_trends.is_qualified",
        "operator": "equals",
        "values": ["true"],
    } in up_query["filters"]
    assert up_query["order"] == {"player_trends.trend_rank": "asc"}
    assert down_query["order"] == {"player_trends.trend_rank": "desc"}
    with pytest.raises(ValueError, match="direction"):
        analytics.get_trending_players("sideways")


@pytest.mark.unit
def test_team_stats_ranking_and_roster() -> None:
    stats = {
        "team_id": str(TEAM_GSW),
        "abbreviation": "GSW",
        "split": "season",
        "games": "20",
        "team_count": "30",
        "offensive_rating": "118.2",
        "offensive_rating_rank": "3",
    }
    client = ScriptedCubeClient(
        [
            [stats],
            [],
            [stats],
            [{"player_id": str(PLAYER_CURRY), "full_name": "Stephen Curry", "abbreviation": "GSW"}],
        ]
    )
    analytics = CubeAnalytics(client)

    row = analytics.get_team_stats("gsw")
    assert row is not None
    assert row["offensive_rating"] == 118.2
    assert row["offensive_rating_rank"] == 3
    assert row["team_count"] == 30
    assert analytics.get_team_stats("GSW", "last_10") is None
    ranked = analytics.get_team_stat_ranking("offensive_rating", worst=True)
    assert ranked[0]["abbreviation"] == "GSW"
    assert analytics.get_team_roster("GSW")[0]["full_name"] == "Stephen Curry"

    ranking_query = client.queries[2]
    assert ranking_query["order"] == {
        "team_stat_splits.offensive_rating_rank": "desc",
        "teams.team_name": "asc",
    }
    with pytest.raises(ValueError, match="split"):
        analytics.get_team_stats("GSW", "playoffs")
    with pytest.raises(ValueError, match="stat"):
        analytics.get_team_stat_ranking("blocks")
    with pytest.raises(ValueError, match="split"):
        analytics.get_team_stat_ranking("pace", split="playoffs")
