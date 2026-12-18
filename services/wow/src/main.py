"""Post-raid Warcraft Logs reports as static HTML. One `run` is one cron tick."""

from __future__ import annotations

import argparse
import logging
import re
import sys
from datetime import UTC, datetime, timedelta

from config import ConfigError, Settings
from runner import build_one, run
from wcl import Throttled, WclClient

log = logging.getLogger("wow")


def _configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    # urllib3 logs request URLs at DEBUG only, but pin it in case the root level drops.
    logging.getLogger("urllib3").setLevel(logging.WARNING)


def report_code(arg: str) -> str:
    """A report code, or the code out of a report URL."""
    m = re.search(r"reports/([A-Za-z0-9]+)", arg)
    return m.group(1) if m else arg


def cmd_run(code: str | None = None) -> int:
    try:
        settings = Settings.from_env()
    except ConfigError as exc:
        log.error("%s", exc)
        return 2
    client = WclClient(settings.host, settings.client_id, settings.client_secret)
    try:
        if code:
            if not build_one(settings, client, code):
                log.error("%s has no boss pulls; nothing written", code)
                return 1
            return 0
        built = run(settings, client)
    except Throttled as exc:
        when = ""
        if exc.reset_in is not None:
            reset = datetime.now(UTC) + timedelta(seconds=exc.reset_in)
            when = f"; points reset around {reset.astimezone(settings.timezone):%H:%M %Z}"
        # Not a failure: reports already built are in the manifest, and the next
        # tick picks up the rest.
        log.warning("Warcraft Logs has no database points remaining, stopping%s", when)
        return 0
    except Exception:
        log.exception("wow run failed")
        return 1
    log.info("done: %d report(s) built", built)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m main", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("run", help="build new or changed reports, then the manifest and index")
    build = sub.add_parser(
        "build",
        help="build one report now, ignoring the settle window and the manifest (no Discord post)",
    )
    build.add_argument("report", help="report code or URL")
    args = parser.parse_args(argv)
    _configure_logging()
    return cmd_run(report_code(args.report) if args.command == "build" else None)


if __name__ == "__main__":
    sys.exit(main())
