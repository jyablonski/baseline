"""Everything written to WOW_OUT_DIR: report pages, manifest.json, index.html, plus
the optional Discord post. Caddy serves the directory as-is, so every write is a
temp file and a rename: a reader never sees a half-written page."""

from __future__ import annotations

import calendar
import json
import logging
import os
import tempfile
from datetime import date, datetime
from pathlib import Path
from typing import Any

import requests

from render import esc, page, table, td

log = logging.getLogger(__name__)

MANIFEST = "manifest.json"
INDEX = "index.html"
REPORTS_DIR = "reports"
SITE_TITLE = "god I miss her Raid Reports"
LAST_N = 10

Manifest = dict[str, dict[str, Any]]


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Same directory, so os.replace is a rename on one filesystem. The dot prefix
    # keeps a leftover temp file out of anything listing the reports.
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        # mkstemp creates 0600; Caddy and the host user both need to read it.
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def report_path(start: datetime, code: str) -> str:
    """Path relative to the output dir, which is also the URL path."""
    return f"{REPORTS_DIR}/{start:%Y%m%d}_{code}.html"


def load_manifest(out_dir: Path) -> Manifest:
    path = out_dir / MANIFEST
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def save_manifest(out_dir: Path, manifest: Manifest) -> None:
    atomic_write(out_dir / MANIFEST, json.dumps(manifest, indent=2, sort_keys=True) + "\n")


def _incomplete_badge(e: dict[str, Any]) -> str:
    notes = e.get("incomplete") or []
    if not notes:
        return ""
    return f'<span class="warn-badge" title="{esc(" ".join(notes))}">incomplete</span>'


def _report_rows(entries: list[dict[str, Any]]) -> list[list[str]]:
    return [
        [
            td(esc(e["date"]), sort=e["endTime"]),
            td(
                f'<a href="{esc(e["path"])}">{esc(e["title"])}</a>{_incomplete_badge(e)}',
                sort=e["title"],
            ),
            td(esc(e["zone"] or "—")),
            td(f'<span class="good-t">{e["kills"]}</span>', sort=e["kills"]),
            td(f'<span class="bad-t">{e["wipes"]}</span>' if e["wipes"] else "0", sort=e["wipes"]),
            td(str(e["players"]), sort=e["players"]),
        ]
        for e in entries
    ]


def _calendar_link(e: dict[str, Any]) -> str:
    warn = bool(e.get("incomplete"))
    css = "cal-raid cal-warn" if warn else "cal-raid"
    title = e["title"] + (" (incomplete log)" if warn else "")
    mark = " ⚠" if warn else ""
    return (
        f'<a class="{css}" href="{esc(e["path"])}" title="{esc(title)}">'
        f"{esc(e['zone'] or e['title'])}{mark}</a>"
    )


def _months(first: date, last: date) -> list[tuple[int, int]]:
    """(year, month) from `last` back to `first`, newest first."""
    out, y, m = [], last.year, last.month
    while (y, m) >= (first.year, first.month):
        out.append((y, m))
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    return out


def render_calendar(entries: list[dict[str, Any]], today: date) -> str:
    """One month grid per month from the first report to today, newest first. Weeks
    start on Sunday; days outside the month are blank."""
    by_day: dict[date, list[dict[str, Any]]] = {}
    for e in sorted(entries, key=lambda e: e["endTime"]):
        by_day.setdefault(date.fromisoformat(e["date"]), []).append(e)
    first = min(by_day, default=today)
    cal = calendar.Calendar(firstweekday=calendar.SUNDAY)
    heads = "".join(f"<th>{d}</th>" for d in ("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"))
    months = []
    for y, m in _months(min(first, today), max(today, max(by_day, default=today))):
        weeks = []
        for week in cal.monthdatescalendar(y, m):
            cells = []
            for d in week:
                if d.month != m:
                    cells.append('<td class="cal-out"></td>')
                    continue
                raids = "".join(_calendar_link(e) for e in by_day.get(d, []))
                css = " ".join(
                    c for c in ("cal-today" if d == today else "", "cal-has" if raids else "") if c
                )
                cls = f' class="{css}"' if css else ""
                cells.append(f'<td{cls}><div class="cal-day">{d.day}</div>{raids}</td>')
            weeks.append(f"<tr>{''.join(cells)}</tr>")
        months.append(
            f'<div class="cal-month"><h3>{calendar.month_name[m]} {y}</h3>'
            f'<table class="cal"><thead><tr>{heads}</tr></thead><tbody>{"".join(weeks)}</tbody></table></div>'
        )
    return f'<div class="cal-months">{"".join(months)}</div>'


def render_index(manifest: Manifest, now: datetime) -> str:
    """`now` is in the display time zone: it dates "today" on the calendar."""
    entries = sorted(manifest.values(), key=lambda e: e["endTime"], reverse=True)
    header = (
        f"<h1>{esc(SITE_TITLE)}</h1>"
        f'<div class="small">{len(entries)} reports · last updated {now:%Y-%m-%d %H:%M %Z}</div>'
    )
    body = (
        f"<section><h2>Last {LAST_N}</h2>"
        + table(
            ["Date", "Report", "Zone", "Kills", "Wipes", "Players"], _report_rows(entries[:LAST_N])
        )
        + "</section><section><h2>Calendar</h2>"
        + render_calendar(entries, now.date())
        + "</section>"
    )
    return page(SITE_TITLE, header, body)


def discord_message(entry: dict[str, Any], public_url: str) -> str:
    zone = f" · {entry['zone']}" if entry["zone"] else ""
    return (
        f"**{entry['title']}** — {entry['date']}{zone}\n"
        f"{entry['kills']} kills, {entry['wipes']} wipes\n"
        + ("⚠ Incomplete log, see the report for why\n" if entry.get("incomplete") else "")
        + f"{public_url}/{entry['path']}"
    )


def post_discord(webhook_url: str, content: str, session: requests.Session | None = None) -> bool:
    """Best effort. Never logs the URL (it is a credential) or the exception text,
    which for requests errors usually contains the URL."""
    try:
        r = (session or requests).post(
            webhook_url,
            json={
                "content": content,
                # The title comes from whoever uploaded the log: never let it ping.
                "allowed_mentions": {"parse": []},
            },
            timeout=15,
        )
        if r.status_code >= 400:
            log.warning("Discord post failed: HTTP %s", r.status_code)
            return False
        return True
    except Exception as exc:
        log.warning("Discord post failed: %s", type(exc).__name__)
        return False
