"""Pure analysis: what counts as a consumable or boss debuff, and the interval and
death logic. No network here, so every rule is unit-testable.

Matching is by spell name where possible, since Forever adds custom consumables with
new IDs (Flask of Natural Aggression, Major Frenzy Potion, ...). Edit the tables below
to track more.
"""

from __future__ import annotations

import re
from bisect import bisect_right
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from itertools import pairwise
from statistics import median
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
# Who is expected to keep each debuff column up: a class, or "<class> Tank" for that
# class only when tanking. A column is only expected (red when low) on a pull with one
# of them in the raid. Sunder, Thunder Clap and Demo are a tank's job: a lone DPS warrior
# isn't expected to keep 5 Sunders up. Expose only counts through the armor column,
# since a raid with a warrior tank sunders instead.
DEBUFF_CLASSES: dict[str, set[str]] = {
    "Sunder Armor": {"Warrior Tank"},
    SUNDER_FULL: {"Warrior Tank"},
    "Expose Armor": set(),
    ARMOR: {"Warrior Tank", "Rogue"},
    "Thunder Clap": {"Warrior Tank"},
    "Curse of the Elements": {"Warlock"},
    "Faerie Fire": {"Druid"},
    "Demoralizing": {"Warrior Tank", "Druid Tank"},
    "Curse of Recklessness": {"Warlock"},
    "Curse of Shadow": {"Warlock"},
    "Judgement of Wisdom": {"Paladin"},
    "Judgement of Light": {"Paladin"},
    "Judgement of the Crusader": {"Paladin"},
    "Hunter's Mark": {"Hunter"},
    "Winter's Chill": {"Mage"},
    "Fire Vulnerability": {"Mage"},
}

# Vanilla consumables whose buff isn't named after the item. Anything named "Flask of ..."
# or "... Elixir ..." is picked up by name, which covers Forever's custom ones.
FLASKS = {
    17626: "Titans",
    17627: "Distilled Wisdom",
    17628: "Supreme Power",
    17629: "Chromatic Resistance",
    # Forever's Hyjal flasks. Only Aggression has been seen in a log; Natural Accuracy,
    # Precision and Swiftness are picked up by their "Flask of ..." name until their
    # IDs are known.
    1293741: "Natural Aggression",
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


def spell_name(name: str) -> str:
    """The name without the "(Rank 5)" Warcraft Logs adds to some spells: everything here
    matches on plain names, and which ranks get the suffix has changed before."""
    return re.sub(r"\s*\(Rank \d+\)$", "", name)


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


# Eats spells instead of buffing anyone, so it is measured by what it ate, not uptime.
GROUNDING = "Grounding Totem"


def grounding_drops(summons: Iterable[Event], casts: Iterable[Event]) -> list[dict[str, Any]]:
    """Each Grounding Totem dropped, with the enemy casts it ate. A redirected spell is
    logged as cast at the totem itself; one totem can eat a second before it dies.
    `casts` may include casts at other targets, which are ignored."""

    def unit(e: Event) -> tuple:
        return e.get("fight"), e.get("targetID"), e.get("targetInstance", 0)

    drops: list[dict[str, Any]] = []
    for e in sorted(summons, key=lambda e: e["timestamp"]):
        if e.get("type") == "summon":
            drops.append(
                {
                    "pid": e["sourceID"],
                    "fight": e.get("fight"),
                    "t": e["timestamp"],
                    "unit": unit(e),
                    "ate": [],
                }
            )
    for e in casts:
        if e.get("type") != "cast":
            continue
        # Instance numbers can repeat, so take the latest totem dropped before the cast.
        mine = [d for d in drops if d["unit"] == unit(e) and d["t"] <= e["timestamp"]]
        if mine:
            mine[-1]["ate"].append(e)
    return drops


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
                "killing_blow": spell_name((d.get("killingBlow") or {}).get("name", "Unknown")),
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


MELEE = 1  # ability ID of a white melee swing
PARRY = 8  # hitType of a parried damage event

# Parry haste: a boss that parries speeds up its next swing. With more than 60% of the
# swing left it loses 40% of a swing; with 20-60% left it drops to 20% left; under 20%
# left nothing changes. So: time left -> max(left - 40%, 20%) when over 20%. This is vanilla's rule, and it matched Forever exactly on the
# December 2026 raids: the gap to the next swing after a lone parry was what it predicts
# at every point of the swing.
HASTE_CUT = 0.4
HASTE_FLOOR = 0.2
# Fewer parry-free swing gaps than this on a pull and its normal swing time is a guess.
MIN_CLEAN_GAPS = 5


def haste_cuts(swings: Sequence[int], parries: Sequence[int]) -> tuple[float | None, list[float]]:
    """One boss on one pull: its normal swing time (median gap between swings with no
    parry in it) and the ms each parry took off its swing timer, in the order given.
    No swing time, and no cuts, when it has too few clean gaps to tell.

    A parry counts against the swing timer since the boss's last swing, so one where the
    boss had stopped swinging (moving, casting) past its normal time does nothing. Parries
    after the last swing of the pull are left out: no later swing shows the boss was
    still swinging.
    """
    swings = sorted(swings)
    cuts = [0.0] * len(parries)
    hit = sorted(parries)
    clean = [b - a for a, b in pairwise(swings) if bisect_right(hit, a) == bisect_right(hit, b - 1)]
    if len(clean) < MIN_CLEAN_GAPS:
        return None, cuts
    period = median(clean)
    due: dict[int, float] = {}
    for i in sorted(range(len(parries)), key=parries.__getitem__):
        t = parries[i]
        k = bisect_right(swings, t) - 1
        if k < 0 or k >= len(swings) - 1:
            continue
        next_due = due.get(k, swings[k] + period)
        if next_due - t <= HASTE_FLOOR * period:
            continue
        new = max(next_due - HASTE_CUT * period, t + HASTE_FLOOR * period)
        cuts[i] = next_due - new
        due[k] = new
    return period, cuts


# Gear slots in the order of a CombatantInfo snapshot's gear array.
SLOT_NAMES = (
    "Head",
    "Neck",
    "Shoulder",
    "Shirt",
    "Chest",
    "Waist",
    "Legs",
    "Feet",
    "Wrist",
    "Hands",
    "Ring 1",
    "Ring 2",
    "Trinket 1",
    "Trinket 2",
    "Back",
    "Main hand",
    "Off hand",
    "Ranged",
    "Tabard",
)
# Slots that should carry a permanent enchant. Forever has neck enchants, and enchants
# for held-in-off-hand items too, so any off-hand counts. Not head or shoulders: those
# need raid reputation. Legs take an arcanum or an armor kit.
ENCHANT_SLOTS = ("Neck", "Chest", "Legs", "Feet", "Wrist", "Hands", "Back", "Main hand", "Off hand")
# Slots that should never be empty: the off-hand is empty with a two-hander.
FILLED_SLOTS = tuple(s for s in SLOT_NAMES if s not in ("Shirt", "Off hand", "Tabard"))


def gear_audit(gear: Sequence[Mapping[str, Any]]) -> tuple[list[str], list[str]]:
    """(slots with an item and no permanent enchant, empty slots) from one snapshot."""
    by_slot = dict(zip(SLOT_NAMES, gear, strict=False))
    empty = [s for s in FILLED_SLOTS if not by_slot.get(s, {}).get("id")]
    missing = [
        s
        for s in ENCHANT_SLOTS
        if by_slot.get(s, {}).get("id") and not by_slot[s].get("permanentEnchant")
    ]
    return missing, empty


# A dispel and the debuff's removal are logged at the same moment; allow for jitter.
DISPEL_MATCH_MS = 100


def debuff_windows(
    debuffs: Iterable[Event],
    dispels: Iterable[Event],
    ticks: Iterable[Event],
    fights: Mapping[int, Fight],
) -> list[dict[str, Any]]:
    """Each application of a debuff on a player during a boss pull: ability, target,
    start, end, whether a dispel removed it, and the damage ticks it did meanwhile.

    One still up when the pull ends closes there, not dispelled. A removal with no
    application before it (applied before the pull) is skipped.
    """
    dispelled_at: defaultdict[tuple[int, int], list[int]] = defaultdict(list)
    for e in dispels:
        if e.get("type") == "dispel" and not e.get("isBuff"):
            dispelled_at[e.get("targetID", -1), e.get("extraAbilityGameID", -1)].append(
                e["timestamp"]
            )
    tick_at: defaultdict[tuple[int, int], list[int]] = defaultdict(list)
    for e in ticks:
        if e.get("tick"):
            tick_at[e.get("targetID", -1), e["abilityGameID"]].append(e["timestamp"])
    for times in tick_at.values():
        times.sort()

    def window(key: tuple, start: int, end: int, removed: bool) -> dict[str, Any]:
        _, target, _, ability = key
        dispelled = removed and any(
            abs(t - end) <= DISPEL_MATCH_MS for t in dispelled_at.get((target, ability), [])
        )
        times = tick_at.get((target, ability), [])
        n_ticks = bisect_right(times, end) - bisect_right(times, start)
        return {
            "ability": ability,
            "target": target,
            "start": start,
            "end": end,
            "dispelled": dispelled,
            "ticks": n_ticks,
        }

    out = []
    # Keyed per pull too: a debuff still up when the boss dies is removed after the
    # pull, outside these events, and must not run on into the next pull.
    open_: dict[tuple[int, int, int, int], int] = {}
    for e in sorted(debuffs, key=lambda e: e["timestamp"]):
        fight = fights.get(e.get("fight", -1))
        if not fight:
            continue
        key = (
            fight["id"],
            e.get("targetID", -1),
            e.get("targetInstance", 0),
            e["abilityGameID"],
        )
        if e["type"] == "applydebuff" and key not in open_:
            open_[key] = e["timestamp"]
        elif e["type"] == "removedebuff" and key in open_:
            out.append(window(key, open_.pop(key), e["timestamp"], removed=True))
    for key, start in open_.items():
        out.append(window(key, start, fights[key[0]]["endTime"], removed=False))
    return out


def cast_outcomes(casts: Iterable[Event], interrupts: Iterable[Event]) -> dict[int, Counter[str]]:
    """Per enemy spell: casts "started", "completed" and "interrupted".

    A begincast starts a cast and its cast event completes it; a cast with no begincast
    (instant, or a channel starting) is started and completed at once. A channel is
    interrupted after its cast event, so an interrupt right after one takes the
    completion back. Started minus the other two were stopped some other way: a stun,
    the caster dying or moving.
    """
    out: defaultdict[int, Counter[str]] = defaultdict(Counter)
    last: dict[tuple[int, int, int], str] = {}
    events = [(e["timestamp"], 0, e) for e in casts] + [(e["timestamp"], 1, e) for e in interrupts]
    for _, is_kick, e in sorted(events, key=lambda x: (x[0], x[1])):
        if is_kick:
            if e.get("type") != "interrupt":
                continue
            spell = e.get("extraAbilityGameID", -1)
            key = (e.get("targetID", -1), e.get("targetInstance", 0), spell)
            out[spell]["interrupted"] += 1
            if last.pop(key, None) == "cast":
                out[spell]["completed"] -= 1
            continue
        spell = e["abilityGameID"]
        key = (e.get("sourceID", -1), e.get("sourceInstance", 0), spell)
        if e["type"] == "begincast":
            out[spell]["started"] += 1
            last[key] = "begin"
        elif e["type"] == "cast":
            if last.get(key) != "begin":
                out[spell]["started"] += 1
            out[spell]["completed"] += 1
            last[key] = "cast"
    return dict(out)
