"""The NBA Cup final: ESPN identifies and scores it, Basketball-Reference joins it."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, time
from typing import Any

import pytest
from catalog.teams import team_by_alias
from click.testing import CliRunner
from identity import BREF_PROVIDER, ESPN_PROVIDER
from sqlalchemy import delete, select

from db import get_session
from main import cli
from models import Game, GameExternalId
from scrapers import current_season
from scrapers.cup_final import parse_cup_final, scrape_cup_final
from scrapers.games import scrape_games, scrape_todays_games
from scrapers.play_by_play import games_missing_play_by_play

SEASON = "2026-27"
NIGHT = date(2026, 12, 11)
MORNING_AFTER = date(2026, 12, 12)


def _team_id(name: str):
    entry = team_by_alias(name)
    assert entry is not None
    return entry.team_id


BOS, SAS = _team_id("Boston Celtics"), _team_id("San Antonio Spurs")


def _event(
    *,
    kind: str = "CC",
    completed: bool = True,
    home: str = "Boston Celtics",
    away: str = "San Antonio Spurs",
) -> dict[str, Any]:
    """One scoreboard event, trimmed from ESPN's payload for 2026-12-11."""
    return {
        "id": "401909456",
        "date": "2026-12-12T01:00Z",
        "status": {"type": {"completed": completed}},
        "competitions": [
            {
                "type": {"id": "39", "abbreviation": kind},
                "venue": {
                    "fullName": "Hinkle Fieldhouse",
                    "address": {"city": "Indianapolis", "state": "IN"},
                },
                "competitors": [
                    {
                        "homeAway": "home",
                        "score": "94" if completed else "0",
                        "team": {"displayName": home},
                    },
                    {
                        "homeAway": "away",
                        "score": "84" if completed else "0",
                        "team": {"displayName": away},
                    },
                ],
            }
        ],
    }


def _espn(event: dict[str, Any]):
    return lambda day: {"events": [event] if day == NIGHT else []}


def _row(day: str, visitor: str, home: str, *, score: bool = True, remark: str = "NBA Cup") -> str:
    points = ("84", "94") if score else ("", "")
    key = f"{day.replace('-', '')}0{home}"
    link = f'<a href="/boxscores/{key}.html">Box Score</a>' if score else ""
    return f"""
      <tr>
        <th data-stat="date_game" csk="{day}">{day}</th>
        <td data-stat="visitor_team_name"><a href="/teams/{visitor}/2027.html">{visitor}</a></td>
        <td data-stat="visitor_pts">{points[0]}</td>
        <td data-stat="home_team_name"><a href="/teams/{home}/2027.html">{home}</a></td>
        <td data-stat="home_pts">{points[1]}</td>
        <td data-stat="box_score_text">{link}</td>
        <td data-stat="arena_name">Hinkle Fieldhouse</td>
        <td data-stat="game_remarks">{remark}</td>
      </tr>"""


def _bref(*rows: str) -> None:
    html = f'<table id="schedule"><tbody>{"".join(rows)}</tbody></table>'
    scrape_games(SEASON, fetch_html=lambda url: html)


def _finals() -> list[Game]:
    with get_session() as session:
        games = list(session.scalars(select(Game).where(Game.game_date == NIGHT)).all())
        session.expunge_all()
    return games


def _providers() -> set[str]:
    with get_session() as session:
        return set(
            session.scalars(
                select(GameExternalId.provider)
                .join(Game, Game.game_id == GameExternalId.game_id)
                .where(Game.game_date == NIGHT)
            ).all()
        )


@pytest.fixture
def cup_db(db_session_factory) -> Iterator[None]:
    def clear() -> None:
        with get_session() as session:
            session.execute(delete(Game).where(Game.game_date == NIGHT))

    clear()
    yield
    clear()


@pytest.mark.unit
def test_parse_cup_final_reads_the_game_in_eastern_time() -> None:
    assert parse_cup_final({"events": [_event(kind="STD"), _event()]}) == {
        "external_id": "401909456",
        "game_date": NIGHT,
        "start_time_et": time(20, 0),
        "home_team_name": "Boston Celtics",
        "away_team_name": "San Antonio Spurs",
        "home_score": 94,
        "away_score": 84,
        "arena": "Hinkle Fieldhouse",
        "city": "Indianapolis",
        "state": "IN",
    }


@pytest.mark.unit
def test_parse_cup_final_has_no_score_until_the_game_is_completed() -> None:
    final = parse_cup_final({"events": [_event(completed=False)]})
    assert final is not None
    assert (final["home_score"], final["away_score"]) == (None, None)


@pytest.mark.unit
@pytest.mark.parametrize(
    "payload",
    [
        None,
        {},
        {"events": ["x", {"competitions": []}, _event(kind="STD")]},
        {"events": [{**_event(), "date": None}]},
    ],
)
def test_parse_cup_final_ignores_everything_else(payload: Any) -> None:
    assert parse_cup_final(payload) is None


@pytest.mark.unit
def test_scrape_cup_final_sends_nothing_outside_december() -> None:
    def fetch(day: date) -> Any:
        raise AssertionError("no request expected")

    assert scrape_cup_final(today=date(2027, 2, 1), fetch_day=fetch) == 0


@pytest.mark.unit
def test_cup_final_command_takes_an_older_date(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[object] = []
    monkeypatch.setattr("main.scrape_cup_final", lambda *, days: calls.append(days) or 1)
    monkeypatch.setattr(
        "main.current_season", lambda day=None: current_season(day or date(2027, 2, 1))
    )
    result = CliRunner().invoke(cli, ["scrape-cup-final", "--date", "2026-12-11"])
    assert result.exit_code == 0
    assert calls == [[NIGHT]]

    # One season is loaded, so an earlier final must not be stored.
    result = CliRunner().invoke(cli, ["scrape-cup-final", "--date", "2025-12-16"])
    assert result.exit_code == 2
    assert calls == [[NIGHT]]

    assert CliRunner().invoke(cli, ["scrape-cup-final"]).exit_code == 0
    assert calls == [[NIGHT], None]


@pytest.mark.integration
def test_final_missing_from_bref_is_stored_then_joined(cup_db) -> None:
    """2026: BRef had no row at all the morning after the game."""
    assert scrape_cup_final(today=MORNING_AFTER, fetch_day=_espn(_event())) == 1
    [game] = _finals()
    assert (game.season_type, game.status) == ("Cup", "Final")
    assert (game.home_team_id, game.home_score) == (BOS, 94)
    assert (game.away_team_id, game.away_score) == (SAS, 84)
    assert (game.city, game.start_time_et) == ("Indianapolis", time(20, 0))

    # No box score address yet, so neither list asks BRef for one.
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("scrapers.games.scrape_games", lambda season: 0)
        pending = {row["game_id"] for row in scrape_todays_games(MORNING_AFTER)}
        assert game.game_id not in pending
        assert str(game.game_id) not in games_missing_play_by_play(MORNING_AFTER)

        _bref(
            _row("2026-12-08", "BOS", "ATL"),
            _row("2026-12-08", "SAS", "MEM"),
            _row("2026-12-11", "SAS", "BOS"),
        )
        assert [row.game_id for row in _finals()] == [game.game_id]
        assert _providers() == {BREF_PROVIDER, ESPN_PROVIDER}
        pending = {row["game_id"] for row in scrape_todays_games(MORNING_AFTER)}
        assert game.game_id in pending
        assert str(game.game_id) in games_missing_play_by_play(MORNING_AFTER)


@pytest.mark.integration
def test_stored_final_is_not_fetched_again(cup_db) -> None:
    def fetch(day: date) -> Any:
        raise AssertionError("no request expected")

    scrape_cup_final(days=[NIGHT], fetch_day=_espn(_event()))
    assert scrape_cup_final(today=MORNING_AFTER, fetch_day=fetch) == 0


@pytest.mark.integration
def test_scheduled_final_gets_its_score_later(cup_db) -> None:
    scrape_cup_final(days=[NIGHT], fetch_day=_espn(_event(completed=False)))
    [scheduled] = _finals()
    assert (scheduled.status, scheduled.home_score) == ("Scheduled", None)
    scrape_cup_final(days=[NIGHT], fetch_day=_espn(_event()))
    [game] = _finals()
    assert game.game_id == scheduled.game_id
    assert (game.status, game.home_score, game.away_score) == ("Final", 94, 84)


@pytest.mark.integration
def test_final_waits_for_its_teams(cup_db) -> None:
    undecided = _event(completed=False, home="TBD", away="TBD")
    assert scrape_cup_final(days=[NIGHT], fetch_day=_espn(undecided)) == 0
    assert _finals() == []


@pytest.mark.integration
def test_espn_relabels_a_final_bref_listed_as_regular_season(cup_db) -> None:
    """A remark BRef leaves off, or changes, must not count the final in the standings."""
    final = _row("2026-12-11", "SAS", "BOS", remark="")
    _bref(final)
    [listed] = _finals()
    assert listed.season_type == "Regular Season"
    scrape_cup_final(days=[NIGHT], fetch_day=_espn(_event()))
    _bref(final)
    [game] = _finals()
    assert (game.game_id, game.season_type) == (listed.game_id, "Cup")


@pytest.mark.integration
def test_blank_bref_row_keeps_the_espn_score(cup_db) -> None:
    scrape_cup_final(days=[NIGHT], fetch_day=_espn(_event()))
    _bref(_row("2026-12-11", "BOS", "SAS", score=False))
    [game] = _finals()
    assert (game.status, game.home_team_id, game.home_score) == ("Final", BOS, 94)


@pytest.mark.integration
def test_bref_listing_the_sides_the_other_way_round_is_the_same_game(
    cup_db, caplog: pytest.LogCaptureFixture
) -> None:
    """Its box score and play-by-play are read by BRef's home side, so that side wins."""
    scrape_cup_final(days=[NIGHT], fetch_day=_espn(_event()))
    [stored] = _finals()
    _bref(_row("2026-12-11", "BOS", "SAS"))
    [game] = _finals()
    assert game.game_id == stored.game_id
    assert (game.home_team_id, game.away_team_id) == (SAS, BOS)
    assert "changed home side" in caplog.text


@pytest.mark.integration
def test_espn_scores_follow_the_team_not_the_side(cup_db) -> None:
    _bref(_row("2026-12-11", "BOS", "SAS", score=False))
    scrape_cup_final(days=[NIGHT], fetch_day=_espn(_event()))
    [game] = _finals()
    assert (game.home_team_id, game.home_score, game.away_score) == (SAS, 84, 94)
