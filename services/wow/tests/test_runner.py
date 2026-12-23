import json
import logging
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest
from conftest import FakeClient

from config import Settings
from report import REPORT_VERSION
from runner import SAME_PULL_MS, drop_reports, group_uploads, missing_pulls, run, select_reports
from wcl import Throttled

WEBHOOK = "https://discord.com/api/webhooks/1/secret-token"
HOUR = 3_600_000


def listed(code, end, start=None, fights=None, zone="Hyjal Summit"):
    return {
        "code": code,
        "title": code,
        "startTime": start if start is not None else end - HOUR,
        "endTime": end,
        "zone": {"name": zone},
        "fights": fights if fights is not None else [{"encounterID": 618, "difficulty": 3}],
    }


def built(end, version=REPORT_VERSION):
    return {"endTime": end, "report_version": version}


class TestSelectReports:
    NOW = 100 * HOUR

    def select(self, listing, manifest=None, settle=60):
        todo, skipped, _ = select_reports(listing, manifest or {}, self.NOW, settle)
        return [(p.listing["code"], p.is_new) for p in todo], dict(skipped)

    def test_settle_window(self):
        listing = [
            listed("FRESH", self.NOW - HOUR + 1, start=self.NOW - HOUR),
            listed("SETTLED", self.NOW - HOUR),
        ]
        assert self.select(listing) == ([("SETTLED", True)], {"settling": 1})
        assert self.select(listing, settle=0)[0] == [("SETTLED", True), ("FRESH", True)]

    def test_manifest_hit_and_miss(self):
        listing = [listed("A", 10 * HOUR), listed("B", 20 * HOUR)]
        todo, skipped = self.select(listing, {"A": built(10 * HOUR)})
        assert todo == [("B", True)]
        assert skipped == {"up to date": 1}

    def test_end_time_changed_rebuilds(self):
        assert self.select([listed("A", 11 * HOUR)], {"A": built(10 * HOUR)})[0] == [("A", False)]

    def test_version_bump_rebuilds(self):
        manifest = {"A": built(10 * HOUR, version=REPORT_VERSION - 1)}
        assert self.select([listed("A", 10 * HOUR)], manifest)[0] == [("A", False)]

    def test_no_boss_pulls_skipped(self):
        listing = [
            listed("DUNG", 10 * HOUR, fights=[{"encounterID": 9001, "difficulty": 10}]),
            listed("TRASH", 10 * HOUR, fights=[]),
            {**listed("NULL", 10 * HOUR), "fights": None},
        ]
        assert self.select(listing) == ([], {"no boss pulls": 3})

    def test_settling_holds_the_whole_raid(self):
        # A second upload still settling may turn out to be the more complete one.
        listing = [listed("DONE", 10 * HOUR), listed("LIVE", self.NOW - 1, start=10 * HOUR - 1)]
        assert self.select(listing) == ([], {"settling": 2})

    def test_logger_left_running_does_not_delay_a_new_raid(self):
        # Both uploads' last pull ended an hour ago; one kept logging until just now.
        start = self.NOW - 3 * HOUR
        fights = [pull(True, start=HOUR, length=HOUR)]
        done = listed("DONE", self.NOW - HOUR, start=start, fights=fights)
        left_on = listed("LEFT_ON", self.NOW - 1, start=start, fights=fights)
        assert self.select([done, left_on]) == ([("LEFT_ON", True)], {"duplicate": 1})

    def test_recent_boss_pull_still_settles(self):
        start = self.NOW - 3 * HOUR
        fights = [pull(True), pull(False, start=HOUR, length=HOUR + 1)]
        listing = [listed("LIVE", self.NOW - 1, start=start, fights=fights)]
        assert self.select(listing) == ([], {"settling": 1})

    def test_rebuild_waits_for_the_whole_log_to_go_quiet(self):
        # Otherwise a logger left running would rebuild the report on every tick.
        start = self.NOW - 5 * HOUR
        manifest = {"A": built(self.NOW - 2 * HOUR)}
        growing = listed("A", self.NOW - 1, start=start, fights=[pull(True)])
        assert self.select([growing], manifest) == ([], {"settling": 1})
        quiet = listed("A", self.NOW - HOUR, start=start, fights=[pull(True)])
        assert self.select([quiet], manifest)[0] == [("A", False)]

    def test_oldest_first(self):
        listing = [listed("NEW", 20 * HOUR), listed("OLD", 10 * HOUR)]
        assert [c for c, _ in self.select(listing)[0]] == ["OLD", "NEW"]


@pytest.fixture
def settings(tmp_path):
    return Settings(
        client_id="id",
        client_secret="secret",
        guild_id=842527,
        out_dir=tmp_path,
        public_url="https://wow.example",
        discord_webhook_url=WEBHOOK,
        timezone=ZoneInfo("America/New_York"),
    )


@pytest.fixture
def now(raid):
    return datetime.fromtimestamp(raid["T0"] / 1000 + 86_400, UTC)


class Discord:
    def __init__(self, fail=False):
        self.fail, self.posts = fail, []

    def post(self, url, json, timeout):
        self.posts.append(json["content"])
        if self.fail:
            raise ConnectionError(url)
        return type("R", (), {"status_code": 204})()


def test_run_builds_writes_and_posts_once(settings, raid, now):
    discord = Discord()
    assert run(settings, FakeClient(raid), now, discord) == 1
    out = settings.out_dir
    manifest = json.loads((out / "manifest.json").read_text())
    assert list(manifest) == ["ABC123"]
    e = manifest["ABC123"]
    assert e["path"] == "reports/20251206_ABC123.html"
    assert (e["kills"], e["wipes"], e["pulls"], e["players"]) == (1, 1, 2, 4)
    assert e["report_version"] == REPORT_VERSION
    assert e["built_at"] == now.isoformat(timespec="seconds")
    assert (out / e["path"]).read_text().startswith("<!doctype html>")
    assert 'href="reports/20251206_ABC123.html"' in (out / "index.html").read_text()
    assert discord.posts == [
        "**Hyjal Tuesday** — 2025-12-06 · Hyjal Summit\n1 kills, 1 wipes\n"
        "https://wow.example/reports/20251206_ABC123.html"
    ]

    # A second tick right away builds nothing and posts nothing.
    client = FakeClient(raid)
    assert run(settings, client, now, discord) == 0
    assert len(client.calls) == 1
    assert len(discord.posts) == 1


def test_rebuild_does_not_post_and_replaces_moved_file(settings, raid, now):
    stale = settings.out_dir / "reports" / "20251205_ABC123.html"
    stale.parent.mkdir()
    stale.write_text("old")
    (settings.out_dir / "manifest.json").write_text(
        json.dumps(
            {
                "ABC123": {
                    "endTime": 1,
                    "report_version": REPORT_VERSION,
                    "path": "reports/20251205_ABC123.html",
                }
            }
        )
    )
    discord = Discord()
    assert run(settings, FakeClient(raid), now, discord) == 1
    assert discord.posts == []
    assert not stale.exists()


def test_no_webhook_no_post(settings, raid, now):
    from dataclasses import replace

    discord = Discord()
    run(replace(settings, discord_webhook_url=""), FakeClient(raid), now, discord)
    assert discord.posts == []


def test_failed_discord_post_does_not_fail_the_run(settings, raid, now, caplog):
    caplog.set_level(logging.DEBUG)
    assert run(settings, FakeClient(raid), now, Discord(fail=True)) == 1
    assert "Discord post failed" in caplog.text
    assert "secret-token" not in caplog.text


def test_throttle_keeps_finished_reports(settings, raid, now):
    second = {
        **raid["listing"]["reportData"]["reports"]["data"][0],
        "code": "LATER1",
        "startTime": raid["T0"] + HOUR,
    }
    raid["listing"]["reportData"]["reports"]["data"].append(second)
    with pytest.raises(Throttled):
        run(settings, FakeClient(raid, throttle_on="LATER1"), now, Discord())
    manifest = json.loads((settings.out_dir / "manifest.json").read_text())
    assert list(manifest) == ["ABC123"]
    assert "Hyjal Tuesday" in (settings.out_dir / "index.html").read_text()

    # The next tick builds only what was left.
    client = FakeClient(raid)
    assert run(settings, client, now, Discord()) == 1
    assert set(json.loads((settings.out_dir / "manifest.json").read_text())) == {"ABC123", "LATER1"}


def test_report_with_no_boss_pulls_after_listing_is_skipped(settings, raid, now):
    for f in raid["meta"]["reportData"]["report"]["fights"]:
        f["encounterID"] = 0
    assert run(settings, FakeClient(raid), now, Discord()) == 0
    assert not (settings.out_dir / "manifest.json").exists()
    assert "Nothing recorded." in (settings.out_dir / "index.html").read_text()


def test_build_one_ignores_settle_and_manifest(settings, raid):
    from runner import build_one

    # Built "now", inside the settle window, and already in the manifest: still built.
    now = datetime.fromtimestamp(raid["T0"] / 1000 + 60, UTC)
    (settings.out_dir / "manifest.json").write_text(
        json.dumps(
            {
                "ABC123": {
                    "endTime": raid["T0"] + 900_000,
                    "report_version": REPORT_VERSION,
                    "path": "reports/20251206_ABC123.html",
                }
            }
        )
    )
    assert build_one(settings, FakeClient(raid), "ABC123", now)
    manifest = json.loads((settings.out_dir / "manifest.json").read_text())
    assert manifest["ABC123"]["kills"] == 1
    assert (settings.out_dir / "reports/20251206_ABC123.html").exists()
    assert "Hyjal Tuesday" in (settings.out_dir / "index.html").read_text()


def test_build_one_no_boss_pulls(settings, raid):
    from runner import build_one

    for f in raid["meta"]["reportData"]["report"]["fights"]:
        f["difficulty"] = 10
    assert not build_one(settings, FakeClient(raid), "ABC123")
    assert not (settings.out_dir / "manifest.json").exists()


def pull(kill, start=0, length=60_000):
    return {
        "encounterID": 618,
        "difficulty": 3,
        "kill": kill,
        "startTime": start,
        "endTime": start + length,
    }


class TestDuplicateUploads:
    NOW = 100 * HOUR

    def select(self, listing, manifest=None):
        todo, skipped, drop = select_reports(listing, manifest or {}, self.NOW, 60)
        return [(p.listing["code"], p.is_new, p.replaces) for p in todo], dict(skipped), drop

    def test_groups_same_zone_overlapping_only(self):
        listing = [
            listed("A", 10 * HOUR, start=8 * HOUR),
            listed("B", 11 * HOUR, start=9 * HOUR),
            # Starts as B ends: a later raid, not the same one.
            listed("C", 12 * HOUR, start=11 * HOUR),
            listed("D", 10 * HOUR, start=8 * HOUR, zone="Barrow Deeps"),
        ]
        groups = [sorted(r["code"] for r in g) for g in group_uploads(listing)]
        assert sorted(groups) == [["A", "B"], ["C"], ["D"]]

    def test_most_kills_then_pulls_then_boss_time_then_length(self):
        base = dict(end=10 * HOUR, start=8 * HOUR)
        cases = [
            ([pull(True), pull(False)], [pull(True), pull(True)]),
            ([pull(True)], [pull(True), pull(False)]),
            ([pull(True, length=1)], [pull(True, length=2)]),
        ]
        for worse, better in cases:
            listing = [
                listed("WORSE", fights=worse, **base),
                listed("BETTER", fights=better, **base),
            ]
            assert self.select(listing)[0] == [("BETTER", True, ())]
        listing = [
            listed("SHORT", 10 * HOUR, start=9 * HOUR),
            listed("LONG", 10 * HOUR, start=8 * HOUR),
        ]
        assert self.select(listing) == ([("LONG", True, ())], {"duplicate": 1}, [])

    def test_tie_keeps_the_built_copy(self):
        listing = [listed("A", 10 * HOUR), listed("Z", 10 * HOUR)]
        assert self.select(listing)[0] == [("Z", True, ())]
        built_a = {"A": {**built(10 * HOUR), "path": "reports/a.html"}}
        assert self.select(listing, built_a) == ([], {"duplicate": 1, "up to date": 1}, [])

    def test_better_upload_replaces_built_one_without_discord(self):
        listing = [
            listed("OLD", 10 * HOUR, fights=[pull(True)]),
            listed("NEW", 10 * HOUR, fights=[pull(True), pull(True)]),
        ]
        todo, _, drop = self.select(listing, {"OLD": built(10 * HOUR)})
        assert todo == [("NEW", False, ("OLD",))]
        assert drop == []

    def test_stale_duplicate_dropped_when_best_is_up_to_date(self):
        listing = [
            listed("A", 10 * HOUR, fights=[pull(True)]),
            listed("B", 10 * HOUR, fights=[pull(False)]),
        ]
        manifest = {"A": built(10 * HOUR), "B": built(10 * HOUR)}
        assert self.select(listing, manifest) == (
            [],
            {"duplicate": 1, "up to date": 1},
            [("B", "A")],
        )


def test_drop_reports_removes_page_and_entry(tmp_path):
    (tmp_path / "reports").mkdir()
    (tmp_path / "reports" / "b.html").write_text("x")
    manifest = {"A": {"path": "reports/a.html"}, "B": {"path": "reports/b.html"}}
    drop_reports(tmp_path, manifest, [("B", "A"), ("GONE", "A")])
    assert list(manifest) == ["A"]
    assert not (tmp_path / "reports" / "b.html").exists()
    assert json.loads((tmp_path / "manifest.json").read_text()) == {"A": {"path": "reports/a.html"}}


def test_run_replaces_a_less_complete_upload(settings, raid, now, caplog):
    caplog.set_level(logging.INFO)
    listing = raid["listing"]["reportData"]["reports"]["data"]
    abc = listing[0]
    # Someone else's upload of the same raid: overlaps it but starts late, missing a pull.
    boss = {"encounterID": 618, "difficulty": 3}
    listing.append(
        {**abc, "code": "LATE01", "startTime": abc["startTime"] + 60_000, "fights": [boss]}
    )
    abc["fights"] = [boss, boss]
    late = settings.out_dir / "reports" / "20251206_LATE01.html"
    late.parent.mkdir()
    late.write_text("late")
    (settings.out_dir / "manifest.json").write_text(
        json.dumps({"LATE01": {**built(abc["endTime"]), "path": "reports/20251206_LATE01.html"}})
    )
    discord = Discord()
    assert run(settings, FakeClient(raid), now, discord) == 1
    assert list(json.loads((settings.out_dir / "manifest.json").read_text())) == ["ABC123"]
    assert not late.exists()
    assert discord.posts == []
    assert "LATE01: removed, a more complete upload of the same raid is ABC123" in caplog.text


def test_run_drops_a_stale_duplicate(settings, raid, now):
    abc = raid["listing"]["reportData"]["reports"]["data"][0]
    raid["listing"]["reportData"]["reports"]["data"].append(
        {**abc, "code": "LATE01", "startTime": abc["startTime"] + 60_000}
    )
    run(settings, FakeClient(raid), now, Discord())
    # Both got built before (e.g. by `make wow-report`); the next tick keeps ABC123 only.
    manifest = json.loads((settings.out_dir / "manifest.json").read_text())
    manifest["LATE01"] = {**manifest["ABC123"], "path": "reports/x.html"}
    (settings.out_dir / "manifest.json").write_text(json.dumps(manifest))
    assert run(settings, FakeClient(raid), now, Discord()) == 0
    assert list(json.loads((settings.out_dir / "manifest.json").read_text())) == ["ABC123"]


class TestMissingPulls:
    def upload(self, code, start, pulls):
        fights = [
            {"encounterID": e, "name": n, "difficulty": 3, "startTime": t} for e, n, t in pulls
        ]
        return {"code": code, "startTime": start, "fights": fights}

    def test_halves_of_one_raid(self):
        # FIRST logged bosses 1-2, SECOND joined late (its clock starts 10 minutes on).
        first = self.upload("FIRST", 0, [(1, "One", 60_000), (2, "Two", 900_000)])
        second = self.upload(
            "SECOND", 600_000, [(2, "Two", 300_000 + SAME_PULL_MS), (3, "Three", 1_200_000)]
        )
        assert missing_pulls(first, [second]) == (
            "Another upload of this raid (SECOND) has 1 boss pull this one is missing: Three.",
        )
        assert missing_pulls(second, [first]) == (
            "Another upload of this raid (FIRST) has 1 boss pull this one is missing: One.",
        )

    def test_same_boss_pulled_twice_counts_each_pull(self):
        best = self.upload("A", 0, [(1, "One", 0)])
        other = self.upload("B", 0, [(1, "One", 0), (1, None, 400_000), (1, "One", 800_000)])
        assert missing_pulls(best, [other]) == (
            "Another upload of this raid (B) has 2 boss pulls this one is missing: ?, One.",
        )
        assert missing_pulls(other, [best]) == ()


def test_new_upload_with_missing_pulls_rebuilds_without_discord():
    now = 100 * HOUR
    kept = listed("KEPT", 10 * HOUR, fights=[pull(True), pull(True, start=600_000)])
    built_kept = {"KEPT": built(10 * HOUR)}
    todo, _, _ = select_reports([kept], built_kept, now, 60)
    assert todo == []
    # Someone else's upload of the same night has a pull KEPT lacks.
    other = listed("OTHER", 10 * HOUR, fights=[pull(False, start=3_000_000)])
    todo, _, _ = select_reports([kept, other], built_kept, now, 60)
    assert [(p.listing["code"], p.is_new) for p in todo] == [("KEPT", False)]
    assert todo[0].upload_notes == (
        "Another upload of this raid (OTHER) has 1 boss pull this one is missing: ?.",
    )
    # Once built with those notes it is up to date again.
    built_kept["KEPT"]["upload_notes"] = list(todo[0].upload_notes)
    assert select_reports([kept, other], built_kept, now, 60)[0] == []


def test_run_records_upload_notes(settings, raid, now):
    listing = raid["listing"]["reportData"]["reports"]["data"]
    abc = listing[0]
    abc["fights"] = [
        {
            "encounterID": 618,
            "name": "Rage Winterchill",
            "difficulty": 3,
            "kill": True,
            "startTime": 100_000,
        }
    ]
    listing.append(
        {
            **abc,
            "code": "OTHER1",
            "fights": [
                {
                    "encounterID": 619,
                    "name": "Anetheron",
                    "difficulty": 3,
                    "kill": False,
                    "startTime": 500_000,
                }
            ],
        }
    )
    discord = Discord()
    run(settings, FakeClient(raid), now, discord)
    e = json.loads((settings.out_dir / "manifest.json").read_text())["ABC123"]
    note = "Another upload of this raid (OTHER1) has 1 boss pull this one is missing: Anetheron."
    assert e["upload_notes"] == [note]
    assert note in e["incomplete"]
    assert note in (settings.out_dir / e["path"]).read_text()
    assert "Incomplete log" in discord.posts[0]


def test_duplicate_of_a_report_off_the_listing_is_not_built():
    now = 100 * HOUR
    manifest = {
        "KEPT": {
            **built(10 * HOUR),
            "startTime": 8 * HOUR,
            "zone": "Hyjal Summit",
            "path": "reports/k.html",
        }
    }
    late = listed("LATE", 10 * HOUR, start=9 * HOUR)
    assert select_reports([late], manifest, now, 60) == ([], {"duplicate": 1}, [])
    # Another zone, or a later night, is a raid of its own.
    other_zone = listed("BARROW", 10 * HOUR, start=9 * HOUR, zone="Barrow Deeps")
    later = listed("NEXT", 30 * HOUR)
    todo, _, _ = select_reports([other_zone, later], manifest, now, 60)
    assert [p.listing["code"] for p in todo] == ["BARROW", "NEXT"]
    # An entry from before startTime was recorded can't be matched.
    del manifest["KEPT"]["startTime"]
    assert [p.listing["code"] for p in select_reports([late], manifest, now, 60)[0]] == ["LATE"]


def test_upload_notes_stay_when_the_other_upload_leaves_the_listing():
    now = 100 * HOUR
    note = "Another upload of this raid (GONE) has 1 boss pull this one is missing: ?."
    kept = listed("KEPT", 10 * HOUR, fights=[pull(True)])
    manifest = {"KEPT": {**built(10 * HOUR), "upload_notes": [note]}}
    assert select_reports([kept], manifest, now, 60)[0] == []
    # A new note is added to the old one, not swapped for it.
    other = listed("NEW", 10 * HOUR, fights=[pull(False, start=3_000_000)])
    todo, _, _ = select_reports([kept, other], manifest, now, 60)
    assert todo[0].upload_notes == (
        note,
        "Another upload of this raid (NEW) has 1 boss pull this one is missing: ?.",
    )
