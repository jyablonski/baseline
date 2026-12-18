"""Pure analysis: what counts as a consumable or boss debuff, and the interval and
death logic. No network here, so every rule is unit-testable.

Matching is by spell name where possible, since Forever adds custom consumables with
new IDs (Flask of Natural Aggression, Major Frenzy Potion, ...). Edit the tables below
to track more.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

Event = dict[str, Any]
Fight = dict[str, Any]
Interval = tuple[int, int]

DUNGEON = 10  # fight difficulty: Forever logs dungeon runs (UBRS etc.) as encounters too

# Potions share a 2 minute cooldown, so a death right after a mana pot couldn't be saved by one.
POTION_CD_MS = 120_000

# Boss debuffs: column name -> aura/cast names. Core ones are always shown, the rest only
# when someone in the raid applied them.
BOSS_DEBUFFS = {
    "Sunder Armor": ("Sunder Armor",),
    "Expose Armor": ("Expose Armor",),
    "Thunder Clap": ("Thunder Clap",),
    "Curse of the Elements": ("Curse of the Elements",),
    "Faerie Fire": ("Faerie Fire", "Faerie Fire (Feral)"),
    "Demoralizing": ("Demoralizing Shout", "Demoralizing Roar"),
    "Curse of Recklessness": ("Curse of Recklessness",),
    "Curse of Shadow": ("Curse of Shadow",),
    "Judgement of Wisdom": ("Judgement of Wisdom",),
    "Judgement of Light": ("Judgement of Light",),
    "Judgement of the Crusader": ("Judgement of the Crusader",),
    "Hunter's Mark": ("Hunter's Mark",),
    "Winter's Chill": ("Winter's Chill",),
    "Fire Vulnerability": ("Fire Vulnerability",),
}
CORE_DEBUFFS = (
    "Sunder Armor",
    "Expose Armor",
    "Thunder Clap",
    "Curse of the Elements",
    "Faerie Fire",
)
DEBUFF_BY_AURA = {a: col for col, names in BOSS_DEBUFFS.items() for a in names}
SUNDER_FULL = "Sunder 5x"
ARMOR = "Armor (5x Sunder or Expose)"

# Vanilla consumables whose buff isn't named after the item. Anything named "Flask of ..."
# or "... Elixir ..." is picked up by name, which covers Forever's custom ones.
FLASKS = {
    17626: "Titans",
    17627: "Distilled Wisdom",
    17628: "Supreme Power",
    17629: "Chromatic Resistance",
}
ELIXIRS = {
    11405: "Giants",
    11334: "Greater Agility",
    7844: "Firepower",
    26276: "Greater Firepower",
    11474: "Shadow Power",
    21920: "Frost Power",
    24363: "Mageblood",
    11396: "Greater Intellect",
    11348: "Superior Defense",
    3593: "Fortitude",
}
FOODS = {
    18194: "Nightfin Soup",
    22730: "Runn Tum Tuber",
    25661: "Dirge's Kickin' Chimaerok Chops",
    18192: "Grilled Squid",
}
OTHER_BUFFS = {
    "Winterfall Firewater",
    "Juju Power",
    "Juju Might",
    "Rumsey Rum Black Label",
    "Gordok Green Grog",
    "Spirit of Zanza",
    "Swiftness of Zanza",
    "Sheen of Zanza",
    "Strike of the Scorpok",
    "Spiritual Domination",
    "Infallible Mind",
    "Rage of Ages",
}

# Greater protection potions are cast as "<School> Protection", which clashes with the
# priest buff, so match them by ID.
PROTECTION_POTIONS = {17543, 17544, 17545, 17546, 17548, 17549}
OTHER_POTIONS = {"Mighty Rage", "Free Action", "Living Action", "Invulnerability"}
CAST_COLUMNS = ("HP Pot", "Healthstone", "Mana Pot", "Rune", "Other Pot")
# Specs that want Mongoose; it shows as missing (red) only for these.
AGI_SPECS = {
    ("Shaman", "Enhancement"),
    ("Druid", "Feral"),
    ("Druid", "Guardian"),
    ("Paladin", "Retribution"),
}
AGI_CLASSES = {"Warrior", "Rogue", "Hunter"}
# Windfury Totem. Forever's combat log has no aura for it on the melee it buffs, only the
# extra-attack hits, which carry the totem's buff spell ID and name. So it is measured as
# procs per player, not uptime. Expected (red when zero) only for melee.
WINDFURY = "Windfury Totem"
MELEE_CLASSES = {"Warrior", "Rogue"}
MELEE_SPECS = AGI_SPECS

# Crowd control the report counts, by name: Forever gives some of these new spell IDs
# (its Bash and Hammer of Justice debuffs). Add a name here to track it.
CC_SPELLS = ("Hammer of Justice", "Concussion Blow", "Bash", "Kidney Shot", "Cheap Shot")

DISPEL_KINDS = {
    "Dispel Magic": "Magic",
    "Remove Curse": "Curse",
    "Remove Lesser Curse": "Curse",
    "Cure Disease": "Disease",
    "Abolish Disease": "Disease",
    "Cure Poison": "Poison",
    "Abolish Poison": "Poison",
    "Cleanse": "Cleanse",
    "Purify": "Cleanse",
    "Devour Magic": "Magic",
}
DISPEL_COLUMNS = (
    "Magic",
    "Curse",
    "Disease",
    "Poison",
    "Cleanse",
    "Offensive",
    "Other",
)


def mmss(seconds: float) -> str:
    return f"{int(seconds // 60)}:{int(seconds % 60):02d}"


def dur(fight: Fight) -> int:
    return fight["endTime"] - fight["startTime"]


def boss_fights(fights: Iterable[Fight]) -> list[Fight]:
    """Boss pulls only: drops non-encounters and dungeon runs logged as encounters."""
    return [f for f in fights if f.get("encounterID") and f.get("difficulty") != DUNGEON]


def id_filter(ids: Iterable[int]) -> str:
    return f"ability.id in ({','.join(map(str, sorted(ids)))})"


def short_name(name: str) -> str:
    return re.sub(r"^(Flask|Elixir) of (the )?|\s*Elixir$", "", name)


def classify_buff(gid: int, name: str) -> tuple[str, str] | None:
    """(category, label) for a consumable buff, or None."""
    if gid in FLASKS or name.startswith("Flask of"):
        return "Flask", FLASKS.get(gid) or short_name(name)
    if name == "Elixir of the Mongoose":
        return "Mongoose", "Mongoose"
    if gid in ELIXIRS or "Elixir" in name:
        return "Elixir", ELIXIRS.get(gid) or short_name(name)
    if name == "Well Fed" or gid in FOODS:
        return "Food", FOODS.get(gid, "Well Fed")
    if name in OTHER_BUFFS:
        return "Other", name
    return None


# Elixirs with their own column in the consumables table, matched on the label from
# classify_buff (so Forever's "Greater Mageblood" lands with vanilla Mageblood). Any other
# elixir goes to "Other elixirs".
ELIXIR_GROUPS = {
    "Giants": ("Giants",),
    "Greater Arcane": ("Greater Arcane",),
    "Mageblood": ("Mageblood",),
    "Cleric's": ("Cleric",),
    "Phalanx/Fort": ("Phalanx", "Fortitude"),
}


def zone_name(report: Mapping[str, Any]) -> str:
    """A report's zone, or "" when WCL has none (trash-only or unknown zone)."""
    return (report.get("zone") or {}).get("name") or ""


def zone_bosses(report: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The zone's encounters in raid order, or [] when WCL lists none."""
    return (report.get("zone") or {}).get("encounters") or []


def elixir_group(label: str) -> str | None:
    return next((g for g, keys in ELIXIR_GROUPS.items() if any(k in label for k in keys)), None)


def clip(intervals: Iterable[Interval], windows: Iterable[Interval]) -> list[Interval]:
    """The parts of `intervals` that fall inside any of `windows`."""
    windows = list(windows)
    return [
        (max(s, ws), min(e, we)) for s, e in intervals for ws, we in windows if s < we and e > ws
    ]


def classify_cast(gid: int, name: str) -> str | None:
    if "Healthstone" in name:
        return "Healthstone"
    if "Healing Potion" in name:
        return "HP Pot"
    if name == "Restore Mana":
        return "Mana Pot"
    if name in ("Dark Rune", "Demonic Rune"):
        return "Rune"
    if (
        gid in PROTECTION_POTIONS
        or name in OTHER_POTIONS
        or name == "Restore Energy"
        # \b keeps "Satchel of Potions" out.
        or re.search(r"\bPotion\b", name)
    ):
        return "Other Pot"
    return None


def on_potion_cd(cast: Event) -> bool:
    # Thistle Tea ("Restore Energy") sits with the potions in the report but has its own cooldown.
    return cast["kind"] in ("HP Pot", "Mana Pot") or (
        cast["kind"] == "Other Pot" and cast["name"] != "Restore Energy"
    )


def covered(intervals: Iterable[Interval]) -> int:
    """Total time covered by possibly overlapping (start, end) intervals."""
    total, end = 0, None
    for s, e in sorted(intervals):
        if end is None or s > end:
            total += e - s
            end = e
        elif e > end:
            total += e - end
            end = e
    return total


def debuff_intervals(
    events: Iterable[Event],
    fights: Mapping[int, Fight],
    boss_ids: Mapping[int, set[int]],
    ability_names: Mapping[int, str],
) -> dict[tuple[int, str], list[Interval]]:
    """(fight id, column) -> intervals where any boss had the debuff.

    Sunder also gets a 5-stack column, and Sunder 5x or Expose a combined armor column,
    since the two don't stack. Several bosses at once (council fights) are unioned, so
    one boss holding the debuff counts as up.
    """
    stacks: dict[tuple, int] = {}
    starts: dict[tuple, int] = {}
    out: defaultdict[tuple, list[Interval]] = defaultdict(list)

    def set_stack(key: tuple, t: int, new: int) -> None:
        old = stacks.get(key, 0)
        for level, need in (("any", 1), ("full", 5)):
            if old < need <= new:
                starts[key, level] = t
            elif new < need <= old:
                out[key[0], key[1], level].append((starts.pop((key, level)), t))
        stacks[key] = new

    for e in sorted(events, key=lambda e: e["timestamp"]):
        col = DEBUFF_BY_AURA.get(ability_names.get(e["abilityGameID"], ""))
        fight = fights.get(e.get("fight", -1))
        if not col or not fight or e.get("targetID") not in boss_ids[fight["id"]]:
            continue
        key = (fight["id"], col, e["targetID"], e.get("targetInstance", 0))
        typ, t = e["type"], e["timestamp"]
        new = {
            "applydebuff": e.get("stack", 1),
            "applydebuffstack": e.get("stack", 1),
            "removedebuffstack": e.get("stack", 1),
            "refreshdebuff": max(stacks.get(key, 0), 1),
            "removedebuff": 0,
        }.get(typ)
        if new is None:
            continue
        if key not in stacks and typ != "applydebuff":
            # First sight is a refresh/remove, so it was up from the pull.
            prev = {"applydebuffstack": new - 1, "removedebuffstack": new + 1}.get(typ, 1)
            set_stack(key, fight["startTime"], prev)
        set_stack(key, t, new)

    for (key, level), s in starts.items():
        out[key[0], key[1], level].append((s, fights[key[0]]["endTime"]))

    result: dict[tuple[int, str], list[Interval]] = {}
    for (fid, col, level), iv in out.items():
        if level == "any":
            result[fid, col] = iv
        elif col == "Sunder Armor":
            result[fid, SUNDER_FULL] = iv
    for fid in fights:
        armor = result.get((fid, SUNDER_FULL), []) + result.get((fid, "Expose Armor"), [])
        if armor:
            result[fid, ARMOR] = armor
    return result


# Totems a shaman drops: element and duration. Forever's combat log has no aura for any
# totem buff on the players it covers, only the shaman's cast, so a totem counts as down
# from its cast until it expires, another totem of the same element replaces it, Totemic
# Recall, or the shaman dies. Every totem is listed so a replacement is seen; only
# TOTEM_COLUMNS get a column in the report.
#
# Durations: vanilla's 2 minute totems last longer on Forever. Fitted against Windfury
# procs (which prove the totem was up) in two December 2026 raids: with Totemic Call
# refreshing, 4 minutes or more explains every proc and 3 minutes leaves a quarter
# unexplained. FOREVER_LONG (5 minutes) is an assumption inside that range. Shorter
# totems keep vanilla's duration, unverified.
FOREVER_LONG = 300_000
TOTEMS = {
    "Strength of Earth Totem": ("Earth", FOREVER_LONG),
    "Stoneskin Totem": ("Earth", FOREVER_LONG),
    "Tremor Totem": ("Earth", FOREVER_LONG),
    "Earthbind Totem": ("Earth", 45_000),
    "Stoneclaw Totem": ("Earth", 15_000),
    "Windfury Totem": ("Air", FOREVER_LONG),
    "Grace of Air Totem": ("Air", FOREVER_LONG),
    "Tranquil Air Totem": ("Air", FOREVER_LONG),
    "Nature Resistance Totem": ("Air", FOREVER_LONG),
    "Grounding Totem": ("Air", 45_000),
    "Windwall Totem": ("Air", FOREVER_LONG),
    "Mana Spring Totem": ("Water", 60_000),
    "Healing Stream Totem": ("Water", 60_000),
    "Mana Tide Totem": ("Water", 12_000),
    "Poison Cleansing Totem": ("Water", FOREVER_LONG),
    "Disease Cleansing Totem": ("Water", FOREVER_LONG),
    "Fire Resistance Totem": ("Water", FOREVER_LONG),
    "Searing Totem": ("Fire", 55_000),
    "Magma Totem": ("Fire", 20_000),
    "Fire Nova Totem": ("Fire", 5_000),
    "Flametongue Totem": ("Fire", FOREVER_LONG),
    "Frost Resistance Totem": ("Fire", FOREVER_LONG),
}
TOTEM_COLUMNS = (
    "Strength of Earth Totem",
    "Grace of Air Totem",
    "Windfury Totem",
    "Mana Spring Totem",
    "Tranquil Air Totem",
)
TOTEM_RECALL = "Totemic Recall"
# Forever-only. Its casts summon one unit of their own, but Windfury procs show it keeps a
# shaman's active totems up: measured from the last Windfury cast alone, a third of procs
# came long after a 2 minute totem would have expired; measured from the last cast or
# Totemic Call, almost none did. So it restarts the timer on every totem still down.
TOTEM_CALL = "Totemic Call"


def _close_totem(
    out: defaultdict[tuple[int, str], list[Interval]],
    pid: int,
    active: dict[str, list],
    element: str,
    at: int,
) -> None:
    totem, start, expires = active.pop(element)
    out[pid, totem].append((start, min(at, expires)))


def totem_intervals(
    casts: Iterable[Event],
    names: Mapping[int, str],
    deaths: Mapping[int, list[int]],
) -> dict[tuple[int, str], list[Interval]]:
    """(shaman, totem) -> intervals it was down. `casts` are the shamans' totem, Totemic
    Recall and Totemic Call casts; `deaths` the death timestamps per player."""
    out: defaultdict[tuple[int, str], list[Interval]] = defaultdict(list)
    by_shaman: defaultdict[int, list[tuple[int, str]]] = defaultdict(list)
    for e in casts:
        if e.get("type", "cast") == "cast":
            by_shaman[e["sourceID"]].append((e["timestamp"], names.get(e["abilityGameID"], "")))
    for pid, mine in by_shaman.items():
        steps = sorted(mine + [(t, "death") for t in deaths.get(pid, [])])
        # element -> [totem, dropped at, expires at]
        active: dict[str, list] = {}
        for t, what in steps:
            for element in [el for el, a in active.items() if a[2] <= t]:
                _close_totem(out, pid, active, element, t)
            if what in TOTEMS:
                element, duration = TOTEMS[what]
                if element in active:
                    _close_totem(out, pid, active, element, t)
                active[element] = [what, t, t + duration]
            elif what in (TOTEM_RECALL, "death"):
                for element in list(active):
                    _close_totem(out, pid, active, element, t)
            elif what == TOTEM_CALL:
                for a in active.values():
                    a[2] = t + TOTEMS[a[0]][1]
        for element in list(active):
            _close_totem(out, pid, active, element, active[element][2])
    return {k: sorted(v) for k, v in out.items()}


def death_rows(
    deaths: Iterable[Event],
    casts_by_player: Mapping[int, list[Event]],
    fights: Mapping[int, Fight],
) -> list[dict[str, Any]]:
    """One row per player death, with whether they used an HP pot or healthstone first."""
    rows = []
    dead_so_far: Counter[int] = Counter()
    for d in sorted(deaths, key=lambda d: d["timestamp"]):
        fight = fights[d["fight"]]
        pid, t = d["id"], d["timestamp"]
        dead_so_far[fight["id"]] += 1
        mine = [c for c in casts_by_player.get(pid, []) if c["timestamp"] <= t]
        saves = [
            c
            for c in mine
            if c["kind"] in ("HP Pot", "Healthstone") and c.get("fight") == fight["id"]
        ]
        last_pot = max(
            (c for c in mine if on_potion_cd(c)),
            key=lambda c: c["timestamp"],
            default=None,
        )
        if not fight["kill"] and dead_so_far[fight["id"]] > max(
            2, len(fight["friendlyPlayers"]) // 4
        ):
            # Past the first quarter of the raid dying, a wipe is usually already called.
            status, note = "wipe", "died during the wipe"
        elif saves:
            s = saves[-1]
            status = "used"
            note = f"{s['name']} {mmss((t - s['timestamp']) / 1000)} before death"
        elif last_pot and t - last_pot["timestamp"] < POTION_CD_MS:
            status = "cd"
            note = f"potion on CD ({last_pot['name']} {mmss((t - last_pot['timestamp']) / 1000)} before)"
        else:
            status = "missed"
            note = "no HP pot / healthstone, potion was ready"
        sources = d.get("damage", {}).get("sources") or [{}]
        rows.append(
            {
                "fight": fight,
                "pid": pid,
                "t": t,
                "at": (t - fight["startTime"]) / 1000,
                "nth": dead_so_far[fight["id"]],
                "killing_blow": (d.get("killingBlow") or {}).get("name", "Unknown"),
                "source": sources[0].get("name", "?"),
                "window": d.get("deathWindow", 0) / 1000,
                "overkill": d.get("overkill", 0),
                "status": status,
                "note": note,
            }
        )
    return rows


# A log that ends this soon after a wipe probably stopped mid-raid (logger quit or crashed).
END_GRACE_MS = 10_000


def incomplete_notes(
    pulls: list[Fight],
    log_ms: int,
    zone_bosses: Sequence[Mapping[str, Any]],
    snapshots: Mapping[int, int],
) -> list[str]:
    """Why a log looks incomplete, from its boss pulls alone; empty when it looks whole.

    `pulls` are the boss pulls; `log_ms` the log's length; `zone_bosses` the zone's
    encounters in raid order; `snapshots` the gear/buff snapshot count per pull.
    """
    if not pulls:
        return []
    pulls = sorted(pulls, key=lambda f: f["startTime"])
    notes = []
    first, last = pulls[0], pulls[-1]
    # Every player gets a snapshot when a pull starts, so a pull missing most of them
    # began before logging did.
    # A log with no snapshots on any pull was recorded without advanced combat logging,
    # unless it only has the one pull.
    has_snapshots = any(snapshots.values()) or len(pulls) == 1
    if has_snapshots and 2 * snapshots.get(first["id"], 0) < len(first["friendlyPlayers"]):
        notes.append(
            f"Logging started partway into the first boss pull ({first['name']}), so "
            "buffs and totems from before it are missing."
        )
    pulled = {f["encounterID"] for f in pulls}
    order = [b["id"] for b in zone_bosses]
    first_pulled = next((i for i, b in enumerate(order) if b in pulled), 0)
    if first_pulled:
        skipped = ", ".join(b["name"] for b in zone_bosses[:first_pulled])
        notes.append(
            f"No pulls on {skipped}, the zone's first boss{'es' if first_pulled > 1 else ''}: "
            "logging may have started late, or the raid skipped them."
        )
    if not last["kill"] and log_ms - last["endTime"] < END_GRACE_MS:
        notes.append(
            f"The log ends {(log_ms - last['endTime']) / 1000:.0f}s after a wipe on "
            f"{last['name']}: the logger may have stopped mid-raid."
        )
    return notes
