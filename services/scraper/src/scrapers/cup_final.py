"""The NBA Cup final from ESPN's scoreboard JSON.

The final is the one game Basketball-Reference cannot be relied on for: it is
not on the schedule until the semifinals are played, can be missing the morning
after, and carries the same "NBA Cup" remark as every other Cup game. ESPN gives
it a competition type of its own, so it decides which game is the final and
supplies the score (docs/decisions/0013). Box score and play-by-play still come
from Basketball-Reference, whose row joins this one in ``identity.resolve_game``.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from identity import (
    ESPN_PROVIDER,
    find_game_between,
    link_game,
    resolve_team_id,
    seed_team_catalog,
)
from sqlalchemy import select

from db import get_session
from models import Game, GameExternalId
from scrapers import current_season, to_int
from scrapers.broadcasts import espn_get
from scrapers.odds import parse_commence_time

logger = logging.getLogger(__name__)

# ESPN's competition type for the final alone ("Commissioner's Cup"). Group games
# and the other knockout rounds are "STD".
CUP_FINAL_TYPE = "CC"
CUP_FINAL_MONTH = 12
# Back far enough to recover from a week of failed runs; ahead far enough to have
# the game on the schedule once the semifinals, about three days before, decide it.
DAYS_BACK = 7
DAYS_AHEAD = 4
EASTERN = ZoneInfo("America/New_York")


def parse_cup_final(payload: Any) -> dict[str, Any] | None:
    """The Cup final on one scoreboard day, or None when that day has none."""
    if not isinstance(payload, dict):
        return None
    for event in payload.get("events") or []:
        if not isinstance(event, dict):
            continue
        competitions = event.get("competitions") or []
        competition = competitions[0] if competitions else None
        if not isinstance(competition, dict):
            continue
        if (competition.get("type") or {}).get("abbreviation") != CUP_FINAL_TYPE:
            continue
        event_id = str(event.get("id") or "").strip()
        commence = parse_commence_time(event.get("date"))
        sides = {
            str(side.get("homeAway") or ""): side
            for side in competition.get("competitors") or []
            if isinstance(side, dict)
        }
        if not event_id or commence is None or not {"home", "away"} <= sides.keys():
            continue
        tip = commence.replace(tzinfo=UTC).astimezone(EASTERN)
        venue = competition.get("venue") or {}
        address = venue.get("address") or {}
        # ESPN sends "0" for both scores before tip, so only a completed game has one.
        # A postponed game is "post" but not completed.
        status = (event.get("status") or {}).get("type") or {}
        final = bool(status.get("completed"))
        return {
            "external_id": event_id,
            "game_date": tip.date(),
            "start_time_et": time(tip.hour, tip.minute),
            "home_team_name": str((sides["home"].get("team") or {}).get("displayName") or ""),
            "away_team_name": str((sides["away"].get("team") or {}).get("displayName") or ""),
            "home_score": to_int(sides["home"].get("score")) if final else None,
            "away_score": to_int(sides["away"].get("score")) if final else None,
            "arena": venue.get("fullName"),
            "city": address.get("city"),
            "state": address.get("state"),
        }
    return None


def _already_final(season: str) -> bool:
    """Whether the season's final is stored, confirmed by ESPN, with its score."""
    confirmed = (
        select(GameExternalId.game_id)
        .where(GameExternalId.game_id == Game.game_id, GameExternalId.provider == ESPN_PROVIDER)
        .exists()
    )
    with get_session() as session:
        return (
            session.scalar(
                select(Game.game_id).where(
                    Game.season == season,
                    Game.season_type == "Cup",
                    Game.status == "Final",
                    confirmed,
                )
            )
            is not None
        )


def _store(final: dict[str, Any], *, season: str) -> bool:
    """Create or complete the final's row. False while its teams are undecided."""
    with get_session() as session:
        seed_team_catalog(session, scraped_at=datetime.now())
        home_team_id = resolve_team_id(session, final["home_team_name"])
        away_team_id = resolve_team_id(session, final["away_team_name"])
        if home_team_id is None or away_team_id is None:
            logger.info("NBA Cup final on %s has no teams yet", final["game_date"])
            return False

        mapped = session.get(GameExternalId, (ESPN_PROVIDER, final["external_id"]))
        game = (
            session.get(Game, mapped.game_id)
            if mapped is not None
            else find_game_between(
                session,
                season=season,
                game_date=final["game_date"],
                team_ids=(home_team_id, away_team_id),
            )
        )
        if game is None:
            game = Game(
                game_id=uuid.uuid4(),
                season=season,
                home_team_id=home_team_id,
                away_team_id=away_team_id,
                status="Scheduled",
            )
            session.add(game)
        game.season_type = "Cup"
        if game.status != "Final":
            game.game_date = final["game_date"]
            game.start_time_et = final["start_time_et"]
            # By team, not by side: Basketball-Reference may have the two the
            # other way round at a neutral site.
            scores = {home_team_id: final["home_score"], away_team_id: final["away_score"]}
            if None not in scores.values():
                game.home_score = scores[game.home_team_id]
                game.away_score = scores[game.away_team_id]
                game.status = "Final"
        game.arena = game.arena or final["arena"]
        game.city = game.city or final["city"]
        game.state = game.state or final["state"]
        game.scraped_at = datetime.now()
        session.flush()
        link_game(
            session,
            game_id=game.game_id,
            provider=ESPN_PROVIDER,
            external_id=final["external_id"],
        )
    return True


def scrape_cup_final(
    *,
    days: Sequence[date] | None = None,
    today: date | None = None,
    fetch_day: Callable[[date], Any] | None = None,
) -> int:
    """Store the NBA Cup final from ESPN. Returns 1 when it wrote the game, else 0.

    Sends nothing outside December, or once the final is in with its score.
    """
    start = today or datetime.now(EASTERN).date()
    window = (
        days
        if days is not None
        else [start + timedelta(days=offset) for offset in range(-DAYS_BACK, DAYS_AHEAD + 1)]
    )
    window = [day for day in window if day.month == CUP_FINAL_MONTH]
    if not window:
        return 0
    season = current_season(window[0])
    if _already_final(season):
        return 0
    fetch = fetch_day or espn_get
    for day in window:
        final = parse_cup_final(fetch(day))
        if final is not None:
            written = _store(final, season=season)
            logger.info("NBA Cup final on %s: written=%s", final["game_date"], written)
            return int(written)
    return 0


__all__ = ["parse_cup_final", "scrape_cup_final"]
