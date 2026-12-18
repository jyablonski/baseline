import json
import logging
import os
import stat
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
import requests

import publish
from publish import (
    atomic_write,
    discord_message,
    load_manifest,
    post_discord,
    render_calendar,
    render_index,
    report_path,
    save_manifest,
)

WEBHOOK = "https://discord.com/api/webhooks/123/super-secret-token"


def entry(code, end, **kw):
    return {
        "title": f"Raid {code}",
        "zone": "Hyjal Summit",
        "date": "2026-12-15",
        "kills": 3,
        "wipes": 2,
        "pulls": 5,
        "players": 20,
        "endTime": end,
        "report_version": 1,
        "built_at": "2026-12-16T00:00:00+00:00",
        "path": f"reports/20261215_{code}.html",
        **kw,
    }


class TestAtomicWrite:
    def test_writes_readable_file_and_creates_dirs(self, tmp_path):
        path = tmp_path / "reports" / "a.html"
        atomic_write(path, "hello")
        assert path.read_text() == "hello"
        assert stat.S_IMODE(path.stat().st_mode) == 0o644
        assert os.listdir(path.parent) == ["a.html"]

    def test_failure_leaves_old_file_and_no_temp(self, tmp_path, monkeypatch):
        path = tmp_path / "a.html"
        path.write_text("old")

        def boom(src, dst):
            raise OSError("disk full")

        monkeypatch.setattr(publish.os, "replace", boom)
        with pytest.raises(OSError):
            atomic_write(path, "new")
        assert path.read_text() == "old"
        assert os.listdir(tmp_path) == ["a.html"]


def test_manifest_round_trip(tmp_path):
    assert load_manifest(tmp_path) == {}
    save_manifest(tmp_path, {"A": entry("A", 1)})
    assert load_manifest(tmp_path) == {"A": entry("A", 1)}
    assert json.loads((tmp_path / "manifest.json").read_text())["A"]["endTime"] == 1


def test_report_path():
    assert report_path(datetime(2026, 12, 15, 21, 0), "JmwW") == "reports/20261215_JmwW.html"


def test_index_title_last_n_and_timestamp():
    manifest = {"OLD": entry("OLD", 1), "NEW": entry("NEW", 2, wipes=0, zone="")}
    html = render_index(manifest, datetime(2026, 12, 18, 12, 30, tzinfo=UTC))
    assert "<h1>god I miss her Raid Reports</h1>" in html
    assert "<title>god I miss her Raid Reports</title>" in html
    last = html[html.index("Last 10") : html.index("Calendar")]
    assert last.index("Raid NEW") < last.index("Raid OLD")
    assert '<a href="reports/20261215_NEW.html">Raid NEW</a>' in last
    assert "last updated 2026-12-18 12:30 UTC" in html
    assert "2 reports" in html


def test_last_n_caps_the_table_but_the_calendar_has_everything():
    manifest = {f"R{i:02}": entry(f"R{i:02}", i, date=f"2026-12-{i + 1:02}") for i in range(12)}
    html = render_index(manifest, datetime(2026, 12, 18, tzinfo=UTC))
    last = html[html.index("Last 10") : html.index("Calendar")]
    cal = html[html.index("Calendar") :]
    assert [f"Raid R{i:02}" in last for i in (11, 2, 1, 0)] == [True, True, False, False]
    assert all(f'title="Raid R{i:02}"' in cal for i in range(12))


def test_calendar_months_days_and_today():
    manifest = {
        "A": entry("A", 1, date="2026-10-30", zone="Hyjal Summit", kills=2, wipes=1),
        "B": entry("B", 2, date="2026-12-15", zone="", title="Untitled", wipes=0),
    }
    cal = render_calendar(list(manifest.values()), date(2026, 12, 18))
    # Newest month first, every month from the first report to today.
    months = [m for m in ("December 2026", "November 2026", "October 2026") if m in cal]
    assert months == ["December 2026", "November 2026", "October 2026"]
    assert cal.index("December 2026") < cal.index("October 2026")
    assert "September 2026" not in cal
    assert (
        '<td class="cal-has"><div class="cal-day">30</div><a class="cal-raid" href="reports/20261215_A.html"'
        in cal
    )
    assert 'title="Raid A">Hyjal Summit</a>' in cal
    # No zone: falls back to the title.
    assert 'title="Untitled">Untitled</a>' in cal
    assert '<td class="cal-today"><div class="cal-day">18</div></td>' in cal
    # December 2026 starts on a Tuesday: two blank days lead the first week.
    dec = cal[cal.index("December 2026") : cal.index("November 2026")]
    assert (
        dec.index(
            '<td class="cal-out"></td><td class="cal-out"></td><td><div class="cal-day">1</div>'
        )
        > 0
    )


def test_calendar_with_no_reports_shows_this_month():
    cal = render_calendar([], date(2026, 12, 18))
    assert "December 2026" in cal and "November 2026" not in cal


def test_calendar_report_after_today_month():
    cal = render_calendar([entry("A", 1, date="2027-01-02")], date(2026, 12, 18))
    assert cal.index("January 2027") < cal.index("December 2026")


def test_discord_message():
    msg = discord_message(entry("A", 1), "https://wow.example")
    assert msg == (
        "**Raid A** — 2026-12-15 · Hyjal Summit\n3 kills, 2 wipes\n"
        "https://wow.example/reports/20261215_A.html"
    )


class FakeSession:
    def __init__(self, status=204, exc=None):
        self.status, self.exc, self.posts = status, exc, []

    def post(self, url, **kw):
        self.posts.append((url, kw))
        if self.exc:
            raise self.exc
        return type("R", (), {"status_code": self.status})()


class TestPostDiscord:
    def test_success(self):
        s = FakeSession()
        assert post_discord(WEBHOOK, "hi", s)
        assert s.posts == [
            (WEBHOOK, {"json": {"content": "hi", "allowed_mentions": {"parse": []}}, "timeout": 15})
        ]

    def test_http_error_logged_without_url(self, caplog):
        caplog.set_level(logging.DEBUG)
        assert not post_discord(WEBHOOK, "hi", FakeSession(status=401))
        assert "HTTP 401" in caplog.text
        assert "super-secret-token" not in caplog.text

    def test_exception_logged_without_url(self, caplog):
        caplog.set_level(logging.DEBUG)
        exc = requests.ConnectionError(f"Max retries exceeded with url: {WEBHOOK}")
        assert not post_discord(WEBHOOK, "hi", FakeSession(exc=exc))
        assert "ConnectionError" in caplog.text
        assert "super-secret-token" not in caplog.text


def test_paths_are_relative_to_out_dir():
    assert not Path(report_path(datetime(2026, 1, 1), "A")).is_absolute()


def test_incomplete_reports_marked_orange():
    whole = {
        "date": "2026-12-15",
        "endTime": 2,
        "path": "reports/a.html",
        "title": "A",
        "zone": "Hyjal Summit",
        "kills": 1,
        "wipes": 0,
        "players": 20,
    }
    part = {
        **whole,
        "date": "2026-12-16",
        "endTime": 3,
        "path": "reports/b.html",
        "title": "B",
        "incomplete": ["Logging started late.", "Ended early."],
    }
    html = render_index({"A": whole, "B": part}, datetime(2026, 12, 18, tzinfo=UTC))
    assert (
        '<a href="reports/b.html">B</a><span class="warn-badge" title="Logging started late. Ended early.">incomplete</span>'
        in html
    )
    assert (
        'class="cal-raid cal-warn" href="reports/b.html" title="B (incomplete log)">Hyjal Summit ⚠</a>'
        in html
    )
    assert 'class="cal-raid" href="reports/a.html" title="A">Hyjal Summit</a>' in html
    assert (
        discord_message(part, "https://w").splitlines()[2]
        == "⚠ Incomplete log, see the report for why"
    )
    assert "Incomplete" not in discord_message(whole, "https://w")
