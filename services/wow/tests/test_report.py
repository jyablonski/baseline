from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest
from conftest import FakeClient

import report as report_mod
from analysis import ARMOR, FOREVER_LONG, SUNDER_FULL
from report import OPEN_END, NoBossPulls, Report, fetch_events, fight_label

TZ = ZoneInfo("America/New_York")


@pytest.fixture
def report(fake_client):
    r = Report(fake_client, "ABC123", TZ)
    r.load()
    return r


def test_dungeon_fights_excluded(report):
    assert sorted(report.fights) == [1, 2]
    assert report.summary() == {
        "title": "Hyjal Tuesday",
        "zone": "Hyjal Summit",
        "date": "2025-12-06",
        "kills": 1,
        "wipes": 1,
        "pulls": 2,
        "players": 4,
        "incomplete": [],
    }


@pytest.mark.parametrize("blank", ["", "  ", None])
def test_blank_title_falls_back_to_the_zone(raid, blank):
    rep = raid["meta"]["reportData"]["report"]
    raid["listing"]["reportData"]["reports"]["data"][0]["title"] = blank
    rep["title"] = blank
    assert Report(FakeClient(raid), "ABC123", TZ).summary()["title"] == "Hyjal Summit"
    rep["zone"] = None
    assert Report(FakeClient(raid), "ABC123", TZ).summary()["title"] == "Untitled raid"


def test_no_boss_pulls_raises(raid):
    for f in raid["meta"]["reportData"]["report"]["fights"]:
        f["difficulty"] = 10
    with pytest.raises(NoBossPulls):
        Report(FakeClient(raid), "ABC123", TZ)


def test_roles_take_the_most_played_spec(report):
    assert report.players[1]["role"] == "Tank"
    assert report.players[2] == {
        "name": "Healz",
        "class": "Priest",
        "role": "Healer",
        "spec": "Holy",
    }


def test_boss_debuffs_only_on_the_boss(report):
    assert report.debuffs[1, "Sunder Armor"] == [(110_000, 350_000)]
    assert report.debuffs[1, SUNDER_FULL] == [(150_000, 350_000)]
    assert report.debuffs[2, "Expose Armor"] == [(500_000, 600_000)]
    assert report.debuffs[2, ARMOR] == [(500_000, 600_000)]
    assert report.debuff_casts == {(1, "Sunder Armor"): 2}


def test_consumable_uptime_and_counts(report):
    # Tanky was in both pulls (500s) and flasked for all of it; fed for 250s of it.
    assert report.uptime(1, "Flask") == 1
    assert report.uptime(1, "Food") == 0.5
    assert report.labels(1, "Flask") == ["Titans"]
    assert report.uptime(4, "Flask") == 0
    assert [c["kind"] for c in report.consumable_casts[3]] == ["HP Pot", "Other Pot"]
    # Windfury: procs on boss pulls only (the dungeon hit is dropped).
    assert report.wf_procs == {3: 3}
    # Elixir groups: one label or a set of them.
    assert report.uptime(1, "Elixir", {"Giants"}) == 1
    assert report.uptime(2, "Elixir", "Greater Mageblood") == 0.2
    assert report.weapon_buffed == {1: 1}
    assert {p: len(f) for p, f in report.snapshot_fights.items()} == {1: 2, 3: 1}


def test_ranked_spell_names_match_like_plain_ones(raid, report):
    rep = raid["meta"]["reportData"]["report"]
    for a in rep["masterData"]["abilities"]:
        a["name"] += " (Rank 5)"
    for a in raid["buffs"]["reportData"]["report"]["table"]["data"]["auras"]:
        a["name"] += " (Rank 2)"
    ranked = Report(FakeClient(raid), "ABC123", TZ)
    ranked.load()
    assert ranked.debuffs and ranked.wf_procs
    now = datetime(2025, 12, 7, 3, 0, tzinfo=UTC)
    assert ranked.render(now) == report.render(now)


def test_elixir_missing_from_every_snapshot_has_no_uptime(raid):
    snapshots = raid["events"]["CombatantInfo"]
    snapshots[0]["auras"] = [{"ability": 11405, "name": "Elixir of Giants"}]
    r = Report(FakeClient(raid), "ABC123", TZ)
    r.load()
    assert "Giants" not in r.unsnapped
    assert "Greater Mageblood" in r.unsnapped
    assert ">100%<" in r.elixir_td(1, {"Giants"})
    assert ">seen<" in r.elixir_td(2, {"Greater Mageblood"})
    both = r.elixir_td(1, {"Giants", "Greater Mageblood"})
    assert ">100%<" in both and "uptime is unknown" in both
    assert "snapshots leave out" in r.section_consumables()


def test_deaths_statuses(report):
    statuses = [(d["pid"], d["status"]) for d in report.deaths]
    # The dungeon death (fight 3) is dropped; the third death on a 4-player wipe is the wipe.
    assert statuses == [(3, "used"), (4, "missed"), (2, "cd"), (1, "wipe")]


def test_render_has_every_section_and_links_the_report(report):
    html = report.render(datetime(2025, 12, 7, 3, 0, tzinfo=UTC))
    for section in ("overview", "consumables", "debuffs", "deaths", "dispels", "interrupts"):
        assert f'id="{section}"' in html
    assert "https://forever.warcraftlogs.com/reports/ABC123#fight=2" in html
    assert "{code}" not in html
    assert "wipe 35%" in html
    assert "generated 2025-12-06 22:00 EST" in html
    # Pet dispel and kick are credited to the warlock.
    assert "Spell Lock ×1" in html
    assert "Offensive" in html and "Unholy Frenzy" in html
    assert '<a class="home-btn" href="../">← Back to home</a>' in html


def test_render_escapes_names(raid):
    raid["meta"]["reportData"]["report"]["masterData"]["actors"][0]["name"] = "<b>x</b>"
    r = Report(FakeClient(raid), "ABC123", TZ)
    r.load()
    html = r.render(datetime.now(UTC))
    assert "<b>x</b>" not in html and "&lt;b&gt;x&lt;/b&gt;" in html


def test_empty_report_sections_render(raid):
    for key in ("Casts", "Debuffs", "Dispels", "Interrupts", "CombatantInfo"):
        raid["events"][key] = []
    raid["deaths"]["reportData"]["report"]["table"]["data"]["entries"] = []
    raid["buffs"]["reportData"]["report"]["table"]["data"]["auras"] = []
    r = Report(FakeClient(raid), "ABC123", TZ)
    r.load()
    assert "Nothing recorded." in r.render(datetime.now(UTC))


def test_fight_label_uses_the_code_passed_in():
    kill = {"id": 4, "name": "Boss", "kill": True}
    assert 'reports/XYZ#fight=4"' in fight_label(kill, "XYZ", "h.example")
    wipe = {"id": 5, "name": "Boss", "kill": False, "fightPercentage": None}
    assert "wipe 0%" in fight_label(wipe, "XYZ", "h.example")


def test_fetch_events_follows_pages():
    pages = iter(
        [
            {"data": [{"n": 1}], "nextPageTimestamp": 500},
            {"data": [{"n": 2}], "nextPageTimestamp": None},
        ]
    )
    starts = []

    class Paged:
        def gql(self, query, variables):
            starts.append(variables["s"])
            return {"reportData": {"report": {"events": next(pages)}}}

    out = fetch_events(Paged(), "C", "Casts", span=(0, 1000))
    assert out == [{"n": 1}, {"n": 2}]
    assert starts == [0, 500]


def test_uptime_leaves_out_pulls_without_a_snapshot(report):
    # Stabby has a snapshot for pull 1 only, so pull 2 (where the log shows nothing
    # applied before it) is not counted against him.
    assert report.snapshot_fights[3] == {1}
    assert report.uptime(3, "Mongoose") == 1
    assert report.uptime(3, "Elixir", "Greater Agility") == 0.5
    # No snapshot at all (Healz): every pull counts.
    assert report.uptime(2, "Elixir", "Greater Mageblood") == 0.2


def test_consumables_columns(report):
    html = report.section_consumables()
    for head in (
        "Giants",
        "Greater Arcane",
        "Mageblood",
        "Cleric&#x27;s",
        "Phalanx/Fort",
        "Other elixirs",
        "Windfury procs",
    ):
        assert f"<th>{head}</th>" in html
    assert "Greater Agility 50%" in html
    assert "3 <span class='small'>0.4/min</span>" in html
    # Tanky is melee with no procs: a red zero.
    assert '<td data-sort="0" class="bad">0</td>' in html


def test_totems_section(raid):
    report = raid["meta"]["reportData"]["report"]
    report["masterData"]["actors"].append(
        {"id": 5, "name": "Totemz", "type": "Player", "subType": "Shaman", "petOwner": None}
    )
    report["masterData"]["abilities"] += [
        {"gameID": 25361, "name": "Strength of Earth Totem"},
        {"gameID": 10497, "name": "Mana Spring Totem"},
    ]
    for f in report["fights"]:
        f["friendlyPlayers"].append(5)
    raid["events"]["Casts"] += [
        # Strength of Earth dropped 20s before pull 1 (100s-400s): up until 380s.
        {"timestamp": 80_000, "type": "cast", "sourceID": 5, "abilityGameID": 25361},
        {"timestamp": 500_000, "type": "cast", "sourceID": 5, "abilityGameID": 10497, "fight": 2},
        # A non-shaman casting a totem spell is ignored.
        {"timestamp": 100_000, "type": "cast", "sourceID": 1, "abilityGameID": 25361, "fight": 1},
    ]
    r = Report(FakeClient(raid), "ABC123", TZ)
    r.load()
    assert r.totems == {
        (5, "Strength of Earth Totem"): [(80_000, 80_000 + FOREVER_LONG)],
        (5, "Mana Spring Totem"): [(500_000, 560_000)],
    }
    html = r.section_totems()
    assert "<th>Strength of Earth</th>" in html and "<th>Mana Spring</th>" in html
    assert '<h2>Totems <span class="wip"' in html
    assert "<th>Windfury</th>" not in html
    # SoE: 280s of 500s; Mana Spring: 60s of 500s.
    assert 'title="Rage Winterchill 93%, Anetheron 0%">56%' in html
    assert 'title="Rage Winterchill 0%, Anetheron 30%">12%' in html
    assert 'href="#totems"' in r.render(datetime.now(UTC))


def test_grounding_totem_tables(raid):
    report = raid["meta"]["reportData"]["report"]
    report["masterData"]["actors"] += [
        {"id": 5, "name": "Totemz", "type": "Player", "subType": "Shaman", "petOwner": None},
        {"id": 60, "name": "Grounding Totem", "type": "Pet", "subType": "Pet", "petOwner": 5},
    ]
    report["masterData"]["abilities"] += [
        {"gameID": 8177, "name": "Grounding Totem"},
        {"gameID": 777, "name": "Starsurge"},
    ]
    report["fights"][0]["friendlyPlayers"].append(5)
    drop = {"type": "summon", "sourceID": 5, "targetID": 60, "abilityGameID": 8177}
    raid["events"]["Summons"] = [
        {**drop, "timestamp": 110_000, "targetInstance": 1, "fight": 1},
        {**drop, "timestamp": 90_000, "targetInstance": 1, "fight": 77},
    ]
    surge = {"type": "cast", "sourceID": 50, "abilityGameID": 777, "fight": 1}
    raid["events"]["Casts"] += [
        {**surge, "timestamp": 111_000, "targetID": 60, "targetInstance": 1},
        {**surge, "timestamp": 130_000, "targetID": 1},
        {**surge, "timestamp": 150_000, "targetID": 2},
    ]
    r = Report(FakeClient(raid), "ABC123", TZ)
    r.load()
    html = r.section_totems()
    assert "<h3>Grounding Totem</h3>" in html
    assert "Trash: 1 dropped, 0 eaten" in html
    assert "Rage Winterchill: 1 dropped, 1 eaten" in html
    assert "1 <span class='small'>50%</span>" in html
    assert "Starsurge ×1" in html
    spell_row = html[html.index("<td>Starsurge</td>") :]
    # Three casts: one eaten, two not.
    assert [spell_row.index(f">{n}</td>") for n in (3, 1, 2)] == sorted(
        spell_row.index(f">{n}</td>") for n in (3, 1, 2)
    )


def test_totems_section_without_shamans(report):
    assert "Nothing recorded." in report.section_totems()


def test_interrupts_cover_trash_and_count_boss_pulls(report):
    html = report.section_interrupts()
    # Stabby: one kick on a boss pull, one on trash.
    assert "Kick ×2" in html
    assert '<td data-sort="2">2</td><td data-sort="1">1</td>' in html
    assert "Frostbolt" in html


def test_cc_landed_over_cast(report):
    html = report.section_cc()
    assert "<th>Hammer of Justice</th><th>Kidney Shot</th><th>Landed</th><th>On bosses</th>" in html
    # Tanky: 2 HoJ cast, 1 landed (on trash, via Forever's debuff ID); none on bosses.
    assert (
        '<td data-sort="1" title="1 landed of 2 cast">1<span class=\'small\'>/2</span></td>' in html
    )
    # Stabby: Kidney Shot landed on the boss.
    assert "1 landed of 1 cast" in html
    assert '<td>Ghoul</td><td data-sort="1">1</td>' in html
    assert "<td>Rage Winterchill</td>" in html
    assert 'href="#cc">CC</a>' in report.render(datetime.now(UTC))


def test_cc_without_any_casts(raid):
    raid["meta"]["reportData"]["report"]["masterData"]["abilities"] = [
        a
        for a in raid["meta"]["reportData"]["report"]["masterData"]["abilities"]
        if a["name"] not in ("Hammer of Justice", "Kidney Shot")
    ]
    r = Report(FakeClient(raid), "ABC123", TZ)
    r.load()
    assert "Nothing recorded." in r.section_cc()


def test_totems_leave_out_pulls_without_a_snapshot(raid):
    report = raid["meta"]["reportData"]["report"]
    report["masterData"]["actors"].append(
        {"id": 5, "name": "Totemz", "type": "Player", "subType": "Shaman", "petOwner": None}
    )
    report["masterData"]["abilities"].append({"gameID": 25361, "name": "Strength of Earth Totem"})
    for f in report["fights"]:
        f["friendlyPlayers"].append(5)
    raid["events"]["Casts"].append(
        {"timestamp": 500_000, "type": "cast", "sourceID": 5, "abilityGameID": 25361, "fight": 2}
    )
    # Totemz has a snapshot for pull 2 only: pull 1 started before logging did.
    raid["events"]["CombatantInfo"].append(
        {"timestamp": 500_000, "type": "combatantinfo", "sourceID": 5, "fight": 2, "gear": []}
    )
    r = Report(FakeClient(raid), "ABC123", TZ)
    r.load()
    assert 'title="Rage Winterchill n/a, Anetheron 100%">100%' in r.section_totems()


def test_totems_end_when_the_shaman_dies_on_trash(raid):
    report = raid["meta"]["reportData"]["report"]
    report["masterData"]["actors"].append(
        {"id": 5, "name": "Totemz", "type": "Player", "subType": "Shaman", "petOwner": None}
    )
    report["masterData"]["abilities"].append({"gameID": 25361, "name": "Strength of Earth Totem"})
    for f in report["fights"]:
        f["friendlyPlayers"].append(5)
    raid["events"]["Casts"].append(
        {"timestamp": 80_000, "type": "cast", "sourceID": 5, "abilityGameID": 25361}
    )
    # Died on trash just before pull 1 (100s), so the totem is gone for it.
    raid["events"]["Deaths"] = [
        {"timestamp": 90_000, "type": "death", "targetID": 5},
        {"timestamp": 95_000, "type": "death", "targetID": 1},
    ]
    r = Report(FakeClient(raid), "ABC123", TZ)
    r.load()
    assert r.totems == {(5, "Strength of Earth Totem"): [(80_000, 90_000)]}


def test_whole_log_has_no_banner(report):
    assert 'class="incomplete"' not in report.render(datetime.now(UTC))


def test_incomplete_log_banner_and_summary(raid):
    raid["meta"]["reportData"]["report"]["zone"]["encounters"] = [
        {"id": 617, "name": "Trash <Gauntlet>"},
        {"id": 618, "name": "Rage Winterchill"},
        {"id": 619, "name": "Anetheron"},
    ]
    note = "Another upload of this raid (XYZ) has 1 boss pull this one is missing: Azgalor."
    r = Report(FakeClient(raid), "ABC123", TZ, upload_notes=[note])
    r.load()
    assert r.summary()["incomplete"] == [
        "No pulls on Trash <Gauntlet>, the zone's first boss: logging may have started late, "
        "or the raid skipped them.",
        "Another upload of this raid (XYZ) has 1 boss pull this one is missing: Azgalor.",
    ]
    html = r.render(datetime.now(UTC))
    assert '<div class="incomplete"><b>Incomplete log.</b>' in html
    assert "<li>No pulls on Trash &lt;Gauntlet&gt;" in html
    assert "(XYZ) has 1 boss pull" in html


def test_parries_and_the_haste_they_cost(raid):
    report = raid["meta"]["reportData"]["report"]
    report["masterData"]["abilities"].append({"gameID": 1, "name": "Melee"})
    # Rage Winterchill (50) swings every 2s; each parry 200ms or less after a swing
    # cuts 800ms (40%) off the next one.
    swings = [*range(100_000, 110_001, 2000), 111_400, 113_400, 115_400, 116_600, 118_600]
    swings += [119_800, 121_800, 123_800]
    raid["events"]["DamageTaken"] = [
        {
            "timestamp": t,
            "type": "damage",
            "sourceID": 50,
            "targetID": 1,
            "abilityGameID": 1,
            "fight": 1,
            "hitType": 1,
        }
        for t in swings
    ]

    def hit(t, src, target=50, ability=1):
        return {
            "timestamp": t,
            "type": "damage",
            "sourceID": src,
            "targetID": target,
            "abilityGameID": ability,
            "fight": 1,
            "hitType": 8,
        }

    raid["events"]["DamageDone"] += [
        hit(110_200, 3),  # Stabby
        hit(115_500, 10),  # Locky's Felhunter
        hit(118_700, 1),  # Tanky
        hit(112_000, 3, target=51),  # on the Ghoul, not the boss: not counted
        hit(125_000, 3, ability=10610),  # parried Windfury proc after the last swing
    ]
    r = Report(FakeClient(raid), "ABC123", TZ)
    r.load()
    # A parried Windfury proc is still a proc.
    assert r.wf_procs[3] == 4
    html = r.section_parries()
    assert '<td data-sort="2000.0">2.0s</td><td data-sort="14">14</td>' in html
    # 1 tank parry, 3 others; 1.2 extra swings, 0.8 of them from non-tanks: 9% of 14.
    assert '<td data-sort="1">1</td><td data-sort="3">3</td>' in html
    assert '<td data-sort="1.20">1.2</td><td data-sort="0.80">0.8</td>' in html
    assert '<td data-sort="0.0857">9%</td>' in html
    assert "Felhunter (pet) ×1" in html
    assert "Melee ×1, Windfury Totem ×1" in html
    # Stabby: 2 parried, 1 hastened, 0.4 extra swings.
    assert '<td data-sort="2">2</td><td data-sort="1">1</td><td data-sort="0.40">0.4</td>' in html
    assert 'href="#parries">Parries</a>' in r.render(datetime.now(UTC))


def test_parries_without_enough_swings_show_na(report):
    html = report.section_parries()
    assert "n/a" in html
    assert "Nothing recorded." in html


def test_fetch_events_keeps_an_end_time_when_paging_by_fight():
    pages = iter(
        [
            {"data": [{"n": 1}], "nextPageTimestamp": 500},
            {"data": [{"n": 2}], "nextPageTimestamp": None},
        ]
    )
    sent = []

    class Paged:
        def gql(self, query, variables):
            sent.append((variables["s"], variables["e"]))
            return {"reportData": {"report": {"events": next(pages)}}}

    assert fetch_events(Paged(), "C", "Casts", fight_ids=[1]) == [{"n": 1}, {"n": 2}]
    assert sent == [(None, None), (500, OPEN_END)]


def test_raid_flow_times_and_who_started_each_pull(raid):
    report = raid["meta"]["reportData"]["report"]
    report["allFights"] = [
        {"id": 9, "encounterID": 0, "startTime": 40_000, "endTime": 70_000},  # trash
        *(
            {k: f[k] for k in ("id", "encounterID", "startTime", "endTime")}
            for f in report["fights"]
        ),
    ]
    raid["events"]["DamageTaken"] = [
        # Pull 1: Stabby hits the boss at 100.5s, Tanky gets hit 2s later.
        {"timestamp": 102_500, "type": "damage", "sourceID": 50, "targetID": 1, "abilityGameID": 1},
        # Pull 2: Tanky is hit first.
        {"timestamp": 500_100, "type": "damage", "sourceID": 50, "targetID": 1, "abilityGameID": 1},
    ]
    raid["events"]["DamageDone"].append(
        {"timestamp": 100_500, "type": "damage", "sourceID": 3, "targetID": 50, "abilityGameID": 1}
    )
    r = Report(FakeClient(raid), "ABC123", TZ)
    r.load()
    html = r.section_flow()
    # 40s to 800s, 8:20 on bosses, 0:30 trash + 1:30 dungeon, the rest idle.
    for card in (
        "12:40</b>Raid time",
        "8:20</b>On bosses",
        "1:20</b>On trash",
        "3:00</b>Out of combat",
    ):
        assert card in html
    # Pull 1: 30s out of combat after the trash; Stabby opened 2s before the tank.
    assert '<td data-sort="30000">0:30</td>' in html
    assert (
        '<td class="bad small">Melee on Rage Winterchill</td><td data-sort="2000">2.0s</td>' in html
    )
    # Pull 2: 100s after pull 1 ended, opened by the tank.
    assert '<td data-sort="100000">1:40</td>' in html
    assert '<td class="small">hit by Rage Winterchill</td>' in html
    assert 'href="#flow">Raid flow</a>' in r.render(datetime.now(UTC))


def test_raid_flow_without_an_opener_or_a_tank(raid):
    raid["events"]["DamageDone"].append(
        {"timestamp": 500_200, "type": "debuff"}  # not an attack: ignored
    )
    raid["events"]["Debuffs"].append(
        {
            "timestamp": 500_300,
            "type": "applydebuff",
            "sourceID": 10,
            "targetID": 50,
            "abilityGameID": 7386,
            "fight": 2,
        }
    )
    r = Report(FakeClient(raid), "ABC123", TZ)
    r.load()
    html = r.section_flow()
    # Pull 1's start has nothing logged; pull 2 was opened by Locky's pet with no tank in 5s.
    assert '<td class="muted">nothing logged</td>' in html
    assert "Felhunter (pet): Sunder Armor on Rage Winterchill" in html
    # Nothing from a tank in the 4.7s of the window after the pet's opener.
    assert '<td data-sort="4700" class="bad">over 4.7s</td>' in html


def test_raid_flow_only_trusts_events_up_to_a_capped_stream(raid, monkeypatch):
    monkeypatch.setattr(report_mod, "PULL_EVENTS", 2)
    raid["events"]["DamageDone"] += [
        # Stabby opens pull 2; the capped stream stops 0.5s later.
        {"timestamp": 500_100, "type": "damage", "sourceID": 3, "targetID": 50, "abilityGameID": 1},
        {"timestamp": 500_600, "type": "damage", "sourceID": 3, "targetID": 50, "abilityGameID": 1},
        {"timestamp": 503_000, "type": "damage", "sourceID": 1, "targetID": 50, "abilityGameID": 1},
    ]
    r = Report(FakeClient(raid), "ABC123", TZ)
    r.load()
    html = r.section_flow()
    # The tank may be past the cap: unknown for 0.5s, within the grace, so not red.
    assert (
        '<td class="small">Melee on Rage Winterchill</td><td data-sort="500">over 0.5s</td>' in html
    )


def test_environment_damage_does_not_start_a_pull(raid):
    raid["events"]["DamageTaken"] = [
        {"timestamp": 500_050, "type": "damage", "sourceID": -1, "targetID": 3, "abilityGameID": 3},
        {"timestamp": 500_100, "type": "damage", "sourceID": 50, "targetID": 1, "abilityGameID": 1},
    ]
    r = Report(FakeClient(raid), "ABC123", TZ)
    r.load()
    assert r.openers[2]["pid"] == 1


def test_parries_without_any_enemies_skip_the_request(raid):
    for f in raid["meta"]["reportData"]["report"]["fights"]:
        f["enemyNPCs"] = []
    client = FakeClient(raid)
    r = Report(client, "ABC123", TZ)
    r.load()
    assert r.parries == []
    assert not any("target.name" in (v.get("x") or "") for _, v in client.calls)


def test_gear_section(raid):
    gear = [{"id": 1, "permanentEnchant": 5} for _ in range(19)]
    gear[1] = {"id": 1}
    gear[16] = {"id": 0}
    gear[11] = {"id": 0}
    raid["events"]["CombatantInfo"].append(
        {"timestamp": 600_000, "type": "combatantinfo", "sourceID": 1, "fight": 2, "gear": gear}
    )
    r = Report(FakeClient(raid), "ABC123", TZ)
    r.load()
    html = r.section_gear()
    # Tanky's later snapshot wins: neck unenchanted, no off-hand, a ring missing.
    tanky = html[html.index(">Tanky<") :]
    assert tanky.startswith(
        '>Tanky</span></td><td data-sort="0">Tank</td><td data-sort="0" class="bad">✘</td>'
    )
    assert '<td data-sort="2" class="muted">—</td><td data-sort="1" class="bad">1</td>' in tanky
    assert '<td data-sort="1" class="bad">Ring 2</td>' in tanky
    assert "No gear snapshot for Healz, Locky." in html
    assert 'href="#gear">Gear</a>' in r.render(datetime.now(UTC))


def test_debuffs_only_expected_from_whose_job_it_is(report):
    html = report.section_debuffs()
    assert 'title="Expected from: Tanky"' in html
    assert 'title="Expected from: Locky"' in html
    assert 'title="Not expected on its own: see the armor column">—</td>' in html
    # No druid: Faerie Fire is never red.
    assert 'title="No Druid on this pull">—</td>' in html


def test_sunder_not_expected_from_a_dps_warrior(raid):
    details = raid["players"]["reportData"]["report"]["playerDetails"]["data"]["playerDetails"]
    details["dps"] += details.pop("tanks")
    r = Report(FakeClient(raid), "ABC123", TZ)
    r.load()
    html = r.section_debuffs()
    # Pull 2 has no Sunder; with no warrior tank that's not a miss.
    assert 'title="No Warrior Tank on this pull">—</td>' in html


def test_dispel_speed(raid):
    raid["events"]["Debuffs"] += [
        {
            "timestamp": 195_000,
            "type": "applydebuff",
            "targetID": 1,
            "abilityGameID": 99,
            "fight": 1,
        },
        {
            "timestamp": 200_000,
            "type": "removedebuff",
            "targetID": 1,
            "abilityGameID": 99,
            "fight": 1,
        },
        {
            "timestamp": 300_000,
            "type": "applydebuff",
            "targetID": 3,
            "abilityGameID": 99,
            "fight": 1,
        },
        # On a pet: left out.
        {
            "timestamp": 300_000,
            "type": "applydebuff",
            "targetID": 10,
            "abilityGameID": 99,
            "fight": 1,
        },
    ]
    raid["events"]["DamageTaken"] = [
        {"timestamp": 197_000, "type": "damage", "targetID": 1, "abilityGameID": 99, "tick": True},
        {"timestamp": 350_000, "type": "damage", "targetID": 3, "abilityGameID": 99, "tick": True},
    ]
    r = Report(FakeClient(raid), "ABC123", TZ)
    r.load()
    html = r.section_dispels()
    assert (
        '<td>Frostbolt</td><td data-sort="2">2</td><td data-sort="1">1</td>'
        '<td data-sort="1" class="bad">1</td><td data-sort="5000">5.0s</td>'
        '<td data-sort="5000">5.0s</td>'
        '<td data-sort="2" title="1 before a dispel, 1 never dispelled">2</td>'
    ) in html


def test_kicked_spells_count_casts_that_went_off(raid):
    raid["events"]["Casts"] += [
        {"timestamp": 215_000, "type": "begincast", "sourceID": 50, "abilityGameID": 99},
        {"timestamp": 218_000, "type": "cast", "sourceID": 50, "abilityGameID": 99},
        {"timestamp": 219_000, "type": "begincast", "sourceID": 50, "abilityGameID": 99},
    ]
    r = Report(FakeClient(raid), "ABC123", TZ)
    r.load()
    html = r.section_interrupts()
    # Frostbolt: 3 kicks, 1 completed (red), and the 3 kicks without a begincast seen
    # leave nothing stopped otherwise.
    assert (
        '<td>Frostbolt</td><td data-sort="3">3</td><td data-sort="1" class="bad">1</td>'
    ) in html
