"""One cron tick: list the guild's recent reports, build the ones that are new or
changed, then refresh the manifest and index."""

from __future__ import annotations

import logging
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import requests

from analysis import boss_fights, zone_name
from config import Settings
from publish import (
    INDEX,
    atomic_write,
    discord_message,
    load_manifest,
    post_discord,
    render_index,
    report_path,
    save_manifest,
)
from report import REPORT_VERSION, NoBossPulls, Report
from wcl import WclClient

log = logging.getLogger(__name__)

LIST_LIMIT = 25

# `fights` rides along so a report with no boss pulls (trash or dungeons only) is
# skipped, and duplicate uploads compared, without a second request on every tick.
REPORTS_Q = """
query($g:Int!, $n:Int){ reportData{ reports(guildID:$g, limit:$n){ data{
  code title startTime endTime zone{ name }
  fights(killType:Encounters){ encounterID name difficulty kill startTime endTime }
} } } }"""


@dataclass(frozen=True)
class Pending:
    listing: dict[str, Any]
    is_new: bool
    # Built duplicates of the same raid, removed once this one is written.
    replaces: tuple[str, ...] = ()
    # Boss pulls other uploads of the same raid have and this one lacks.
    upload_notes: tuple[str, ...] = ()


# Two uploads' pulls of the same boss starting this close together are the same pull.
SAME_PULL_MS = 30_000


def missing_pulls(best: dict[str, Any], others: Iterable[dict[str, Any]]) -> tuple[str, ...]:
    """A note per other upload of the raid that has boss pulls `best` doesn't."""

    def pulls(r: dict[str, Any]) -> list[tuple[int, int, str]]:
        return [
            (f["encounterID"], r["startTime"] + f.get("startTime", 0), f.get("name") or "?")
            for f in boss_fights(r.get("fights") or [])
        ]

    mine = pulls(best)
    notes = []
    for other in others:
        extra = [
            name
            for enc, t, name in pulls(other)
            if not any(enc == e and abs(t - t2) <= SAME_PULL_MS for e, t2, _ in mine)
        ]
        if extra:
            n = len(extra)
            notes.append(
                f"Another upload of this raid ({other['code']}) has {n} boss "
                f"pull{'s' if n > 1 else ''} this one is missing: {', '.join(extra)}."
            )
    return tuple(notes)


def group_uploads(listing: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """Reports of the same raid night: same zone, overlapping time ranges. Several
    raiders may upload (or live-log) the same raid."""
    groups: list[list[dict[str, Any]]] = []
    ends: list[int] = []
    for r in sorted(listing, key=lambda r: (zone_name(r), r["startTime"])):
        if groups and zone_name(groups[-1][0]) == zone_name(r) and r["startTime"] < ends[-1]:
            groups[-1].append(r)
            ends[-1] = max(ends[-1], r["endTime"])
        else:
            groups.append([r])
            ends.append(r["endTime"])
    return groups


def completeness(r: dict[str, Any], manifest: dict[str, dict[str, Any]]) -> tuple:
    """Higher is more complete: boss kills, boss pulls, time on bosses, log length.
    A tie keeps the copy already built so the site doesn't flip between them."""
    pulls = boss_fights(r.get("fights") or [])
    return (
        sum(bool(f.get("kill")) for f in pulls),
        len(pulls),
        sum(f.get("endTime", 0) - f.get("startTime", 0) for f in pulls),
        r["endTime"] - r["startTime"],
        r["code"] in manifest,
        r["code"],
    )


def last_pull_end(r: dict[str, Any]) -> int:
    """When the report's last boss pull ended, in epoch ms. Fight times are relative to
    the report's start; without them, the log's last activity stands in."""
    ends = [f["endTime"] for f in boss_fights(r.get("fights") or []) if f.get("endTime")]
    return r["startTime"] + max(ends) if ends else r["endTime"]


def last_activity(group: list[dict[str, Any]], manifest: dict[str, dict[str, Any]]) -> int:
    """What the settle window counts from. A raid not on the site yet counts from its
    last boss pull, so a logger left running afterwards doesn't delay it. One already
    built waits for the whole log to go quiet, or every tick would rebuild it while
    that logger runs."""
    if any(r["code"] in manifest for r in group):
        return max(r["endTime"] for r in group)
    return max(last_pull_end(r) for r in group)


def built_off_list(
    group: list[dict[str, Any]], manifest: dict[str, dict[str, Any]], listed: set[str]
) -> str | None:
    """The code of a built report of the same raid that is no longer in the listing,
    if any. Only `LIST_LIMIT` reports are listed, so of two uploads of one raid the
    earlier can drop off first; the other must not then be built as a new raid."""
    if any(r["code"] in manifest for r in group):
        return None
    zone = zone_name(group[0])
    start = min(r["startTime"] for r in group)
    end = max(r["endTime"] for r in group)
    for code, e in manifest.items():
        # Entries from before startTime was recorded can't be checked.
        if code in listed or "startTime" not in e:
            continue
        if (e.get("zone") or "") == zone and e["startTime"] < end and start < e["endTime"]:
            return code
    return None


def select_reports(
    listing: list[dict[str, Any]],
    manifest: dict[str, dict[str, Any]],
    now_ms: int,
    settle_minutes: int,
    version: int = REPORT_VERSION,
) -> tuple[list[Pending], Counter[str], list[tuple[str, str]]]:
    """Reports to build, oldest first; a count of why the rest were skipped; and built
    duplicates to remove now, as (duplicate, kept) pairs, because the copy that replaces
    them is already up to date."""
    todo: list[Pending] = []
    skipped: Counter[str] = Counter()
    drop: list[tuple[str, str]] = []
    with_bosses = []
    for r in listing:
        if boss_fights(r.get("fights") or []):
            with_bosses.append(r)
        else:
            skipped["no boss pulls"] += 1
    listed_codes = {r["code"] for r in listing}
    for group in group_uploads(with_bosses):
        if kept := built_off_list(group, manifest, listed_codes):
            # The kept upload fell off the end of the listing; this one is its duplicate.
            skipped["duplicate"] += len(group)
            drop += [(r["code"], kept) for r in group if r["code"] in manifest]
            continue
        if now_ms - last_activity(group, manifest) < settle_minutes * 60_000:
            # Probably still raiding or uploading; another upload may yet be the best.
            skipped["settling"] += len(group)
            continue
        best = max(group, key=lambda r: completeness(r, manifest))
        losers = tuple(r["code"] for r in group if r is not best and r["code"] in manifest)
        if len(group) > 1:
            skipped["duplicate"] += len(group) - 1
        built = manifest.get(best["code"])
        # Notes only accumulate: another upload falling off the listing doesn't make
        # this one complete, so it keeps its flag and isn't rebuilt for it.
        stored = tuple((built or {}).get("upload_notes", ()))
        found = missing_pulls(best, [r for r in group if r is not best])
        notes = stored + tuple(n for n in found if n not in stored)
        if (
            built
            and built["endTime"] == best["endTime"]
            and built["report_version"] == version
            and notes == stored
        ):
            skipped["up to date"] += 1
            drop += [(code, best["code"]) for code in losers]
            continue
        # A raid already on the site under another upload isn't news for Discord.
        todo.append(
            Pending(best, is_new=built is None and not losers, replaces=losers, upload_notes=notes)
        )
    todo.sort(key=lambda p: p.listing["startTime"])
    return todo, skipped, drop


def drop_reports(
    out: Path, manifest: dict[str, dict[str, Any]], pairs: Iterable[tuple[str, str]]
) -> None:
    """Remove each (duplicate, kept) pair's duplicate page and manifest entry."""
    pairs = [(code, kept) for code, kept in pairs if code in manifest]
    if not pairs:
        return
    for code, kept in pairs:
        (out / manifest.pop(code)["path"]).unlink(missing_ok=True)
        log.info("%s: removed, a more complete upload of the same raid is %s", code, kept)
    save_manifest(out, manifest)


def build_report(
    settings: Settings,
    client: WclClient,
    code: str,
    manifest: dict[str, dict[str, Any]],
    now: datetime,
    upload_notes: Iterable[str] = (),
) -> dict[str, Any] | None:
    """Build one report into the output dir and record it in the manifest. Returns
    its manifest entry, or None when it has no boss pulls."""
    out = settings.out_dir
    try:
        report = Report(client, code, settings.timezone, upload_notes=upload_notes)
    except NoBossPulls:
        log.info("%s: no boss pulls, skipped", code)
        return None
    report.load()
    path = report_path(report.started, code)
    atomic_write(out / path, report.render(now))
    previous = manifest.get(code)
    if previous and previous.get("path") not in (None, path):
        (out / previous["path"]).unlink(missing_ok=True)
    entry = {
        **report.summary(),
        "startTime": report.meta["startTime"],
        "endTime": report.meta["endTime"],
        "report_version": REPORT_VERSION,
        # Compared on later ticks: a new upload with pulls this one lacks rebuilds it.
        "upload_notes": report.upload_notes,
        "built_at": now.isoformat(timespec="seconds"),
        "path": path,
    }
    manifest[code] = entry
    # Saved per report, so a throttle or crash later in the run keeps this one.
    save_manifest(out, manifest)
    log.info("%s: wrote %s (%s)", code, path, "rebuilt" if previous else "new")
    return entry


def build_one(
    settings: Settings, client: WclClient, code: str, now: datetime | None = None
) -> bool:
    """`main build`: one report by code, ignoring the settle window and the manifest.
    Updates the manifest and index like a tick, but never posts to Discord."""
    now = now or datetime.now(UTC)
    manifest = load_manifest(settings.out_dir)
    try:
        return build_report(settings, client, code, manifest, now) is not None
    finally:
        atomic_write(
            settings.out_dir / INDEX, render_index(manifest, now.astimezone(settings.timezone))
        )


def run(
    settings: Settings,
    client: WclClient,
    now: datetime | None = None,
    session: requests.Session | None = None,
) -> int:
    """Returns the number of reports built. Raises Throttled when WCL runs out of
    points; whatever was built before that is already in the manifest."""
    now = now or datetime.now(UTC)
    out = settings.out_dir
    manifest = load_manifest(out)
    built = 0
    try:
        data = client.gql(REPORTS_Q, {"g": settings.guild_id, "n": LIST_LIMIT})
        listing = data["reportData"]["reports"]["data"]
        todo, skipped, drop = select_reports(
            listing, manifest, int(now.timestamp() * 1000), settings.settle_minutes
        )
        reasons = ", ".join(f"{n} {why}" for why, n in sorted(skipped.items()))
        log.info(
            "%d reports listed: %d to build%s",
            len(listing),
            len(todo),
            f", {reasons}" if reasons else "",
        )

        drop_reports(out, manifest, drop)

        for p in todo:
            entry = build_report(settings, client, p.listing["code"], manifest, now, p.upload_notes)
            if entry is None:
                continue
            built += 1
            # Only after the replacement is written, so a failed build leaves the old one up.
            drop_reports(out, manifest, [(code, p.listing["code"]) for code in p.replaces])
            if p.is_new and settings.discord_webhook_url:
                post_discord(
                    settings.discord_webhook_url,
                    discord_message(entry, settings.public_url),
                    session,
                )
    finally:
        # Even on a throttle: the index should list whatever did get built.
        atomic_write(out / INDEX, render_index(manifest, now.astimezone(settings.timezone)))
    return built
