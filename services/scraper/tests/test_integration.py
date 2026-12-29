"""Scraper DB helper integration tests against Testcontainers Postgres."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from notify import StepOutcome
from pipeline import finish_run, record_source_runs, start_run
from sqlalchemy import delete, select, text

from db import get_session, upsert_rows
from models import (
    Game,
    GameExternalId,
    GameOdds,
    GamePrediction,
    PlayByPlay,
    Player,
    PlayerContract,
    PlayerExternalId,
    PlayerGameLog,
    Team,
    TeamExternalId,
    TeamPayroll,
    Transaction,
    TransactionParticipant,
)
from queries import SELECT_SOURCE_RUNS_FOR_RUN
from scrapers.games import _reconcile_moved_games, scrape_games

TEAM_HOME = UUID("00000000-0000-4000-8000-000000000201")
TEAM_AWAY = UUID("00000000-0000-4000-8000-000000000202")
PLAYER_ONE = UUID("00000000-0000-4000-8000-000000000301")
GAME_ONE = UUID("00000000-0000-4000-8000-000000000401")


def _teams(now: datetime) -> list[dict]:
    return [
        {
            "team_id": TEAM_HOME,
            "canonical_slug": "test-home",
            "abbreviation": "TST",
            "full_name": "Test Home",
            "city": "Home",
            "nickname": "Home",
            "conference": "West",
            "division": "Pacific",
            "scraped_at": now,
        },
        {
            "team_id": TEAM_AWAY,
            "canonical_slug": "test-away",
            "abbreviation": "AWY",
            "full_name": "Test Away",
            "city": "Away",
            "nickname": "Away",
            "conference": "East",
            "division": "Atlantic",
            "scraped_at": now,
        },
    ]


@pytest.mark.integration
def test_get_session_commits_real_rows(db_session_factory) -> None:
    now = datetime.now(UTC)
    with get_session() as session:
        upsert_rows(session, Team, _teams(now), ["team_id"])

    with db_session_factory() as session:
        count = session.execute(
            text("SELECT count(*) FROM source.teams WHERE team_id = :team_id"),
            {"team_id": TEAM_HOME},
        ).scalar_one()
        assert count == 1


@pytest.mark.integration
def test_get_session_rolls_back_on_error(db_session_factory) -> None:
    with pytest.raises(RuntimeError), get_session() as session:
        session.execute(
            text(
                "INSERT INTO source.teams "
                "(team_id, canonical_slug, abbreviation, full_name, city, nickname, conference, division) "
                "VALUES (:team_id, 'rollback', 'RBK', 'Rollback', 'X', 'X', 'West', 'Pacific')"
            ),
            {"team_id": UUID("00000000-0000-4000-8000-000000000299")},
        )
        raise RuntimeError("boom")

    with db_session_factory() as session:
        count = session.execute(
            text("SELECT count(*) FROM source.teams WHERE abbreviation = 'RBK'")
        ).scalar_one()
        assert count == 0


@pytest.mark.integration
def test_upsert_canonical_entities_and_external_ids(db_session_factory) -> None:
    now = datetime.now(UTC)
    with get_session() as session:
        assert upsert_rows(session, Team, _teams(now), ["team_id"]) == 2
        upsert_rows(
            session,
            Player,
            [
                {
                    "player_id": PLAYER_ONE,
                    "first_name": "Test",
                    "last_name": "Player",
                    "full_name": "Test Player",
                    "is_active": True,
                    "team_id": TEAM_HOME,
                    "scraped_at": now,
                }
            ],
            ["player_id"],
        )
        upsert_rows(
            session,
            Game,
            [
                {
                    "game_id": GAME_ONE,
                    "season": "2024-25",
                    "season_type": "Regular Season",
                    "game_date": date(2024, 11, 1),
                    "home_team_id": TEAM_HOME,
                    "away_team_id": TEAM_AWAY,
                    "home_score": 100,
                    "away_score": 98,
                    "status": "Final",
                    "scraped_at": now,
                }
            ],
            ["game_id"],
        )
        upsert_rows(
            session,
            PlayerExternalId,
            [
                {
                    "player_id": PLAYER_ONE,
                    "provider": "basketball-reference",
                    "external_id": "testpl01",
                }
            ],
            ["provider", "external_id"],
        )
        upsert_rows(
            session,
            TeamExternalId,
            [{"team_id": TEAM_HOME, "provider": "basketball-reference", "external_id": "TST"}],
            ["provider", "external_id"],
        )
        upsert_rows(
            session,
            GameExternalId,
            [{"game_id": GAME_ONE, "provider": "basketball-reference", "external_id": "test-game"}],
            ["provider", "external_id"],
        )
        upsert_rows(
            session,
            PlayerGameLog,
            [
                {
                    "player_id": PLAYER_ONE,
                    "game_id": GAME_ONE,
                    "team_id": TEAM_HOME,
                    "game_date": date(2024, 11, 1),
                    "season": "2024-25",
                    "matchup": "TST vs. AWY",
                    "wl": "W",
                    "min": 32.0,
                    "pts": 25,
                    "reb": 5,
                    "ast": 4,
                    "scraped_at": now,
                }
            ],
            ["player_id", "game_id"],
        )
        upsert_rows(
            session,
            PlayerGameLog,
            [
                {
                    "player_id": PLAYER_ONE,
                    "game_id": GAME_ONE,
                    "team_id": TEAM_HOME,
                    "game_date": date(2024, 11, 1),
                    "season": "2024-25",
                    "matchup": "TST vs. AWY",
                    "wl": "W",
                    "min": 34.0,
                    "pts": 28,
                    "reb": 5,
                    "ast": 4,
                    "scraped_at": now,
                }
            ],
            ["player_id", "game_id"],
        )

    with db_session_factory() as session:
        log = session.execute(
            select(PlayerGameLog).where(
                PlayerGameLog.player_id == PLAYER_ONE,
                PlayerGameLog.game_id == GAME_ONE,
            )
        ).scalar_one()
        assert log.pts == 28
        assert log.min == 34.0


@pytest.mark.integration
def test_upsert_contracts_payroll_and_play_by_play(db_session_factory) -> None:
    now = datetime.now(UTC)
    with get_session() as session:
        upsert_rows(session, Team, _teams(now), ["team_id"])
        upsert_rows(
            session,
            Player,
            [
                {
                    "player_id": PLAYER_ONE,
                    "first_name": "Test",
                    "last_name": "Player",
                    "full_name": "Test Player",
                    "is_active": True,
                    "team_id": TEAM_HOME,
                    "scraped_at": now,
                }
            ],
            ["player_id"],
        )
        upsert_rows(
            session,
            Game,
            [
                {
                    "game_id": GAME_ONE,
                    "season": "2024-25",
                    "season_type": "Regular Season",
                    "game_date": date(2024, 11, 1),
                    "home_team_id": TEAM_HOME,
                    "away_team_id": TEAM_AWAY,
                    "home_score": 100,
                    "away_score": 98,
                    "status": "Final",
                    "scraped_at": now,
                }
            ],
            ["game_id"],
        )
        upsert_rows(
            session,
            PlayerContract,
            [
                {
                    "player_id": PLAYER_ONE,
                    "team_id": TEAM_HOME,
                    "player_name": "Test Player",
                    "player_name_normalized": "test player",
                    "season": "2024-25",
                    "salary": 50000000,
                    "is_fully_guaranteed": True,
                    "remaining_guaranteed": 50000000,
                    "player_age": 25,
                    "source_url": "https://www.basketball-reference.com/contracts/TST.html",
                    "scraped_at": now,
                }
            ],
            ["player_id", "team_id", "season"],
        )
        upsert_rows(
            session,
            TeamPayroll,
            [
                {
                    "team_id": TEAM_HOME,
                    "season": "2024-25",
                    "total_salary": 50000000,
                    "remaining_guaranteed": 50000000,
                    "source_url": "https://www.basketball-reference.com/contracts/TST.html",
                    "scraped_at": now,
                }
            ],
            ["team_id", "season"],
        )
        upsert_rows(
            session,
            PlayByPlay,
            [
                {
                    "game_id": GAME_ONE,
                    "season": "2024-25",
                    "action_number": 4,
                    "action_id": 400,
                    "period": 1,
                    "clock": "PT11M32.00S",
                    "score_home": 2,
                    "score_away": 0,
                    "team_id": TEAM_HOME,
                    "player_id": PLAYER_ONE,
                    "action_type": "2pt",
                    "sub_type": "Jump Shot",
                    "description": "Test Player 18' Jump Shot (2 PTS)",
                    "extras": {"shotResult": "Made"},
                    "scraped_at": now,
                }
            ],
            ["game_id", "action_number", "action_id"],
        )

    with db_session_factory() as session:
        row = session.execute(
            text(
                "SELECT description, extras->>'shotResult' "
                "FROM source.play_by_play WHERE game_id = :game_id AND action_number = 4"
            ),
            {"game_id": GAME_ONE},
        ).one()
        assert row[0] == "Test Player 18' Jump Shot (2 PTS)"
        assert row[1] == "Made"


@pytest.mark.integration
def test_record_source_runs_persists_a_row_per_source(db_session_factory) -> None:
    """Per-source history against a real schema, not a mocked session.

    Covers the FK to pipeline_runs, the expectation default, and the
    latest-attempt-per-source read that retry selection depends on.
    """
    started = datetime(2026, 9, 9, 8, 15, 0)
    finished = datetime(2026, 9, 9, 8, 15, 30)

    with get_session() as session:
        run_id = start_run(session, triggered_by="cron", scrape_action="daily+reddit")

    steps = [
        StepOutcome(
            step="standings",
            status="success",
            started_at=started,
            finished_at=finished,
            rows=30,
            season="2025-26",
        ),
        StepOutcome(
            step="odds",
            status="failed",
            started_at=started,
            finished_at=finished,
            error_type="HTTPError",
            error_detail="429 Too Many Requests",
        ),
        StepOutcome(
            step="reddit",
            status="skipped",
            started_at=started,
            finished_at=finished,
            error_detail="REDDIT_* unset; no HTTP attempted",
        ),
    ]
    with get_session() as session:
        record_source_runs(session, run_id, steps)

    with db_session_factory() as session:
        rows = {
            row.source_name: row
            for row in session.execute(SELECT_SOURCE_RUNS_FOR_RUN, {"run_id": run_id})
        }

    assert set(rows) == {"standings", "odds", "reddit"}
    assert rows["standings"].status == "success"
    assert rows["standings"].rows_written == 30
    assert rows["standings"].error_type is None
    assert rows["standings"].expectation == "met"
    assert rows["odds"].expectation == "not_checked"
    assert rows["odds"].status == "failed"
    assert rows["odds"].error_type == "HTTPError"
    assert rows["odds"].rows_written is None
    # Skipped must stay distinct from success-with-zero-rows.
    assert rows["reddit"].status == "skipped"
    assert rows["reddit"].rows_written is None


@pytest.mark.integration
def test_record_source_runs_keeps_latest_attempt_and_cascades(db_session_factory) -> None:
    started = datetime(2026, 9, 9, 8, 15, 0)
    finished = datetime(2026, 9, 9, 8, 15, 30)

    with get_session() as session:
        run_id = start_run(session, triggered_by="cron", scrape_action="daily")

    failed = StepOutcome(
        step="injuries",
        status="failed",
        started_at=started,
        finished_at=finished,
        error_type="HTTPError",
        error_detail="503",
    )
    recovered = StepOutcome(
        step="injuries",
        status="success",
        started_at=started,
        finished_at=finished,
        rows=42,
    )
    with get_session() as session:
        record_source_runs(session, run_id, [failed])
        record_source_runs(session, run_id, [recovered], attempt=2)
        finish_run(session, run_id, status="success", scrape_exit=0, detail="retried")

    with db_session_factory() as session:
        rows = list(session.execute(SELECT_SOURCE_RUNS_FOR_RUN, {"run_id": run_id}))
        # One row per source: the newest attempt wins, the history stays behind it.
        assert len(rows) == 1
        assert rows[0].source_name == "injuries"
        assert rows[0].status == "success"
        assert rows[0].attempt == 2
        assert rows[0].rows_written == 42

        total = session.execute(
            text("SELECT count(*) FROM source.scrape_source_runs WHERE run_id = :run_id"),
            {"run_id": run_id},
        ).scalar_one()
        assert total == 2, "the failed first attempt must survive as history"

    # Deleting the parent run must not strand per-source rows.
    with get_session() as session:
        session.execute(
            text("DELETE FROM source.pipeline_runs WHERE run_id = :run_id"), {"run_id": run_id}
        )
        session.commit()

    with db_session_factory() as session:
        remaining = session.execute(
            text("SELECT count(*) FROM source.scrape_source_runs WHERE run_id = :run_id"),
            {"run_id": run_id},
        ).scalar_one()
        assert remaining == 0


@pytest.mark.integration
def test_transactions_upsert_is_idempotent(db_session_factory) -> None:
    """Re-running the same scrape must not duplicate rows.

    The whole point of hashing (date, description) is that a second run
    collides on the unique constraint instead of inserting again, so this
    asserts the count rather than trusting the ON CONFLICT clause.
    """
    now = datetime.now(UTC)
    key_a = "a" * 64
    key_b = "b" * 64
    transactions = [
        {
            "transaction_key": key_a,
            "transaction_date": date(2025, 7, 1),
            "season": "2025-26",
            "description": "The Toronto Raptors signed Garrett Temple.",
            "source_url": "https://example.test/transactions.html",
            "scraped_at": now,
        },
        {
            "transaction_key": key_b,
            "transaction_date": date(2026, 2, 5),
            "season": "2025-26",
            "description": "In a 7-team trade, the Atlanta Hawks traded Clint Capela.",
            "source_url": "https://example.test/transactions.html",
            "scraped_at": now,
        },
    ]
    # ATL both sends and receives in the same trade: two rows, one constraint.
    participants = [
        {
            "transaction_key": key_b,
            "participant_type": "team",
            "direction": "from",
            "bref_slug": "ATL",
            "display_name": "Atlanta Hawks",
            "team_id": TEAM_HOME,
            "player_id": None,
            "scraped_at": now,
        },
        {
            "transaction_key": key_b,
            "participant_type": "team",
            "direction": "to",
            "bref_slug": "ATL",
            "display_name": "Atlanta Hawks",
            "team_id": TEAM_HOME,
            "player_id": None,
            "scraped_at": now,
        },
        {
            "transaction_key": key_b,
            "participant_type": "player",
            "direction": "none",
            "bref_slug": "capelca01",
            "display_name": "Clint Capela",
            "team_id": None,
            "player_id": PLAYER_ONE,
            "scraped_at": now,
        },
    ]

    with get_session() as session:
        upsert_rows(session, Team, _teams(now), ["team_id"])
        upsert_rows(
            session,
            Player,
            [
                {
                    "player_id": PLAYER_ONE,
                    "first_name": "Clint",
                    "last_name": "Capela",
                    "full_name": "Clint Capela",
                    "is_active": True,
                    "team_id": TEAM_HOME,
                    "scraped_at": now,
                }
            ],
            ["player_id"],
        )

    participant_conflict = ["transaction_key", "participant_type", "bref_slug", "direction"]
    for _ in range(2):
        with get_session() as session:
            upsert_rows(session, Transaction, transactions, ["transaction_key"])
            upsert_rows(session, TransactionParticipant, participants, participant_conflict)

    with db_session_factory() as session:
        assert len(session.execute(select(Transaction)).scalars().all()) == 2
        rows = session.execute(select(TransactionParticipant)).scalars().all()
        assert len(rows) == 3
        atlanta = sorted(row.direction for row in rows if row.bref_slug == "ATL")
        assert atlanta == ["from", "to"]
        player_row = next(row for row in rows if row.participant_type == "player")
        assert player_row.player_id == PLAYER_ONE
        assert player_row.direction == "none"


@pytest.mark.integration
def test_odds_prune_keeps_started_games_as_history(db_session_factory) -> None:
    from queries import DELETE_STALE_GAME_ODDS

    earlier = datetime(2026, 10, 21, 8, 0)
    scrape = datetime(2026, 10, 22, 8, 0)

    def odds_row(event_id: str, commence: datetime) -> dict:
        return {
            "odds_event_id": event_id,
            "commence_time": commence,
            "home_team_name": "Test Home",
            "away_team_name": "Test Away",
            "game_id": None,
            "bookmaker": "draftkings",
            "market": "h2h",
            "home_price": -150,
            "away_price": 130,
            "scraped_at": earlier,
        }

    with db_session_factory() as session:
        session.execute(text("DELETE FROM source.game_odds"))
        session.commit()
        upsert_rows(
            session,
            GameOdds,
            [
                # tipped last night: its last pregame line is history
                odds_row("evt-played", datetime(2026, 10, 21, 23, 30)),
                # still upcoming but gone from today's feed: postponed or pulled
                odds_row("evt-pulled", datetime(2026, 10, 23, 23, 30)),
            ],
            ["odds_event_id", "bookmaker", "market"],
        )
        session.execute(DELETE_STALE_GAME_ODDS, {"scraped_at": scrape, "now_utc": scrape})
        session.commit()
        remaining = session.execute(
            text("SELECT odds_event_id FROM source.game_odds ORDER BY odds_event_id")
        ).scalars()
        assert list(remaining) == ["evt-played"]


@pytest.mark.integration
def test_contract_prune_drops_a_traded_player_from_his_old_team_only(db_session_factory) -> None:
    from queries import DELETE_STALE_PLAYER_CONTRACTS

    earlier = datetime(2026, 9, 11, 8, 0)
    scrape = datetime(2026, 10, 2, 8, 0)

    def contract(team_id: UUID, season: str, scraped_at: datetime) -> dict:
        return {
            "player_id": PLAYER_ONE,
            "team_id": team_id,
            "player_name": "Test Player",
            "player_name_normalized": "test player",
            "season": season,
            "salary": 40_000_000,
            "source_url": "https://example.test/contracts",
            "scraped_at": scraped_at,
        }

    with db_session_factory() as session:
        upsert_rows(session, Team, _teams(earlier), ["team_id"])
        upsert_rows(
            session,
            Player,
            [
                {
                    "player_id": PLAYER_ONE,
                    "first_name": "Test",
                    "last_name": "Player",
                    "full_name": "Test Player",
                    "is_active": True,
                    "team_id": TEAM_AWAY,
                    "scraped_at": earlier,
                }
            ],
            ["player_id"],
        )
        session.execute(text("DELETE FROM source.player_contracts"))
        session.commit()
        upsert_rows(
            session,
            PlayerContract,
            [
                # Traded: last seen on the old team's page in September.
                contract(TEAM_HOME, "2026-27", earlier),
                # Still on the old team's page today, so it was rewritten this run.
                contract(TEAM_HOME, "2027-28", scrape),
                # Another team's page was not read this run; its old row is not ours to judge.
                contract(TEAM_AWAY, "2026-27", earlier),
            ],
            ["player_id", "team_id", "season"],
        )
        session.execute(DELETE_STALE_PLAYER_CONTRACTS, {"team_id": TEAM_HOME, "scraped_at": scrape})
        session.commit()
        remaining = session.execute(
            text(
                "SELECT team_id, season FROM source.player_contracts "
                "WHERE player_id = :player_id ORDER BY season, team_id"
            ),
            {"player_id": PLAYER_ONE},
        ).all()
        assert [(row.team_id, row.season) for row in remaining] == [
            (TEAM_AWAY, "2026-27"),
            (TEAM_HOME, "2027-28"),
        ]


@pytest.mark.integration
def test_unhealthy_streaks_ignore_skips_and_stop_at_a_healthy_run(db_session_factory) -> None:
    """The streak SQL against a real schema: what alerts and what stays quiet."""
    from pipeline import find_unhealthy_streaks

    def step(name: str, status: str, day: int, rows: int | None = None) -> StepOutcome:
        at = datetime(2026, 10, day, 8, 15, 0)
        return StepOutcome(step=name, status=status, started_at=at, finished_at=at, rows=rows)

    nights = [
        # injuries: healthy, then empty three nights running with an off-day
        # skip in the middle. Skips neither extend nor break the streak.
        [
            step("injuries", "success", 20, 40),
            step("standings", "failed", 20),
            step("teams", "failed", 20),
        ],
        [step("injuries", "success", 21, 0), step("standings", "success", 21, 30)],
        [step("injuries", "skipped", 22), step("standings", "failed", 22)],
        [step("injuries", "success", 23, 0), step("standings", "failed", 23)],
        [step("injuries", "success", 24, 0), step("standings", "success", 24, 30)],
    ]
    run_ids = []
    for steps in nights:
        with get_session() as session:
            run_id = start_run(session, triggered_by="cron", scrape_action="daily")
            record_source_runs(session, run_id, steps)
        run_ids.append(run_id)

    with db_session_factory() as session:
        streaks = find_unhealthy_streaks(session, run_ids[-1], threshold=3)
        # standings recovered on the latest night; teams failed but was not
        # attempted in this run, so stale history does not re-alert.
        assert [item.source_name for item in streaks] == ["injuries"]
        assert streaks[0].streak == 3
        assert streaks[0].below_runs == 3
        assert streaks[0].failed_runs == 0

        assert find_unhealthy_streaks(session, run_ids[-1], threshold=4) == []


@pytest.mark.integration
def test_ml_exit_is_recorded_and_fails_the_run(db_session_factory) -> None:
    from pipeline import update_run_ml_exit

    with get_session() as session:
        run_id = start_run(session, triggered_by="cron", scrape_action="daily")
        finish_run(session, run_id, status="success", scrape_exit=0, detail="scraped")
    update_run_ml_exit(run_id, 1, detail="ml score finished with exit 1")

    with db_session_factory() as session:
        row = session.execute(
            text("SELECT status, ml_exit, detail FROM source.pipeline_runs WHERE run_id = :run_id"),
            {"run_id": run_id},
        ).one()
    assert row.status == "failed"
    assert row.ml_exit == 1
    assert row.detail == "scraped | ml score finished with exit 1"


@pytest.mark.integration
def test_dbt_failed_nodes_round_trip_and_clear_on_success(db_session_factory) -> None:
    from pipeline import record_dbt_only_run, update_run_dbt_exit

    with get_session() as session:
        run_id = start_run(session, triggered_by="cron", scrape_action="daily")
        finish_run(session, run_id, status="success", scrape_exit=0, detail="scraped")
    update_run_dbt_exit(run_id, 1, failed_nodes=["model fct_x", "test not_null_fct_x_id"])
    standalone = record_dbt_only_run(
        0, detail="make dbt", failed_nodes=None, started_at=datetime.now(UTC) - timedelta(minutes=3)
    )
    # dbt died before reporting a node: failed, but nothing to name.
    unparsed = record_dbt_only_run(2, detail="make dbt", failed_nodes=[])

    with db_session_factory() as session:
        nodes = dict(
            session.execute(
                text(
                    """
                    SELECT
                        pipeline_runs.run_id,
                        pipeline_runs.dbt_failed_nodes
                    FROM source.pipeline_runs
                    WHERE pipeline_runs.run_id IN (:a, :b, :c)
                    """
                ),
                {"a": run_id, "b": standalone, "c": unparsed},
            ).all()
        )
    assert nodes[run_id] == ["model fct_x", "test not_null_fct_x_id"]
    assert nodes[standalone] is None
    assert nodes[unparsed] == []

    # Written after dbt exits: the given start keeps the duration real, and
    # without one the row falls back to a 0s run.
    with db_session_factory() as session:
        durations = dict(
            session.execute(
                text(
                    """
                    SELECT
                        pipeline_runs.run_id,
                        EXTRACT(EPOCH FROM (pipeline_runs.finished_at - pipeline_runs.started_at))
                    FROM source.pipeline_runs
                    WHERE pipeline_runs.run_id IN (:b, :c)
                    """
                ),
                {"b": standalone, "c": unparsed},
            ).all()
        )
    assert durations[standalone] >= 180
    assert durations[unparsed] < 1


@pytest.mark.integration
def test_daily_games_are_finals_without_logs(db_session_factory, monkeypatch) -> None:
    import scrapers.games as games_module

    monkeypatch.setattr(games_module, "_ensure_teams", lambda: None)
    monkeypatch.setattr(games_module, "scrape_games", lambda season: 0)
    now = datetime.now(UTC)
    logged = UUID("00000000-0000-4000-8000-000000000411")
    last_night = UUID("00000000-0000-4000-8000-000000000412")
    missed_day = UUID("00000000-0000-4000-8000-000000000413")
    tonight = UUID("00000000-0000-4000-8000-000000000414")
    old_season = UUID("00000000-0000-4000-8000-000000000415")

    def game(game_id: UUID, game_date: date, status: str, season: str = "2026-27") -> dict:
        return {
            "game_id": game_id,
            "season": season,
            "season_type": "Regular Season",
            "game_date": game_date,
            "home_team_id": TEAM_HOME,
            "away_team_id": TEAM_AWAY,
            "status": status,
            "scraped_at": now,
        }

    with get_session() as session:
        upsert_rows(session, Team, _teams(now), ["team_id"])
        upsert_rows(
            session,
            Player,
            [
                {
                    "player_id": PLAYER_ONE,
                    "first_name": "Test",
                    "last_name": "Player",
                    "full_name": "Test Player",
                    "is_active": True,
                    "team_id": TEAM_HOME,
                    "scraped_at": now,
                }
            ],
            ["player_id"],
        )
        upsert_rows(
            session,
            Game,
            [
                game(logged, date(2026, 10, 19), "Final"),
                game(last_night, date(2026, 10, 20), "Final"),
                game(missed_day, date(2026, 10, 18), "Final"),
                game(tonight, date(2026, 10, 21), "Scheduled"),
                game(old_season, date(2026, 4, 1), "Final", season="2025-26"),
            ],
            ["game_id"],
        )
        upsert_rows(
            session,
            PlayerGameLog,
            [
                {
                    "player_id": PLAYER_ONE,
                    "game_id": logged,
                    "team_id": TEAM_HOME,
                    "game_date": date(2026, 10, 19),
                    "season": "2026-27",
                    "matchup": "TST vs. AWY",
                    "scraped_at": now,
                }
            ],
            ["player_id", "game_id"],
        )

    games = games_module.scrape_todays_games(date(2026, 10, 21))

    assert [game["game_id"] for game in games] == [missed_day, last_night]


@pytest.mark.integration
def test_catch_up_gaps_and_missing_play_by_play(db_session_factory) -> None:
    """Last night's half-loaded games are gaps; a fully loaded one is not.

    Its own season so games other tests leave behind cannot leak in.
    """
    from pipeline import find_game_gaps

    from scrapers.play_by_play import games_missing_play_by_play

    now = datetime.now(UTC)
    night = date(2027, 11, 4)
    complete = UUID("00000000-0000-4000-8000-000000000421")
    box_score_only = UUID("00000000-0000-4000-8000-000000000422")
    not_final = UUID("00000000-0000-4000-8000-000000000423")
    night_before = UUID("00000000-0000-4000-8000-000000000424")

    def game(game_id: UUID, game_date: date, status: str) -> dict:
        return {
            "game_id": game_id,
            "season": "2027-28",
            "season_type": "Regular Season",
            "game_date": game_date,
            "home_team_id": TEAM_HOME,
            "away_team_id": TEAM_AWAY,
            "status": status,
            "scraped_at": now,
        }

    def log(game_id: UUID) -> dict:
        return {
            "player_id": PLAYER_ONE,
            "game_id": game_id,
            "team_id": TEAM_HOME,
            "game_date": night,
            "season": "2027-28",
            "matchup": "TST vs. AWY",
            "scraped_at": now,
        }

    with get_session() as session:
        upsert_rows(session, Team, _teams(now), ["team_id"])
        upsert_rows(
            session,
            Player,
            [
                {
                    "player_id": PLAYER_ONE,
                    "first_name": "Test",
                    "last_name": "Player",
                    "full_name": "Test Player",
                    "is_active": True,
                    "team_id": TEAM_HOME,
                    "scraped_at": now,
                }
            ],
            ["player_id"],
        )
        upsert_rows(
            session,
            Game,
            [
                game(complete, night, "Final"),
                game(box_score_only, night, "Final"),
                game(not_final, night, "Scheduled"),
                game(night_before, date(2027, 11, 3), "Final"),
            ],
            ["game_id"],
        )
        upsert_rows(
            session, PlayerGameLog, [log(complete), log(box_score_only)], ["player_id", "game_id"]
        )
        upsert_rows(
            session,
            PlayByPlay,
            [
                {
                    "game_id": complete,
                    "season": "2027-28",
                    "action_number": 1,
                    "action_id": 1,
                    "period": 1,
                    "clock": "PT12M00.00S",
                    "description": "Jump ball",
                    "scraped_at": now,
                }
            ],
            ["game_id", "action_number", "action_id"],
        )

    with get_session() as session:
        gaps = {gap.game_id: gap for gap in find_game_gaps(session, night)}
    assert set(gaps) == {str(box_score_only), str(not_final)}
    assert gaps[str(box_score_only)].describe() == "AWY @ TST: no play-by-play"
    assert gaps[str(not_final)].describe() == "AWY @ TST: no final score on the schedule"

    # The box-score-only game is offered for play-by-play even though the
    # daily box-score selection no longer sees it.
    assert games_missing_play_by_play(date(2027, 11, 5)) == [str(night_before), str(box_score_only)]


_ROSTER_PAGE = """
<table id="roster"><tbody>
  <tr><th data-stat="player"><a href="/players/c/curryst01.html">Stephen Curry</a></th>
  <td data-stat="pos">PG</td></tr>
</tbody></table>
"""
_DIRECTORY_PAGE = """
<table id="players"><tbody>
  <tr><th data-stat="player"><a href="/players/c/curryst01.html">Stephen Curry</a></th></tr>
</tbody></table>
"""
WAIVED_PLAYER = UUID("00000000-0000-4000-8000-000000000311")


def _seed_waived_player(team_id: UUID) -> None:
    with get_session() as session:
        upsert_rows(
            session,
            Player,
            [
                {
                    "player_id": WAIVED_PLAYER,
                    "first_name": "Lawson",
                    "last_name": "Lovering",
                    "full_name": "Lawson Lovering",
                    "is_active": True,
                    "team_id": team_id,
                    "scraped_at": datetime.now(UTC),
                }
            ],
            ["player_id"],
        )
        upsert_rows(
            session,
            PlayerExternalId,
            [
                {
                    "player_id": WAIVED_PLAYER,
                    "provider": "basketball-reference",
                    "external_id": "loverla01",
                }
            ],
            ["provider", "external_id"],
        )


def _roster_fetch(failing_url_part: str | None = None):
    def fetch(url: str) -> str:
        if failing_url_part and failing_url_part in url:
            raise RuntimeError("page did not load")
        if "/players/c/" in url:
            return _DIRECTORY_PAGE
        return _ROSTER_PAGE

    return fetch


def _is_active(player_id: UUID) -> bool:
    with get_session() as session:
        return bool(session.get(Player, player_id).is_active)


@pytest.mark.integration
def test_roster_scrape_benches_players_no_team_lists(db_session_factory, monkeypatch) -> None:
    """Lovering was waived: no roster lists him, so he is no longer active,
    while the player every roster lists stays active on that team."""
    import catalog.teams

    from scrapers.players import scrape_players

    entry = catalog.teams.TEAM_CATALOG[0]
    monkeypatch.setattr("catalog.teams.TEAM_CATALOG", (entry,))
    with get_session() as session:
        from identity import seed_team_catalog

        seed_team_catalog(session, scraped_at=datetime.now(UTC))
    _seed_waived_player(entry.team_id)

    assert scrape_players(fetch_html=_roster_fetch()) == 1

    assert _is_active(WAIVED_PLAYER) is False
    with get_session() as session:
        crosswalk = session.get(PlayerExternalId, ("basketball-reference", "curryst01"))
        curry = session.get(Player, crosswalk.player_id)
        assert curry.is_active is True
        assert curry.team_id == entry.team_id


@pytest.mark.integration
def test_incomplete_roster_scrape_leaves_active_players_alone(
    db_session_factory, monkeypatch
) -> None:
    """One team page failing must not bench that team's whole roster."""
    import catalog.teams

    from scrapers.players import scrape_players

    first, second = catalog.teams.TEAM_CATALOG[0], catalog.teams.TEAM_CATALOG[1]
    monkeypatch.setattr("catalog.teams.TEAM_CATALOG", (first, second))
    with get_session() as session:
        from identity import seed_team_catalog

        seed_team_catalog(session, scraped_at=datetime.now(UTC))
    _seed_waived_player(second.team_id)

    scrape_players(fetch_html=_roster_fetch(f"/teams/{second.bref_abbreviation}/"))

    assert _is_active(WAIVED_PLAYER) is True


@pytest.fixture
def moved_games(db_session_factory):
    """Two teams with an empty schedule in a season no other test uses."""
    season = "2031-32"
    now = datetime.now(UTC)
    with get_session() as session:
        upsert_rows(session, Team, _teams(now), ["team_id"])

    def add(day: date, **values) -> UUID:
        with get_session() as session:
            game = Game(
                game_id=uuid4(),
                season=season,
                season_type="Regular Season",
                game_date=day,
                home_team_id=TEAM_HOME,
                away_team_id=TEAM_AWAY,
                **{"status": "Scheduled", **values},
            )
            session.add(game)
            return game.game_id

    def reconcile(*days: date) -> dict[UUID, date]:
        with get_session() as session:
            _reconcile_moved_games(session, season, [(day, TEAM_HOME, TEAM_AWAY) for day in days])
        with get_session() as session:
            rows = session.execute(
                select(Game.game_id, Game.game_date).where(Game.season == season)
            ).all()
            return {row.game_id: row.game_date for row in rows}

    yield add, reconcile
    with get_session() as session:
        ids = select(Game.game_id).where(Game.season == season)
        for model in (GameOdds, GamePrediction, PlayByPlay, GameExternalId):
            session.execute(delete(model).where(model.game_id.in_(ids)))
        session.execute(delete(Game).where(Game.season == season))


@pytest.mark.integration
def test_a_moved_game_keeps_its_id_under_the_new_date(moved_games) -> None:
    add, reconcile = moved_games
    game_id = add(date(2031, 12, 3))
    assert reconcile(date(2031, 12, 2)) == {game_id: date(2031, 12, 2)}


@pytest.mark.integration
def test_the_copy_a_moved_game_left_behind_is_deleted(moved_games) -> None:
    add, reconcile = moved_games
    played = add(date(2031, 12, 2), status="Final", home_score=120, away_score=109)
    leftover = add(date(2031, 12, 3))
    with get_session() as session:
        session.add(
            GamePrediction(
                game_id=leftover,
                as_of=datetime(2031, 12, 2, 12),
                home_team_id=TEAM_HOME,
                away_team_id=TEAM_AWAY,
                model_name="elo",
                model_version="elo-v1",
                model_wp=0.8,
            )
        )
    assert reconcile(date(2031, 12, 2)) == {played: date(2031, 12, 2)}


@pytest.mark.integration
def test_a_game_that_only_disappears_is_kept(moved_games) -> None:
    """Postponed with no new date, or the page loaded short."""
    add, reconcile = moved_games
    postponed = add(date(2031, 12, 3))
    other_meeting = add(date(2032, 2, 10))
    kept = {postponed: date(2031, 12, 3), other_meeting: date(2032, 2, 10)}
    assert reconcile(date(2032, 2, 10)) == kept
    assert reconcile() == kept


@pytest.mark.integration
def test_moved_games_are_left_alone_when_the_new_dates_are_ambiguous(moved_games) -> None:
    add, reconcile = moved_games
    first, second = add(date(2031, 12, 3)), add(date(2032, 2, 10))
    kept = {first: date(2031, 12, 3), second: date(2032, 2, 10)}
    assert reconcile(date(2031, 12, 2)) == kept


@pytest.mark.integration
def test_an_unlisted_game_with_play_by_play_is_never_deleted(moved_games) -> None:
    add, reconcile = moved_games
    played = add(date(2031, 12, 2), status="Final", home_score=120, away_score=109)
    unlisted = add(date(2031, 12, 3))
    with get_session() as session:
        session.add(
            PlayByPlay(game_id=unlisted, season="2031-32", action_number=1, action_id=1, period=1)
        )
    assert reconcile(date(2031, 12, 2)) == {
        played: date(2031, 12, 2),
        unlisted: date(2031, 12, 3),
    }


@pytest.mark.integration
def test_schedule_scrape_follows_a_moved_game(moved_games, monkeypatch) -> None:
    add, _ = moved_games
    game_id = add(date(2031, 12, 3))
    teams = {"TST": TEAM_HOME, "AWY": TEAM_AWAY}
    monkeypatch.setattr("scrapers.games.seed_team_catalog", lambda *_args, **_kwargs: 2)
    monkeypatch.setattr("scrapers.games.resolve_team_id", lambda _session, code: teams[code])
    page = """
    <table id="schedule"><tbody><tr>
      <td data-stat="date_game" csk="2031-12-02">Tue, Dec 2, 2031</td>
      <td data-stat="visitor_team_name"><a href="/teams/AWY/2032.html">Test Away</a></td>
      <td data-stat="visitor_pts">109</td>
      <td data-stat="home_team_name"><a href="/teams/TST/2032.html">Test Home</a></td>
      <td data-stat="home_pts">120</td>
      <td data-stat="box_score_text"><a href="/boxscores/203112020TST.html">Box Score</a></td>
    </tr></tbody></table>
    """
    assert scrape_games("2031-32", fetch_html=lambda _url: page) == 1
    with get_session() as session:
        games = session.execute(
            select(Game.game_id, Game.game_date, Game.status, Game.home_score).where(
                Game.season == "2031-32"
            )
        ).all()
    assert [tuple(game) for game in games] == [(game_id, date(2031, 12, 2), "Final", 120)]
