"""One Warcraft Logs report → one self-contained HTML page.

Boss pulls only unless a section says otherwise:
  - overview: pulls, kills, wipes, deaths per pull
  - raid flow: raid, boss, trash and idle time, the gap before each pull, and who
    started it
  - consumables: flask / elixir / food / juju uptime per player, weapon buff at pull,
    Windfury procs, and potion, healthstone and rune counts (those cover the whole log)
  - gear: slots missing an enchant, and empty slots, from each player's last snapshot
  - boss debuffs: Sunder (any and 5 stacks), Expose, Thunder Clap, CoE, Faerie Fire, etc.
    uptime per pull, plus who cast them
  - totems: share of boss-pull time each shaman's totems were down, from their casts, and
    the enemy spells their Grounding Totems ate (whole log)
  - deaths: killing blow, and whether the player used an HP pot or healthstone first
  - dispels per player, what they removed, and how long each debuff stayed up first
  - interrupts and CC (stuns landed / cast) per player across the whole log, and how
    many casts of each kicked spell went off anyway
  - parries: who got parried by a boss, and how many extra boss swings that cost
"""

from __future__ import annotations

import json
import logging
from collections import Counter, defaultdict
from collections.abc import Iterable
from datetime import datetime
from statistics import median
from typing import Any
from zoneinfo import ZoneInfo

from analysis import (
    AGI_CLASSES,
    AGI_SPECS,
    ARMOR,
    BOSS_DEBUFFS,
    CAST_COLUMNS,
    CC_SPELLS,
    CORE_DEBUFFS,
    DEBUFF_BY_AURA,
    DEBUFF_CLASSES,
    DISPEL_COLUMNS,
    DISPEL_KINDS,
    ELIXIR_GROUPS,
    ENCHANT_SLOTS,
    GROUNDING,
    MELEE,
    MELEE_CLASSES,
    MELEE_SPECS,
    PARRY,
    SLOT_NAMES,
    SUNDER_FULL,
    TOTEM_CALL,
    TOTEM_COLUMNS,
    TOTEM_RECALL,
    TOTEMS,
    WINDFURY,
    Fight,
    Interval,
    boss_fights,
    cast_outcomes,
    classify_buff,
    classify_cast,
    clip,
    covered,
    death_rows,
    debuff_intervals,
    debuff_windows,
    dur,
    elixir_group,
    gear_audit,
    grounding_drops,
    haste_cuts,
    id_filter,
    incomplete_notes,
    mmss,
    spell_name,
    totem_intervals,
    zone_bosses,
    zone_name,
)
from render import (
    CLASS_COLORS,
    cards,
    count_td,
    esc,
    gap_td,
    none_td,
    page,
    pct_td,
    secs_td,
    table,
    td,
)
from wcl import WclClient

log = logging.getLogger(__name__)

# Bump when the report's content or layout changes: every report in the manifest is
# rebuilt on the next run.
REPORT_VERSION = 13

ROLE_ORDER = {"Tank": 0, "Healer": 1, "DPS": 2}
SECTIONS = {
    "overview": "Overview",
    "flow": "Raid flow",
    "consumables": "Consumables",
    "gear": "Gear",
    "debuffs": "Debuffs",
    "totems": "Totems",
    "deaths": "Deaths",
    "dispels": "Dispels",
    "interrupts": "Interrupts",
    "cc": "CC",
    "parries": "Parries",
}

REPORT_Q = """
query($c:String!){ reportData{ report(code:$c){
  title startTime endTime guild{ name } zone{ name encounters{ id name } }
  fights(killType:Encounters){
    id name encounterID kill startTime endTime size difficulty fightPercentage friendlyPlayers
    enemyNPCs{ id }
  }
  allFights: fights{ id encounterID startTime endTime }
  masterData{ abilities{ gameID name } actors{ id name type subType petOwner } }
} } }"""

EVENTS_Q = """
query($c:String!, $f:[Int], $d:EventDataType, $h:HostilityType, $x:String, $s:Float, $e:Float){
  reportData{ report(code:$c){
    events(fightIDs:$f, dataType:$d, hostilityType:$h, filterExpression:$x,
           startTime:$s, endTime:$e, limit:10000){ data nextPageTimestamp }
  } }
}"""

TABLE_Q = """
query($c:String!, $f:[Int], $d:TableDataType){
  reportData{ report(code:$c){ table(dataType:$d, fightIDs:$f) } }
}"""

PLAYERS_Q = """
query($c:String!, $f:[Int]){ reportData{ report(code:$c){ playerDetails(fightIDs:$f) } } }
"""


# endTime for later pages of a fight-ID request: past the end of any log, the fights
# still bound the events.
OPEN_END = 10**12


class NoBossPulls(Exception):
    pass


def fetch_events(
    client: WclClient,
    code: str,
    data_type: str,
    fight_ids: list[int] | None = None,
    hostility: str = "Friendlies",
    filt: str | None = None,
    span: tuple[int, int] | None = None,
) -> list[dict[str, Any]]:
    """All pages of events. Pass span=(start, end) instead of fight_ids for the whole log."""
    start, end = span or (None, None)
    out: list[dict[str, Any]] = []
    while True:
        variables = {
            "c": code,
            "f": fight_ids,
            "d": data_type,
            "h": hostility,
            "x": filt,
            "s": start,
            "e": end,
        }
        page_ = client.gql(EVENTS_Q, variables)["reportData"]["report"]["events"]
        out += page_["data"]
        start = page_.get("nextPageTimestamp")
        # A page with a startTime and no endTime comes back empty, which used to drop
        # every page after the first on fight-ID requests.
        end = end if end is not None else OPEN_END
        if not start:
            return out


def fetch_table(client: WclClient, code: str, data_type: str, fight_ids: list[int]) -> Any:
    data = client.gql(TABLE_Q, {"c": code, "f": fight_ids, "d": data_type})
    return data["reportData"]["report"]["table"]["data"]


def fetch_buff_bands(
    client: WclClient, code: str, fight_ids: list[int]
) -> dict[tuple[int, str, str], list[Interval]]:
    """Uptime bands per (player, category, label) for every consumable buff seen on a boss pull.

    The per-ability Buffs table already counts buffs applied before the pull, which raw
    events don't, so ask for one table per consumable, batched into a single request.
    """
    auras = fetch_table(client, code, "Buffs", fight_ids)["auras"]
    classified = {a["guid"]: classify_buff(a["guid"], spell_name(a["name"])) for a in auras}
    wanted = {g: c for g, c in classified.items() if c}
    if not wanted:
        return {}
    parts = " ".join(f"a{g}: table(dataType:Buffs, fightIDs:$f, abilityID:{g})" for g in wanted)
    q = f"query($c:String!, $f:[Int]){{ reportData{{ report(code:$c){{ {parts} }} }} }}"
    data = client.gql(q, {"c": code, "f": fight_ids})["reportData"]["report"]
    bands: defaultdict[tuple[int, str, str], list[Interval]] = defaultdict(list)
    for g, (cat, label) in wanted.items():
        for row in data[f"a{g}"]["data"]["auras"]:
            bands[(row["id"], cat, label)] += [
                (b["startTime"], b["endTime"]) for b in row.get("bands", [])
            ]
    return bands


# How much of each pull's start to look at for who started it, and pulls per request.
PULL_START_MS = 5000
PULL_EVENTS = 200
PULL_CHUNK = 10
# A non-tank who opens this little ahead of the tank pulled with them, not for them.
PULL_GRACE_MS = 1000
PULL_STREAMS = (
    ("d", "DamageDone", "Friendlies"),
    ("t", "DamageTaken", "Friendlies"),
    ("b", "Debuffs", "Enemies"),
)


def fetch_pull_starts(
    client: WclClient, code: str, fights: list[Fight]
) -> dict[int, dict[str, list[dict[str, Any]]]]:
    """The first seconds of each pull: damage dealt ("d") and taken ("t") by friendlies,
    and debuffs put on enemies ("b"). One aliased request per PULL_CHUNK pulls."""
    out: dict[int, dict[str, list[dict[str, Any]]]] = {}
    for i in range(0, len(fights), PULL_CHUNK):
        chunk = fights[i : i + PULL_CHUNK]
        parts = [
            f"{alias}{f['id']}: events(startTime:{f['startTime']}, "
            f"endTime:{f['startTime'] + PULL_START_MS}, dataType:{data_type}, "
            f"hostilityType:{hostility}, limit:{PULL_EVENTS}){{ data }}"
            for f in chunk
            for alias, data_type, hostility in PULL_STREAMS
        ]
        q = f"query($c:String!){{ reportData{{ report(code:$c){{ {' '.join(parts)} }} }} }}"
        data = client.gql(q, {"c": code})["reportData"]["report"]
        for f in chunk:
            out[f["id"]] = {a: data[f"{a}{f['id']}"]["data"] for a, _, _ in PULL_STREAMS}
    return out


def player_roles(client: WclClient, code: str, fight_ids: list[int]) -> dict[int, tuple[str, str]]:
    details = client.gql(PLAYERS_Q, {"c": code, "f": fight_ids})["reportData"]["report"]
    roles: dict[int, tuple[str, str]] = {}
    for key, role in (("tanks", "Tank"), ("healers", "Healer"), ("dps", "DPS")):
        for p in details["playerDetails"]["data"]["playerDetails"].get(key, []):
            spec = max(p.get("specs") or [{"spec": ""}], key=lambda s: s.get("count", 0))
            roles.setdefault(p["id"], (role, spec["spec"]))
    return roles


def fight_label(fight: Fight, code: str, host: str) -> str:
    if fight["kill"]:
        result = '<span class="good-t">kill</span>'
    else:
        result = f'<span class="bad-t">wipe {fight.get("fightPercentage") or 0:.0f}%</span>'
    link = f"https://{host}/reports/{code}#fight={fight['id']}"
    return f'<a href="{esc(link)}">{esc(fight["name"])}</a> {result}'


def lead_td(lead: int | None, tank: bool, seen: int) -> str:
    """How long after a non-tank started the pull the tank engaged. `lead` is None when
    no tank showed up in the `seen` ms of events after the opener."""
    if tank:
        return none_td()
    if lead is None:
        return td(f"over {seen / 1000:.1f}s", sort=seen, css="bad" if seen > PULL_GRACE_MS else "")
    return td(f"{lead / 1000:.1f}s", sort=lead)


class Report:
    def __init__(
        self,
        client: WclClient,
        code: str,
        tz: ZoneInfo,
        upload_notes: Iterable[str] = (),
    ):
        self.client = client
        self.code = code
        self.tz = tz
        meta = client.gql(REPORT_Q, {"c": code})["reportData"]["report"]
        # Uploaders can leave the title blank, which would make an invisible link.
        meta["title"] = (meta["title"] or "").strip() or zone_name(meta) or "Untitled raid"
        self.meta = meta
        fights = boss_fights(meta["fights"])
        if not fights:
            raise NoBossPulls(code)
        self.fights = {f["id"]: f for f in fights}
        self.fight_ids = list(self.fights)

        md = meta["masterData"]
        self.abilities: dict[int, str] = {
            a["gameID"]: spell_name(a["name"]) for a in md["abilities"]
        }
        actors = {a["id"]: a for a in md["actors"]}
        self.actor_names: dict[int, str] = {a["id"]: a["name"] for a in md["actors"]}
        self.player_ids = {p for f in fights for p in f["friendlyPlayers"]}
        self.players: dict[int, dict[str, str]] = {
            pid: {"name": actors[pid]["name"], "class": actors[pid]["subType"]}
            for pid in self.player_ids
            if pid in actors
        }
        # Pet dispels and kicks (Devour Magic, Spell Lock) count for the owner.
        self.owner = {a["id"]: a["petOwner"] for a in md["actors"] if a.get("petOwner")}
        boss_actors = {a["id"] for a in md["actors"] if a["subType"] == "Boss"}
        self.boss_ids: dict[int, set[int]] = {}
        for f in fights:
            enemies = {n["id"] for n in f.get("enemyNPCs") or []}
            # Fall back to every enemy when no NPC on the pull is flagged as a boss.
            self.boss_ids[f["id"]] = (enemies & boss_actors) or enemies
        self.present_ms: Counter[int] = Counter()
        self.pulls: Counter[int] = Counter()
        for f in fights:
            for pid in f["friendlyPlayers"]:
                self.present_ms[pid] += dur(f)
                self.pulls[pid] += 1

        # From the runner: boss pulls other uploads of the same raid have that this lacks.
        self.upload_notes = list(upload_notes)
        self.log_notes: list[str] = []

        roles = player_roles(client, code, self.fight_ids)
        for pid, p in self.players.items():
            p["role"], p["spec"] = roles.get(pid, ("DPS", ""))

    @property
    def started(self) -> datetime:
        return datetime.fromtimestamp(self.meta["startTime"] / 1000, self.tz)

    def summary(self) -> dict[str, Any]:
        kills = sum(1 for f in self.fights.values() if f["kill"])
        return {
            "title": self.meta["title"],
            "zone": zone_name(self.meta),
            "date": f"{self.started:%Y-%m-%d}",
            "kills": kills,
            "wipes": len(self.fights) - kills,
            "pulls": len(self.fights),
            "players": len(self.players),
            "incomplete": self.notes,
        }

    @property
    def notes(self) -> list[str]:
        """Why this log looks incomplete; empty when it looks whole. Needs load()."""
        return self.log_notes + self.upload_notes

    def by_player(self, pid: int) -> int:
        return self.owner.get(pid, pid)

    def label(self, fight: Fight) -> str:
        return fight_label(fight, self.code, self.client.host)

    def player_td(self, pid: int) -> str:
        p = self.players.get(pid)
        if not p:
            return td("?")
        color = CLASS_COLORS.get(p["class"], "#ccc")
        return td(
            f'<span style="color:{color}">{esc(p["name"])}</span>',
            sort=p["name"],
            title=f"{p['spec']} {p['class']}".strip(),
        )

    def role_td(self, pid: int) -> str:
        p = self.players[pid]
        return td(esc(p["role"]), sort=ROLE_ORDER.get(p["role"], 9))

    def sorted_players(self, pids=None) -> list[int]:
        pool = self.players if pids is None else [p for p in pids if p in self.players]
        return sorted(
            pool,
            key=lambda pid: (
                ROLE_ORDER.get(self.players[pid]["role"], 9),
                self.players[pid]["class"],
                self.players[pid]["name"],
            ),
        )

    # ------------------------------------------------------------ fetch everything

    def events_for(
        self,
        data_type: str,
        ids: Iterable[int],
        *,
        event_type: str | None = None,
        hostility: str = "Friendlies",
        boss_pulls: bool = False,
    ) -> list[dict[str, Any]]:
        """Events for these ability IDs over the whole log (or boss pulls only); none,
        without a request, when the report has none of the abilities."""
        ids = set(ids)
        if not ids:
            return []
        filt = id_filter(ids)
        if event_type:
            filt = f'type = "{event_type}" and {filt}'
        if boss_pulls:
            return fetch_events(self.client, self.code, data_type, self.fight_ids, hostility, filt)
        span = (0, self.meta["endTime"] - self.meta["startTime"])
        return fetch_events(
            self.client, self.code, data_type, hostility=hostility, filt=filt, span=span
        )

    def load(self) -> None:
        log.info(
            "%s (%s): %d boss pulls, %d players",
            self.meta["title"],
            self.code,
            len(self.fights),
            len(self.players),
        )
        names = self.abilities
        cast_kinds = {g: k for g, n in names.items() if (k := classify_cast(g, n))}
        debuff_ids = {g for g, n in names.items() if n in DEBUFF_BY_AURA}

        self.bands = fetch_buff_bands(self.client, self.code, self.fight_ids)

        span = (0, self.meta["endTime"] - self.meta["startTime"])
        casts = self.events_for("Casts", cast_kinds.keys() | debuff_ids, event_type="cast")
        self.consumable_casts: defaultdict[int, list[dict[str, Any]]] = defaultdict(list)
        self.debuff_casts: Counter[tuple[int, str]] = Counter()
        for e in casts:
            gid, pid = e["abilityGameID"], e.get("sourceID", -1)
            if gid in cast_kinds:
                self.consumable_casts[pid].append(
                    {**e, "kind": cast_kinds[gid], "name": names[gid]}
                )
            elif e.get("fight") in self.fights:
                self.debuff_casts[pid, DEBUFF_BY_AURA[names[gid]]] += 1

        events = self.events_for("Debuffs", debuff_ids, hostility="Enemies", boss_pulls=True)
        self.debuffs = debuff_intervals(events, self.fights, self.boss_ids, names)

        deaths = [
            d
            for d in fetch_table(self.client, self.code, "Deaths", self.fight_ids)["entries"]
            if d["id"] in self.players and d["fight"] in self.fights
        ]
        self.deaths = death_rows(deaths, self.consumable_casts, self.fights)
        self.dispels = fetch_events(self.client, self.code, "Dispels", self.fight_ids)
        # How long each dispelled debuff stayed on players: its applications and ticks.
        cleansed = {
            e["extraAbilityGameID"]
            for e in self.dispels
            if e.get("type") == "dispel" and not e.get("isBuff") and "extraAbilityGameID" in e
        }
        self.debuff_windows = [
            w
            for w in debuff_windows(
                self.events_for("Debuffs", cleansed, boss_pulls=True),
                self.dispels,
                self.events_for("DamageTaken", cleansed, boss_pulls=True),
                self.fights,
            )
            if w["target"] in self.players
        ]
        # Interrupts and CC cover the whole log: in practice they happen on trash.
        self.interrupts = fetch_events(self.client, self.code, "Interrupts", span=span)
        # Every cast of a spell someone kicked, to count the ones that went off anyway.
        kicked = {
            e["extraAbilityGameID"]
            for e in self.interrupts
            if e.get("type") == "interrupt" and "extraAbilityGameID" in e
        }
        self.cast_outcomes = cast_outcomes(
            self.events_for("Casts", kicked, hostility="Enemies"), self.interrupts
        )
        cc_ids = {g for g, n in names.items() if n in CC_SPELLS}
        self.cc_casts = self.events_for("Casts", cc_ids, event_type="cast")
        # A stun that lands is a debuff on its target; an immune or resisted one isn't.
        self.cc_applied = self.events_for(
            "Debuffs", cc_ids, event_type="applydebuff", hostility="Enemies"
        )

        self.weapon_buffed: Counter[int] = Counter()
        # Pulls with a gear/aura snapshot, per player. A pull without one (the log
        # started mid-pull) shows no buff applied before it, so uptime leaves it out.
        self.snapshot_fights: defaultdict[int, set[int]] = defaultdict(set)
        # Each player's gear at their last snapshot of the night.
        self.gear: dict[int, list[dict[str, Any]]] = {}
        latest: dict[int, int] = {}
        snapped: set[tuple[str, str] | None] = set()
        for e in fetch_events(self.client, self.code, "CombatantInfo", self.fight_ids):
            gear = e.get("gear") or []
            for a in e.get("auras") or []:
                snapped.add(classify_buff(a["ability"], spell_name(a.get("name") or "")))
            self.snapshot_fights[e["sourceID"]].add(e.get("fight", -1))
            if gear and e["timestamp"] >= latest.get(e["sourceID"], -1):
                latest[e["sourceID"]] = e["timestamp"]
                self.gear[e["sourceID"]] = gear
            if len(gear) > 15 and gear[15].get("temporaryEnchant"):
                self.weapon_buffed[e["sourceID"]] += 1

        # Elixirs no snapshot lists, though other auras are there. Nothing shows one was up
        # until it drops, so the Buffs table only has the pulls its owner died on.
        self.unsnapped: set[str] = (
            {lab for _, cat, lab in self.bands if cat == "Elixir" and (cat, lab) not in snapped}
            if snapped
            else set()
        )

        snapshots = Counter(f for fights in self.snapshot_fights.values() for f in fights)
        self.log_notes = incomplete_notes(
            list(self.fights.values()),
            self.meta["endTime"] - self.meta["startTime"],
            zone_bosses(self.meta),
            snapshots,
        )

        # Totem casts over the whole log: one dropped before the pull still counts.
        totem_ids = {g for g, n in names.items() if n in TOTEMS or n in (TOTEM_RECALL, TOTEM_CALL)}
        totem_casts = self.events_for("Casts", totem_ids, event_type="cast")
        shamans = {pid for pid, p in self.players.items() if p["class"] == "Shaman"}
        # Totems die with the shaman, on trash too, so deaths come from the whole log.
        died: defaultdict[int, list[int]] = defaultdict(list)
        if shamans:
            for e in fetch_events(self.client, self.code, "Deaths", span=span):
                if e.get("type") == "death" and e.get("targetID") in shamans:
                    died[e["targetID"]].append(e["timestamp"])
        self.totems = totem_intervals(
            [e for e in totem_casts if e.get("sourceID") in shamans], names, died
        )

        self.grounding: list[dict[str, Any]] = []
        self.groundable: Counter[int] = Counter()
        if grounding_ids := {g for g, n in names.items() if n == GROUNDING}:
            self.grounding = grounding_drops(
                self.events_for("Summons", grounding_ids),
                fetch_events(
                    self.client,
                    self.code,
                    "Casts",
                    hostility="Enemies",
                    filt=f'target.name = "{GROUNDING}"',
                    span=span,
                ),
            )
            # Every cast of a spell a totem ate, to show how many got through.
            eaten = {e["abilityGameID"] for d in self.grounding for e in d["ate"]}
            self.groundable = Counter(
                e["abilityGameID"]
                for e in self.events_for("Casts", eaten, event_type="cast", hostility="Enemies")
            )

        wf_ids = {g for g, n in names.items() if n == WINDFURY}
        # No event_type filter: the API's `type = "damage"` drops parried, dodged and missed
        # hits, and an avoided proc is still a proc.
        wf_hits = self.events_for("DamageDone", wf_ids, boss_pulls=True)
        self.wf_procs: Counter[int] = Counter(
            self.by_player(e.get("sourceID", -1))
            for e in wf_hits
            if e.get("type") == "damage" and e.get("fight") in self.fights
        )
        self.load_parries()
        self.load_openers()

    def load_openers(self) -> None:
        """Who started each pull: the first friendly to deal damage, debuff an enemy or
        get hit, and when a tank first did."""
        self.openers: dict[int, dict[str, Any]] = {}
        pulls = sorted(self.fights.values(), key=lambda f: f["startTime"])
        for fid, streams in fetch_pull_starts(self.client, self.code, pulls).items():
            # A stream that hit the event cap shows nothing after its last event, so a
            # tank missing from what was fetched is only known absent until then.
            seen_until = min(
                [es[-1]["timestamp"] for es in streams.values() if len(es) >= PULL_EVENTS]
                + [self.fights[fid]["startTime"] + PULL_START_MS]
            )
            acts: list[tuple[int, int, str]] = []
            for e in streams["d"] + streams["b"]:
                if e.get("type") not in ("damage", "applydebuff"):
                    continue
                src, target = e.get("sourceID", -1), e.get("targetID", -1)
                pid = self.by_player(src)
                if pid not in self.players or self.by_player(target) in self.players:
                    continue
                spell = self.abilities.get(e["abilityGameID"], "?")
                how = f"{spell} on {self.actor_names.get(target, '?')}"
                if src != pid:
                    how = f"{self.actor_names.get(src, '?')} (pet): {how}"
                acts.append((e["timestamp"], pid, how))
            for e in streams["t"]:
                pid = self.by_player(e.get("targetID", -1))
                src = e.get("sourceID", -1)
                if e.get("type") != "damage" or pid not in self.players:
                    continue
                # Friendly fire, or no source at all (falling, lava): not a pull.
                if src not in self.actor_names or self.by_player(src) in self.players:
                    continue
                acts.append((e["timestamp"], pid, f"hit by {self.actor_names.get(src, '?')}"))
            if not acts:
                continue
            t, pid, how = min(acts)
            tank_t = min((a[0] for a in acts if self.is_tank(a[1])), default=None)
            self.openers[fid] = {
                "t": t,
                "pid": pid,
                "how": how,
                "tank_t": tank_t,
                "seen": max(seen_until - t, 0),
            }

    def load_parries(self) -> None:
        """Parries on the bosses, and each one's cut to the boss's swing timer.

        The API's filter can't select by hitType, so this fetches every hit on a boss. It
        selects bosses by name: `target.id` matches nothing. And no `type = "damage"`: that
        drops the parried, dodged and missed hits this is after.
        """
        bosses = set().union(*self.boss_ids.values())
        names = sorted({json.dumps(self.actor_names.get(b, "")) for b in bosses})
        # No enemies on any pull: an empty `in ()` filter would fail the whole report.
        hits = (
            fetch_events(
                self.client,
                self.code,
                "DamageDone",
                self.fight_ids,
                filt=f"target.name in ({', '.join(names)})",
            )
            if names
            else []
        )
        swings = self.events_for("DamageTaken", {MELEE}, boss_pulls=True)
        # Keyed per boss instance: on a council fight each boss has its own swing timer.
        swing_times: defaultdict[tuple[int, int, int], list[int]] = defaultdict(list)
        for e in swings:
            f = e.get("fight", -1)
            if e.get("type") != "damage":
                continue
            if f in self.fights and e.get("sourceID") in self.boss_ids[f]:
                swing_times[f, e["sourceID"], e.get("sourceInstance", 0)].append(e["timestamp"])
        parried: defaultdict[tuple[int, int, int], list[dict[str, Any]]] = defaultdict(list)
        for e in hits:
            f = e.get("fight", -1)
            if (
                e.get("hitType") == PARRY
                and f in self.fights
                and e.get("targetID") in self.boss_ids[f]
            ):
                parried[f, e["targetID"], e.get("targetInstance", 0)].append(e)

        self.boss_swings: Counter[int] = Counter()
        self.swing_periods: defaultdict[int, list[float]] = defaultdict(list)
        # One row per parry: fight, credited player, who swung (a pet or the player),
        # ability, and the extra boss swings it caused (ms cut / normal swing time).
        self.parries: list[dict[str, Any]] = []
        for key in sorted(swing_times.keys() | parried.keys()):
            fid = key[0]
            self.boss_swings[fid] += len(swing_times[key])
            evs = parried[key]
            period, cuts = haste_cuts(swing_times[key], [e["timestamp"] for e in evs])
            if period:
                self.swing_periods[fid].append(period)
            for e, cut in zip(evs, cuts, strict=True):
                self.parries.append(
                    {
                        "fight": fid,
                        "pid": self.by_player(e.get("sourceID", -1)),
                        "source": e.get("sourceID", -1),
                        "ability": self.abilities.get(e["abilityGameID"], "?"),
                        "extra": cut / period if period else None,
                    }
                )

    # ------------------------------------------------------------ sections

    def uptime(self, pid: int, cat: str, labels: str | set[str] | None = None) -> float:
        wanted = {labels} if isinstance(labels, str) else labels
        iv = [
            b
            for (p, c, lab), bs in self.bands.items()
            if p == pid and c == cat and (wanted is None or lab in wanted)
            for b in bs
        ]
        snap = self.snapshot_fights.get(pid, set())
        windows = [
            (f["startTime"], f["endTime"])
            for f in self.fights.values()
            if pid in f["friendlyPlayers"] and (not snap or f["id"] in snap)
        ]
        present = sum(e - s for s, e in windows)
        return covered(clip(iv, windows)) / present if present else 0

    def labels(self, pid: int, cat: str) -> list[str]:
        return sorted({lab for (p, c, lab) in self.bands if p == pid and c == cat})

    def elixir_td(self, pid: int, labels: set[str]) -> str:
        """Uptime for one elixir column. An elixir the snapshots leave out has no
        meaningful uptime, so it shows as "seen"."""
        measured = labels - self.unsnapped
        hidden = ", ".join(sorted(labels & self.unsnapped))
        note = f"{hidden}: seen, but the log's pull snapshots leave it out, so uptime is unknown"
        if hidden and not measured:
            return td("seen", sort=0, css="muted", title=note)
        title = ", ".join(sorted(measured))
        return pct_td(
            self.uptime(pid, "Elixir", measured) if measured else 0,
            expected=False,
            title=f"{title}. {note}" if hidden else title,
        )

    def section_overview(self) -> str:
        fights = sorted(self.fights.values(), key=lambda f: f["startTime"])
        deaths = Counter(d["fight"]["id"] for d in self.deaths)
        rows = [
            [
                td(self.label(f), sort=f["startTime"]),
                td(mmss(dur(f) / 1000), sort=dur(f)),
                count_td(deaths[f["id"]]),
                td(str(len(f["friendlyPlayers"])), sort=len(f["friendlyPlayers"])),
            ]
            for f in fights
        ]
        kills = sum(f["kill"] for f in fights)
        boss_ms = sum(dur(f) for f in fights)
        missed = sum(d["status"] == "missed" for d in self.deaths)
        headline = [
            ("Bosses killed", kills),
            ("Wipes", len(fights) - kills),
            ("Boss time", mmss(boss_ms / 1000)),
            ("Deaths on bosses", len(self.deaths)),
            ("Deaths w/o HP pot (pot ready)", missed),
        ]
        return (
            f'<section id="overview"><h2>Overview</h2>{cards(headline)}'
            + table(["Pull", "Duration", "Deaths", "Players"], rows)
            + "</section>"
        )

    def section_flow(self) -> str:
        pulls = sorted(self.fights.values(), key=lambda f: f["startTime"])
        every = sorted(self.meta.get("allFights") or pulls, key=lambda f: f["startTime"])
        boss_iv = [(f["startTime"], f["endTime"]) for f in pulls]
        other_iv = [(f["startTime"], f["endTime"]) for f in every if f["id"] not in self.fights]
        raid_ms = max(f["endTime"] for f in every) - min(f["startTime"] for f in every)
        boss_ms, trash_ms = covered(boss_iv), covered(other_iv)
        idle_ms = raid_ms - covered(boss_iv + other_iv)
        headline = [
            ("Raid time", mmss(raid_ms / 1000)),
            ("On bosses", mmss(boss_ms / 1000)),
            ("On trash", mmss(trash_ms / 1000)),
            ("Out of combat", mmss(idle_ms / 1000)),
        ]
        rows = []
        prev_end: int | None = None
        for f in pulls:
            start = f["startTime"]
            before = [g["endTime"] for g in every if g["endTime"] <= start]
            idle = start - max(before) if before else None
            since = start - prev_end if prev_end is not None else None
            prev_end = f["endTime"]
            clock = datetime.fromtimestamp((self.meta["startTime"] + start) / 1000, self.tz)
            row = [
                td(self.label(f), sort=start),
                td(f"{clock:%H:%M}", sort=start),
                td(mmss(dur(f) / 1000), sort=dur(f)),
                gap_td(since),
                gap_td(idle),
            ]
            o = self.openers.get(f["id"])
            if o is None:
                row += [td("?", css="muted"), td("nothing logged", css="muted"), none_td()]
            else:
                tank = self.is_tank(o["pid"])
                lead = o["tank_t"] - o["t"] if not tank and o["tank_t"] is not None else None
                early = not tank and (lead if lead is not None else o["seen"]) > PULL_GRACE_MS
                row += [
                    self.player_td(o["pid"]),
                    td(esc(o["how"]), css="bad small" if early else "small"),
                    lead_td(lead, tank, o["seen"]),
                ]
            rows.append(row)
        return (
            '<section id="flow"><h2>Raid flow</h2>'
            '<p class="small">Raid time runs from the first fight to the last, trash included. '
            "Out of combat = raid time not in any fight. Per pull: time since the last boss pull "
            "ended, and since the raid was last in combat (trash included). Started by = the "
            "first player to hit or debuff an enemy, or to be hit, in the pull's first "
            f"{PULL_START_MS // 1000} seconds; red when not a tank and more than "
            f"{PULL_GRACE_MS // 1000}s ahead of one, with how long the tank took to engage "
            "after. A pet's pull counts for its owner.</p>"
            + cards(headline)
            + table(
                [
                    "Pull",
                    "Pulled at",
                    "Duration",
                    "Since last boss",
                    "Out of combat before",
                    "Started by",
                    "How",
                    "Tank engaged after",
                ],
                rows,
            )
            + "</section>"
        )

    def section_gear(self) -> str:
        rows = []
        for pid in self.sorted_players(self.gear):
            missing, empty = gear_audit(self.gear[pid])
            slots = dict(zip(SLOT_NAMES, self.gear[pid], strict=False))
            row = [self.player_td(pid), self.role_td(pid)]
            for slot in ENCHANT_SLOTS:
                if slot in missing:
                    row.append(td("✘", sort=0, css="bad"))
                elif slots.get(slot, {}).get("id"):
                    row.append(td("✔", sort=1, css="good-t"))
                else:
                    row.append(td("—", sort=2, css="muted"))
            row += [
                td(str(len(missing)), sort=len(missing), css="bad" if missing else "muted"),
                td(esc(", ".join(empty) or "—"), sort=len(empty), css="bad" if empty else "muted"),
            ]
            rows.append(row)
        unseen = sorted(self.players[p]["name"] for p in self.players if p not in self.gear)
        note = f" No gear snapshot for {esc(', '.join(unseen))}." if unseen else ""
        return (
            '<section id="gear"><h2>Gear</h2>'
            '<p class="small">From each player\'s last gear snapshot of the night. ✘ = an item '
            "with no permanent enchant (not head or shoulders, which need raid reputation). "
            "— = nothing in the slot, normal for the off-hand with a two-hander. Empty slots "
            f"lists anything else left empty.{note}</p>"
            + table(["Player", "Role", *ENCHANT_SLOTS, "Missing", "Empty slots"], rows)
            + "</section>"
        )

    def section_consumables(self) -> str:
        rows, totals = [], Counter()
        for pid in self.sorted_players():
            p = self.players[pid]
            wants_agi = p["class"] in AGI_CLASSES or (p["class"], p["spec"]) in AGI_SPECS
            melee = p["class"] in MELEE_CLASSES or (p["class"], p["spec"]) in MELEE_SPECS
            kinds = Counter(c["kind"] for c in self.consumable_casts[pid])
            others = Counter(
                c["name"] for c in self.consumable_casts[pid] if c["kind"] == "Other Pot"
            )
            totals.update(kinds)
            elixirs = self.labels(pid, "Elixir")
            grouped = {g: {lab for lab in elixirs if elixir_group(lab) == g} for g in ELIXIR_GROUPS}
            other_elixirs = ", ".join(
                f"{lab} seen"
                if lab in self.unsnapped
                else f"{lab} {self.uptime(pid, 'Elixir', lab):.0%}"
                for lab in elixirs
                if elixir_group(lab) is None
            )
            minutes = self.present_ms[pid] / 60_000
            procs = self.wf_procs[pid]
            others_buffs = self.labels(pid, "Other")
            pulls = len(self.snapshot_fights[pid])
            row = [
                self.player_td(pid),
                self.role_td(pid),
                td(str(self.pulls[pid]), sort=self.pulls[pid]),
                pct_td(self.uptime(pid, "Flask"), title=", ".join(self.labels(pid, "Flask"))),
                td(esc(", ".join(self.labels(pid, "Flask")) or "—"), css="small"),
                pct_td(self.uptime(pid, "Mongoose"), expected=wants_agi),
                *[self.elixir_td(pid, labs) for labs in grouped.values()],
                td(esc(other_elixirs or "—"), css="small"),
                pct_td(self.uptime(pid, "Food")),
                pct_td(self.uptime(pid, "Other"), expected=False, title=", ".join(others_buffs)),
                pct_td(self.weapon_buffed[pid] / pulls if pulls else None),
                (
                    td(
                        f"{procs} <span class='small'>{procs / minutes:.1f}/min</span>",
                        sort=procs,
                    )
                    if procs and minutes
                    else count_td(procs, bad_if_zero=melee)
                ),
            ]
            row += [count_td(kinds[k]) for k in CAST_COLUMNS[:-1]]
            row.append(
                td(
                    str(kinds["Other Pot"]) if kinds["Other Pot"] else "·",
                    sort=kinds["Other Pot"],
                    css="" if kinds["Other Pot"] else "muted",
                    title=", ".join(f"{n} ×{c}" for n, c in others.most_common()),
                )
            )
            rows.append(row)
        headers = [
            "Player",
            "Role",
            "Pulls",
            "Flask",
            "Which",
            "Mongoose",
            *ELIXIR_GROUPS,
            "Other elixirs",
            "Food",
            "Juju/Firewater/etc",
            "Weapon buff",
            "Windfury procs",
            *CAST_COLUMNS,
        ]
        foot = [td("Raid total"), *[td("") for _ in range(len(headers) - len(CAST_COLUMNS) - 1)]]
        foot += [td(str(totals[k])) for k in CAST_COLUMNS]
        unsnapped = (
            f"This log's pull snapshots leave out {esc(', '.join(sorted(self.unsnapped)))}: "
            '"seen" means the player had it at some point but uptime is unknown, and a player '
            "without it listed may still have had it. "
            if self.unsnapped
            else ""
        )
        return (
            '<section id="consumables"><h2>Consumables</h2>'
            '<p class="small">Buff uptime is across the boss pulls each player was in, leaving out '
            f"any pull the log has no gear and buff snapshot for (logging started mid-pull). {unsnapped}"
            "Weapon buff = share of pulls starting with an oil, stone, poison or imbue on the "
            "main hand. Windfury procs = extra attacks from a shaman's Windfury Totem on boss pulls; "
            "the log has no Windfury buff to measure uptime, so more procs per minute means more "
            "time in a Windfury group. Red when a melee player got none. "
            "Potion, healthstone and rune counts cover the whole log, trash included. "
            "Hover a cell for details.</p>" + table(headers, rows, foot) + "</section>"
        )

    def debuff_columns(self) -> list[str]:
        used = {col for (_, col) in self.debuffs}
        cols = []
        for col in BOSS_DEBUFFS:
            if col in CORE_DEBUFFS or col in used:
                cols.append(col)
            if col == "Sunder Armor":
                cols.append(SUNDER_FULL)
            if col == "Expose Armor":
                cols.append(ARMOR)
        return cols

    def could_apply(self, col: str, pids: Iterable[int]) -> list[str]:
        """Names of the players in `pids` expected to keep this debuff column up."""
        wanted = DEBUFF_CLASSES.get(col, set())
        return sorted(
            p["name"]
            for p in (self.players[pid] for pid in pids if pid in self.players)
            if p["class"] in wanted or f"{p['class']} {p['role']}" in wanted
        )

    def could_apply_title(self, col: str, who: list[str]) -> str:
        if who:
            return "Expected from: " + ", ".join(who)
        wanted = DEBUFF_CLASSES.get(col)
        if not wanted:
            return "Not expected on its own: see the armor column"
        return f"No {' or '.join(sorted(wanted))} on this pull"

    def section_debuffs(self) -> str:
        cols = self.debuff_columns()
        rows = []
        fights = sorted(self.fights.values(), key=lambda f: f["startTime"])
        for f in fights:
            row = [td(self.label(f), sort=f["startTime"]), td(mmss(dur(f) / 1000), sort=dur(f))]
            for c in cols:
                who = self.could_apply(c, f["friendlyPlayers"])
                row.append(
                    pct_td(
                        covered(self.debuffs.get((f["id"], c), [])) / dur(f),
                        expected=bool(who),
                        title=self.could_apply_title(c, who),
                    )
                )
            rows.append(row)
        total = sum(dur(f) for f in fights)
        everyone = {p for f in fights for p in f["friendlyPlayers"]}
        foot = [td("All pulls (time weighted)"), td(mmss(total / 1000))]
        foot += [
            pct_td(
                sum(covered(self.debuffs.get((f["id"], c), [])) for f in fights) / total,
                expected=bool(self.could_apply(c, everyone)),
            )
            for c in cols
        ]

        cast_cols = [c for c in BOSS_DEBUFFS if any(k[1] == c for k in self.debuff_casts)]
        casters = {pid for pid, _ in self.debuff_casts}
        minutes = {pid: self.present_ms[pid] / 60_000 for pid in casters}
        cast_rows = []
        for pid in self.sorted_players(casters):
            row = [self.player_td(pid), self.role_td(pid)]
            for c in cast_cols:
                n = self.debuff_casts[pid, c]
                rate = n / minutes[pid] if minutes[pid] else 0
                rate_s = f"{rate:.1f}/min" if rate >= 0.1 else "<0.1/min"
                row.append(
                    count_td(n) if not n else td(f"{n} <span class='small'>{rate_s}</span>", sort=n)
                )
            cast_rows.append(row)
        return (
            '<section id="debuffs"><h2>Boss debuffs</h2>'
            '<p class="small">Share of each pull the boss had the debuff. With several bosses '
            "up at once, any one of them having it counts. Sunder 5x is a full stack; the armor "
            "column counts 5x Sunder or Expose, since they don't stack. A debuff is only "
            "expected (colored) on a pull with someone whose job it is: Sunder, Thunder Clap "
            "and Demo need a tank of that class, Expose only counts in the armor column, the "
            "rest need the class. Hover a cell for who that was.</p>"
            + table(["Pull", "Duration", *cols], rows, foot)
            + "<h3>Casts on boss pulls</h3>"
            + table(["Player", "Role", *cast_cols], cast_rows)
            + "</section>"
        )

    def section_totems(self) -> str:
        cols = [t for t in TOTEM_COLUMNS if any(k[1] == t for k in self.totems)]
        fights = sorted(self.fights.values(), key=lambda f: f["startTime"])
        rows = []
        for pid in self.sorted_players({p for p, _ in self.totems}):
            present = [f for f in fights if pid in f["friendlyPlayers"]]
            # Same rule as consumable uptime: a pull with no snapshot started before
            # logging did, so totems dropped before it are missing from the log.
            snap = self.snapshot_fights.get(pid, set())
            mine = [f for f in present if not snap or f["id"] in snap]
            total = sum(dur(f) for f in mine)
            row = [self.player_td(pid), self.role_td(pid)]
            for t in cols:
                iv = self.totems.get((pid, t), [])
                per_fight = {
                    f["id"]: covered(clip(iv, [(f["startTime"], f["endTime"])])) for f in mine
                }
                detail = ", ".join(
                    f"{f['name']} {per_fight[f['id']] / dur(f):.0%}"
                    if f["id"] in per_fight
                    else f"{f['name']} n/a"
                    for f in present
                )
                up = sum(per_fight.values())
                row.append(pct_td(up / total if total else None, expected=False, title=detail))
            rows.append(row)
        return (
            '<section id="totems"><h2>Totems <span class="wip" title="Work in progress: totem durations on Forever are unconfirmed">WIP</span></h2>'
            '<p class="small">Share of each shaman\'s boss-pull time a totem was down. The log '
            "has no buff for totems on the players they cover, so this comes from the shaman's "
            "casts: a totem counts from its cast (before the pull too) until it expires, another "
            "totem of the same element replaces it, Totemic Recall, or the shaman dies. Totemic "
            "Call restarts the timer on every totem still down. Totems that last 2 minutes in "
            "vanilla are taken as 5 minutes, fitted to when Windfury procs happened but not "
            "confirmed. A pull that started before logging did is left out (n/a), and this does not show "
            "who was in range, or a totem killed by the boss. Hover a cell for each pull.</p>"
            + table(["Shaman", "Role", *[t.removesuffix(" Totem") for t in cols]], rows)
            + self.grounding_tables()
            + "</section>"
        )

    def grounding_tables(self) -> str:
        """Grounding Totems per shaman and per spell eaten; nothing when none were dropped."""
        if not self.grounding:
            return ""
        by_shaman: defaultdict[int, list[dict[str, Any]]] = defaultdict(list)
        for d in self.grounding:
            by_shaman[d["pid"]].append(d)
        rows = []
        for pid in self.sorted_players(by_shaman):
            drops = by_shaman[pid]
            used = sum(bool(d["ate"]) for d in drops)
            ate = Counter(
                self.abilities.get(e["abilityGameID"], "?") for d in drops for e in d["ate"]
            )
            pulls: defaultdict[int | None, list[int]] = defaultdict(lambda: [0, 0])
            for d in drops:
                pull = pulls[d["fight"] if d["fight"] in self.fights else None]
                pull[0] += 1
                pull[1] += len(d["ate"])
            detail = ", ".join(
                f"{self.fights[f]['name'] if f is not None else 'Trash'}: {n} dropped, {k} eaten"
                for f, (n, k) in pulls.items()
            )
            rows.append(
                [
                    self.player_td(pid),
                    self.role_td(pid),
                    td(str(len(drops)), sort=len(drops), title=detail),
                    td(
                        f"{used} <span class='small'>{used / len(drops):.0%}</span>",
                        sort=used,
                    ),
                    count_td(ate.total()),
                    td(
                        esc(", ".join(f"{n} ×{c}" for n, c in ate.most_common()) or "—"),
                        css="small",
                    ),
                ]
            )
        eaten = Counter(e["abilityGameID"] for d in self.grounding for e in d["ate"])
        spells = [
            [
                td(esc(self.abilities.get(spell, "?"))),
                td(str(self.groundable[spell]), sort=self.groundable[spell]),
                td(str(n), sort=n),
                count_td(self.groundable[spell] - n),
            ]
            for spell, n in eaten.most_common()
        ]
        return (
            "<h3>Grounding Totem</h3>"
            '<p class="small">Across the whole log, trash included. A spell counts as eaten '
            "when the enemy's cast landed on the totem instead of a player. One totem can eat "
            "two if the second is cast before it dies. The second table lists only spells a "
            "totem ate at least once.</p>"
            + table(
                ["Shaman", "Role", "Dropped", "Ate a spell", "Spells eaten", "What"],
                rows,
            )
            + (table(["Spell", "Enemy casts", "Eaten", "Not eaten"], spells) if spells else "")
        )

    def section_deaths(self) -> str:
        status_html = {
            "used": '<span class="good-t">✔ potted</span>',
            "cd": '<span class="ok-t">pot on CD</span>',
            "missed": '<span class="bad-t">✘ no pot</span>',
            "wipe": '<span class="muted">wipe</span>',
        }
        rows = [
            [
                td(self.label(d["fight"]), sort=d["fight"]["startTime"]),
                td(mmss(d["at"]), sort=d["t"]),
                td(f"#{d['nth']}", sort=d["nth"]),
                self.player_td(d["pid"]),
                td(esc(d["killing_blow"])),
                td(esc(d["source"])),
                td(f"{d['window']:.1f}s", sort=d["window"], css="bad" if d["window"] < 2 else ""),
                td(f"{d['overkill']:,}", sort=d["overkill"]),
                td(status_html[d["status"]], sort=d["status"], title=d["note"]),
                td(esc(d["note"]), css="small"),
            ]
            for d in self.deaths
        ]
        per_player: defaultdict[int, Counter[str]] = defaultdict(Counter)
        for d in self.deaths:
            per_player[d["pid"]][d["status"]] += 1
        summary = [
            [
                self.player_td(pid),
                td(str(sum(c.values())), sort=sum(c.values())),
                count_td(c["used"]),
                count_td(c["cd"]),
                td(str(c["missed"]), sort=c["missed"], css="bad" if c["missed"] else "muted"),
                count_td(c["wipe"]),
            ]
            for pid, c in sorted(per_player.items(), key=lambda kv: -sum(kv[1].values()))
        ]
        killers = Counter(d["killing_blow"] for d in self.deaths)
        killer_rows = [[td(esc(k)), td(str(n), sort=n)] for k, n in killers.most_common(15)]
        return (
            '<section id="deaths"><h2>Deaths</h2>'
            '<p class="small">"#" is the order of the death in the pull, so high numbers on a '
            "wipe are the wipe itself: past the first quarter of the raid dying they're marked "
            "<i>wipe</i> and not counted against anyone. Death window is the time from first damage to "
            "death; under 2s (red) was likely a one-shot with no time to pot.</p>"
            + table(
                [
                    "Pull",
                    "Time",
                    "#",
                    "Player",
                    "Killing blow",
                    "Source",
                    "Window",
                    "Overkill",
                    "HP pot",
                    "Detail",
                ],
                rows,
            )
            + "<h3>By player</h3>"
            + table(
                ["Player", "Deaths", "Potted", "Pot on CD", "No pot (ready)", "Wipe"],
                summary,
            )
            + "<h3>Top killing blows</h3>"
            + table(["Ability", "Deaths"], killer_rows)
            + "</section>"
        )

    def section_dispels(self) -> str:
        counts: defaultdict[int, Counter[str]] = defaultdict(Counter)
        removed: Counter[tuple[str, str]] = Counter()
        for e in self.dispels:
            if e.get("type") != "dispel":
                continue
            pid = self.by_player(e.get("sourceID", -1))
            if pid not in self.players:
                continue
            spell = self.abilities.get(e["abilityGameID"], "?")
            kind = "Offensive" if e.get("isBuff") else DISPEL_KINDS.get(spell, "Other")
            counts[pid][kind] += 1
            removed[self.abilities.get(e.get("extraAbilityGameID", -1), "?"), kind] += 1
        cols = [c for c in DISPEL_COLUMNS if any(c in v for v in counts.values())]
        rows = [
            [self.player_td(pid), self.role_td(pid)]
            + [count_td(counts[pid][c]) for c in cols]
            + [td(str(sum(counts[pid].values())), sort=sum(counts[pid].values()))]
            for pid in self.sorted_players(counts)
        ]
        removed_rows = [
            [td(esc(name)), td(esc(kind)), td(str(n), sort=n)]
            for (name, kind), n in removed.most_common(20)
        ]
        windows: defaultdict[int, list[dict[str, Any]]] = defaultdict(list)
        for w in self.debuff_windows:
            windows[w["ability"]].append(w)
        speed_rows = []
        for ability, ws in sorted(windows.items(), key=lambda kv: -len(kv[1])):
            waits = [w["end"] - w["start"] for w in ws if w["dispelled"]]
            missed = len(ws) - len(waits)
            ticks = sum(w["ticks"] for w in ws)
            ticks_missed = sum(w["ticks"] for w in ws if not w["dispelled"])
            speed_rows.append(
                [
                    td(esc(self.abilities.get(ability, "?"))),
                    td(str(len(ws)), sort=len(ws)),
                    count_td(len(waits)),
                    td(str(missed), sort=missed, css="bad" if missed else "muted"),
                    secs_td(median(waits) if waits else None),
                    secs_td(max(waits, default=None)),
                    td(
                        str(ticks),
                        sort=ticks,
                        title=f"{ticks - ticks_missed} before a dispel, {ticks_missed} never dispelled",
                    ),
                ]
            )
        return (
            '<section id="dispels"><h2>Dispels</h2>'
            '<p class="small">Boss pulls only. Grouped by the spell used, so a paladin\'s Cleanse '
            "can be magic, poison or disease. Offensive = purges, Tranquilizing Shot and the like on "
            "enemies. Other = anything else, mostly anti-venoms and item self-cleanses.</p>"
            + table(["Player", "Role", *cols, "Total"], rows)
            + "<h3>What got removed</h3>"
            + table(["Debuff / buff", "Type", "Count"], removed_rows)
            + "<h3>How fast</h3>"
            '<p class="small">Every time a debuff the raid dispelled at least once went on a '
            "player during a boss pull. Wait = application to dispel. Not dispelled = it ran "
            "out, the player died with it, or it was still up when the pull ended. Ticks = its "
            "damage ticks while it was up (hover for the split).</p>"
            + table(
                [
                    "Debuff",
                    "Applied",
                    "Dispelled",
                    "Not dispelled",
                    "Median wait",
                    "Slowest",
                    "Ticks taken",
                ],
                speed_rows,
            )
            + "</section>"
        )

    def section_interrupts(self) -> str:
        counts: defaultdict[int, Counter[str]] = defaultdict(Counter)
        on_boss: Counter[int] = Counter()
        for e in self.interrupts:
            if e.get("type") != "interrupt":
                continue
            pid = self.by_player(e.get("sourceID", -1))
            if pid not in self.players:
                continue
            counts[pid][self.abilities.get(e["abilityGameID"], "?")] += 1
            on_boss[pid] += e.get("fight") in self.fights
        rows = [
            [
                self.player_td(pid),
                self.role_td(pid),
                td(str(sum(counts[pid].values())), sort=sum(counts[pid].values())),
                count_td(on_boss[pid]),
                td(
                    esc(", ".join(f"{a} ×{n}" for a, n in counts[pid].most_common())),
                    css="small",
                ),
            ]
            for pid in self.sorted_players(counts)
        ]
        kicked_rows = []
        for spell, c in sorted(self.cast_outcomes.items(), key=lambda kv: -kv[1]["interrupted"]):
            other = c["started"] - c["interrupted"] - c["completed"]
            kicked_rows.append(
                [
                    td(esc(self.abilities.get(spell, "?"))),
                    count_td(c["interrupted"]),
                    td(
                        str(c["completed"]),
                        sort=c["completed"],
                        css="bad" if c["completed"] else "muted",
                    ),
                    count_td(max(other, 0)),
                ]
            )
        return (
            '<section id="interrupts"><h2>Interrupts</h2>'
            '<p class="small">Whole log, trash included: interrupts rarely happen on bosses. '
            "Only casts that actually stopped a spell count, so an Earth Shock for damage does "
            "not.</p>"
            + table(["Player", "Role", "Interrupts", "On bosses", "With"], rows)
            + "<h3>What got interrupted</h3>"
            '<p class="small">Every cast of a spell someone kicked at least once: interrupted, '
            "completed (went off, red), or stopped another way (stunned, the caster died or "
            "moved). A kickable spell nobody kicked all night isn't listed.</p>"
            + table(["Spell", "Interrupted", "Completed", "Stopped otherwise"], kicked_rows)
            + "</section>"
        )

    def section_cc(self) -> str:
        casts: Counter[tuple[int, str]] = Counter()
        landed: Counter[tuple[int, str]] = Counter()
        on_boss: Counter[int] = Counter()
        targets: Counter[str] = Counter()
        for e in self.cc_casts:
            pid = self.by_player(e.get("sourceID", -1))
            if pid in self.players:
                casts[pid, self.abilities.get(e["abilityGameID"], "?")] += 1
        for e in self.cc_applied:
            pid = self.by_player(e.get("sourceID", -1))
            if pid not in self.players:
                continue
            landed[pid, self.abilities.get(e["abilityGameID"], "?")] += 1
            on_boss[pid] += e.get("fight") in self.fights
            targets[self.actor_names.get(e.get("targetID", -1), "?")] += 1
        spells = [c for c in CC_SPELLS if any(k[1] == c for k in casts | landed)]
        rows = []
        for pid in self.sorted_players({p for p, _ in casts | landed}):
            row = [self.player_td(pid), self.role_td(pid)]
            for c in spells:
                n, hit = casts[pid, c], landed[pid, c]
                row.append(
                    td(
                        f"{hit}<span class='small'>/{n}</span>",
                        sort=hit,
                        title=f"{hit} landed of {n} cast",
                    )
                    if n or hit
                    else count_td(0)
                )
            total = sum(landed[pid, c] for c in spells)
            row += [td(str(total), sort=total), count_td(on_boss[pid])]
            rows.append(row)
        target_rows = [[td(esc(t)), td(str(n), sort=n)] for t, n in targets.most_common(15)]
        return (
            '<section id="cc"><h2>CC</h2>'
            '<p class="small">Whole log, trash included. Each cell is landed / cast: a stun '
            "lands when it puts its debuff on the target, so casts on an immune boss or a "
            "resisted stun show as cast but not landed.</p>"
            + table(["Player", "Role", *spells, "Landed", "On bosses"], rows)
            + "<h3>Most stunned</h3>"
            + table(["Target", "Stuns"], target_rows)
            + "</section>"
        )

    def is_tank(self, pid: int) -> bool:
        return pid in self.players and self.players[pid]["role"] == "Tank"

    def section_parries(self) -> str:
        fights = sorted(self.fights.values(), key=lambda f: f["startTime"])
        by_fight: defaultdict[int, list[dict[str, Any]]] = defaultdict(list)
        for p in self.parries:
            by_fight[p["fight"]].append(p)
        pull_rows = []
        for f in fights:
            mine = by_fight[f["id"]]
            periods = self.swing_periods.get(f["id"], [])
            # None: no boss on the pull had enough clean swings to model haste.
            extra = sum(p["extra"] or 0 for p in mine) if periods else None
            others = sum(p["extra"] or 0 for p in mine if not self.is_tank(p["pid"]))
            n_tank = sum(self.is_tank(p["pid"]) for p in mine)
            swings = self.boss_swings[f["id"]]
            pull_rows.append(
                [
                    td(self.label(f), sort=f["startTime"]),
                    td(mmss(dur(f) / 1000), sort=dur(f)),
                    td(
                        " / ".join(f"{p / 1000:.1f}s" for p in periods) or "n/a",
                        sort=min(periods, default=0),
                        css="" if periods else "muted",
                    ),
                    count_td(swings),
                    count_td(n_tank),
                    count_td(len(mine) - n_tank),
                    none_td() if extra is None else td(f"{extra:.1f}", sort=f"{extra:.2f}"),
                    none_td()
                    if extra is None
                    else td(
                        f"{others:.1f}", sort=f"{others:.2f}", css="bad" if others >= 1 else ""
                    ),
                    none_td()
                    if extra is None or not swings
                    else td(f"{extra / swings:.0%}", sort=f"{extra / swings:.4f}"),
                ]
            )

        by_pid: defaultdict[int, list[dict[str, Any]]] = defaultdict(list)
        for p in self.parries:
            if p["pid"] in self.players:
                by_pid[p["pid"]].append(p)
        rows = []
        totals = [0, 0, 0.0]
        for pid in self.sorted_players(by_pid):
            mine = by_pid[pid]
            hasted = sum(1 for p in mine if p["extra"])
            extra = sum(p["extra"] or 0 for p in mine)
            what = Counter(
                p["ability"]
                if p["source"] == pid
                else f"{self.actor_names.get(p['source'], '?')} (pet)"
                for p in mine
            )
            tank = self.is_tank(pid)
            totals[0] += len(mine)
            totals[1] += hasted
            totals[2] += extra
            rows.append(
                [
                    self.player_td(pid),
                    self.role_td(pid),
                    td(str(len(mine)), sort=len(mine)),
                    count_td(hasted),
                    td(f"{extra:.1f}", sort=f"{extra:.2f}", css="" if tank or extra < 1 else "bad"),
                    td(esc(", ".join(f"{a} ×{n}" for a, n in what.most_common())), css="small"),
                ]
            )
        foot = [
            td("Raid total"),
            td(""),
            td(str(totals[0])),
            td(str(totals[1])),
            td(f"{totals[2]:.1f}"),
            td(""),
        ]
        return (
            '<section id="parries"><h2>Parries</h2>'
            '<p class="small">Attacks the boss parried on boss pulls, by who made them; a pet\'s '
            "count for its owner. Tanks stand in front, so their parries can't be avoided; anyone "
            "else parried was in front of the boss. A parry speeds up the boss's next swing: "
            "with over 60% of the swing left it loses 40% of a swing, with 20-60% left it drops "
            "to 20%. Hastened = parries that did that, and extra boss swings = the swing time they "
            "cut, in swings, from the boss's normal swing time (the median gap between its swings "
            "with no parry in between; that vanilla rule matched Forever's logs exactly). Red "
            "when a non-tank cost a whole extra swing or more. n/a when the boss swung too little "
            "to tell its swing time.</p>"
            + table(
                [
                    "Pull",
                    "Duration",
                    "Boss swing time",
                    "Boss swings",
                    "Tank parries",
                    "Other parries",
                    "Extra swings",
                    "From non-tanks",
                    "Share of swings",
                ],
                pull_rows,
            )
            + "<h3>By player</h3>"
            + table(
                ["Player", "Role", "Parried", "Hastened", "Extra boss swings", "What got parried"],
                rows,
                foot,
            )
            + "</section>"
        )

    def incomplete_banner(self) -> str:
        if not self.notes:
            return ""
        items = "".join(f"<li>{esc(n)}</li>" for n in self.notes)
        return (
            '<div class="incomplete"><b>Incomplete log.</b> Numbers below may be low or '
            f"missing pulls:<ul>{items}</ul></div>"
        )

    def render(self, now: datetime) -> str:
        m = self.meta
        date = self.started
        guild = (m.get("guild") or {}).get("name")
        zone = zone_name(m)
        subtitle = " · ".join(x for x in (guild, zone, f"{date:%a %b %d, %Y}") if x)
        url = f"https://{self.client.host}/reports/{self.code}"
        sections = [
            self.section_overview(),
            self.section_flow(),
            self.section_consumables(),
            self.section_gear(),
            self.section_debuffs(),
            self.section_totems(),
            self.section_deaths(),
            self.section_dispels(),
            self.section_interrupts(),
            self.section_cc(),
            self.section_parries(),
        ]
        nav = '<a href="../">All reports</a>' + "".join(
            f'<a href="#{s}">{label}</a>' for s, label in SECTIONS.items()
        )
        header = (
            '<a class="home-btn" href="../">← Back to home</a>'
            f"<h1>{esc(m['title'])}</h1>"
            f'<div class="small">{esc(subtitle)} · <a href="{esc(url)}">{esc(url)}</a> · '
            f"generated {now.astimezone(self.tz):%Y-%m-%d %H:%M %Z} · click a column header to sort</div>"
            + self.incomplete_banner()
        )
        return page(f"{m['title']} – {date:%Y-%m-%d}", header, "".join(sections), nav)
