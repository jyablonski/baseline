import pytest

from analysis import (
    ARMOR,
    END_GRACE_MS,
    FOREVER_LONG,
    POTION_CD_MS,
    SUNDER_FULL,
    boss_fights,
    cast_outcomes,
    classify_buff,
    classify_cast,
    clip,
    covered,
    death_rows,
    debuff_intervals,
    debuff_windows,
    elixir_group,
    gear_audit,
    grounding_drops,
    haste_cuts,
    id_filter,
    incomplete_notes,
    mmss,
    on_potion_cd,
    short_name,
    totem_intervals,
)

NAMES = {7386: "Sunder Armor", 11198: "Expose Armor", 99: "Frostbolt"}


def fight(fid=1, start=0, end=100_000, kill=True, players=4):
    return {
        "id": fid,
        "startTime": start,
        "endTime": end,
        "kill": kill,
        "friendlyPlayers": list(range(players)),
    }


def ev(t, typ, aid=7386, target=50, fid=1, **kw):
    return {
        "timestamp": t,
        "type": typ,
        "abilityGameID": aid,
        "targetID": target,
        "fight": fid,
        **kw,
    }


class TestCovered:
    def test_empty(self):
        assert covered([]) == 0

    def test_disjoint_overlapping_nested_and_touching(self):
        assert covered([(0, 10), (20, 30)]) == 20
        assert covered([(0, 10), (5, 15)]) == 15
        assert covered([(0, 100), (10, 20)]) == 100
        assert covered([(10, 20), (0, 10)]) == 20

    def test_unsorted_input(self):
        assert covered([(50, 60), (0, 10), (5, 55)]) == 60


class TestDebuffIntervals:
    def run(self, events, fights=None, bosses=None):
        fights = fights or {1: fight()}
        return debuff_intervals(events, fights, bosses or {1: {50}}, NAMES)

    def test_stacks_track_any_and_full(self):
        events = [ev(10_000, "applydebuff")]
        events += [ev(10_000 + 1_000 * n, "applydebuffstack", stack=n + 1) for n in range(1, 5)]
        events += [
            ev(40_000, "removedebuffstack", stack=4),
            ev(50_000, "applydebuffstack", stack=5),
        ]
        events += [ev(90_000, "removedebuff")]
        out = self.run(events)
        assert out[1, "Sunder Armor"] == [(10_000, 90_000)]
        assert out[1, SUNDER_FULL] == [(14_000, 40_000), (50_000, 90_000)]
        assert out[1, ARMOR] == out[1, SUNDER_FULL]

    def test_first_event_not_apply_means_up_from_pull(self):
        out = self.run(
            [ev(30_000, "refreshdebuff", fid=1), ev(60_000, "removedebuff")],
            fights={1: fight(start=5_000)},
        )
        assert out[1, "Sunder Armor"] == [(5_000, 60_000)]

    def test_first_event_stack_drop_means_full_stack_from_pull(self):
        out = self.run([ev(30_000, "removedebuffstack", stack=4)])
        assert out[1, SUNDER_FULL] == [(0, 30_000)]
        # Never removed, so it runs to the end of the pull.
        assert out[1, "Sunder Armor"] == [(0, 100_000)]

    def test_first_event_stack_up_starts_one_lower(self):
        out = self.run([ev(30_000, "applydebuffstack", stack=5)])
        assert out[1, SUNDER_FULL] == [(30_000, 100_000)]
        assert out[1, "Sunder Armor"] == [(0, 100_000)]

    def test_armor_combines_full_sunder_and_expose(self):
        events = [ev(10_000, "applydebuff", aid=11198), ev(20_000, "removedebuff", aid=11198)]
        events += [ev(15_000, "applydebuff", stack=5), ev(30_000, "removedebuff")]
        out = self.run(events)
        assert covered(out[1, ARMOR]) == 20_000

    def test_non_boss_targets_and_other_abilities_ignored(self):
        events = [ev(10_000, "applydebuff", target=51), ev(10_000, "applydebuff", aid=99)]
        events += [ev(10_000, "applydebuff", fid=7), {**ev(1, "applydebuff"), "type": "damage"}]
        assert self.run(events) == {}

    def test_council_bosses_each_tracked(self):
        events = [ev(0, "applydebuff", target=50), ev(50_000, "removedebuff", target=50)]
        events += [ev(40_000, "applydebuff", target=52), ev(80_000, "removedebuff", target=52)]
        out = self.run(events, bosses={1: {50, 52}})
        assert covered(out[1, "Sunder Armor"]) == 80_000


class TestClassify:
    @pytest.mark.parametrize(
        ("gid", "name", "expected"),
        [
            (17626, "Flask of the Titans", ("Flask", "Titans")),
            (1293741, "Natural Aggression", ("Flask", "Natural Aggression")),
            (1_400_001, "Flask of Natural Accuracy", ("Flask", "Natural Accuracy")),
            (1_400_004, "Flask of Natural Precision", ("Flask", "Natural Precision")),
            (1_400_005, "Flask of Natural Swiftness", ("Flask", "Natural Swiftness")),
            (17538, "Elixir of the Mongoose", ("Mongoose", "Mongoose")),
            (11405, "Elixir of the Giants", ("Elixir", "Giants")),
            (1_400_002, "Elixir of the Sages", ("Elixir", "Sages")),
            (1_400_003, "Major Troll's Blood Elixir", ("Elixir", "Major Troll's Blood")),
            (24799, "Well Fed", ("Food", "Well Fed")),
            (18194, "Mana Regeneration", ("Food", "Nightfin Soup")),
            (16323, "Juju Power", ("Other", "Juju Power")),
            (10938, "Power Word: Fortitude", None),
        ],
    )
    def test_classify_buff(self, gid, name, expected):
        assert classify_buff(gid, name) == expected

    @pytest.mark.parametrize(
        ("gid", "name", "expected"),
        [
            (11732, "Major Healthstone", "Healthstone"),
            (17534, "Healing Potion", "HP Pot"),
            (1_400_010, "Major Healing Potion", "HP Pot"),
            (17531, "Restore Mana", "Mana Pot"),
            (27869, "Dark Rune", "Rune"),
            (16666, "Demonic Rune", "Rune"),
            (17543, "Fire Protection", "Other Pot"),
            (10951, "Fire Protection", None),
            (17528, "Mighty Rage", "Other Pot"),
            (7676, "Restore Energy", "Other Pot"),
            (1_400_011, "Major Frenzy Potion", "Other Pot"),
            (1_400_012, "Satchel of Potions", None),
            (133, "Fireball", None),
        ],
    )
    def test_classify_cast(self, gid, name, expected):
        assert classify_cast(gid, name) == expected

    def test_short_name(self):
        assert short_name("Flask of Supreme Power") == "Supreme Power"
        assert short_name("Elixir of the Sages") == "Sages"
        assert short_name("Arcane Elixir") == "Arcane"

    def test_on_potion_cd_excludes_thistle_tea(self):
        assert on_potion_cd({"kind": "Mana Pot", "name": "Restore Mana"})
        assert on_potion_cd({"kind": "Other Pot", "name": "Mighty Rage"})
        assert not on_potion_cd({"kind": "Other Pot", "name": "Restore Energy"})
        assert not on_potion_cd({"kind": "Healthstone", "name": "Major Healthstone"})


def test_boss_fights_drops_dungeons_and_trash():
    fights = [
        {"id": 1, "encounterID": 618, "difficulty": 3},
        {"id": 2, "encounterID": 9001, "difficulty": 10},
        {"id": 3, "encounterID": 0, "difficulty": 3},
        {"id": 4, "encounterID": 619, "difficulty": None},
    ]
    assert [f["id"] for f in boss_fights(fights)] == [1, 4]


def test_small_helpers():
    assert mmss(125.9) == "2:05"
    assert id_filter({30, 4}) == "ability.id in (4,30)"


class TestDeathRows:
    def cast(self, t, kind, name, fid=1):
        return {"timestamp": t, "kind": kind, "name": name, "fight": fid}

    def death(self, pid, t, fid=1, **kw):
        return {"id": pid, "timestamp": t, "fight": fid, **kw}

    def statuses(self, deaths, casts, fights):
        return [(r["pid"], r["status"]) for r in death_rows(deaths, casts, fights)]

    def test_potted_from_healthstone_this_pull(self):
        rows = death_rows(
            [self.death(1, 50_000)],
            {1: [self.cast(40_000, "Healthstone", "Major Healthstone")]},
            {1: fight()},
        )
        assert rows[0]["status"] == "used"
        assert rows[0]["note"] == "Major Healthstone 0:10 before death"

    def test_pot_on_cd_from_mana_pot_inside_window(self):
        casts = {1: [self.cast(50_000, "Mana Pot", "Restore Mana")]}
        rows = death_rows(
            [self.death(1, 50_000 + POTION_CD_MS - 1)], casts, {1: fight(end=500_000)}
        )
        assert rows[0]["status"] == "cd"
        assert "Restore Mana 1:59 before" in rows[0]["note"]

    def test_missed_once_cooldown_is_over(self):
        casts = {1: [self.cast(0, "Mana Pot", "Restore Mana")]}
        rows = death_rows([self.death(1, POTION_CD_MS)], casts, {1: fight(end=500_000)})
        assert rows[0]["status"] == "missed"

    def test_hp_pot_in_an_earlier_pull_is_not_a_save(self):
        casts = {1: [self.cast(10_000, "HP Pot", "Healing Potion", fid=0)]}
        rows = death_rows([self.death(1, 50_000)], casts, {1: fight()})
        # Not a save on this pull, but it still put potions on cooldown.
        assert rows[0]["status"] == "cd"

    def test_thistle_tea_does_not_trigger_potion_cooldown(self):
        casts = {1: [self.cast(40_000, "Other Pot", "Restore Energy")]}
        assert self.statuses([self.death(1, 50_000)], casts, {1: fight()}) == [(1, "missed")]

    def test_casts_after_death_ignored(self):
        casts = {1: [self.cast(60_000, "HP Pot", "Healing Potion")]}
        assert self.statuses([self.death(1, 50_000)], casts, {1: fight()}) == [(1, "missed")]

    def test_wipe_after_first_quarter_of_raid_died(self):
        f = fight(kill=False, players=20)  # threshold max(2, 20 // 4) = 5
        deaths = [self.death(pid, 10_000 * pid) for pid in range(1, 8)]
        statuses = [s for _, s in self.statuses(deaths, {}, {1: f})]
        assert statuses == ["missed"] * 5 + ["wipe"] * 2

    def test_small_raid_floor_of_two(self):
        f = fight(kill=False, players=4)
        deaths = [self.death(pid, 10_000 * pid) for pid in range(1, 4)]
        assert [s for _, s in self.statuses(deaths, {}, {1: f})] == ["missed", "missed", "wipe"]

    def test_kill_never_marks_wipe(self):
        deaths = [self.death(pid, 10_000 * pid) for pid in range(1, 4)]
        assert all(s == "missed" for _, s in self.statuses(deaths, {}, {1: fight(players=4)}))

    def test_row_details_and_defaults(self):
        d = self.death(
            1,
            30_000,
            killingBlow={"name": "Melee"},
            damage={"sources": [{"name": "Boss"}]},
            deathWindow=1500,
            overkill=99,
        )
        row = death_rows([d, self.death(2, 40_000)], {}, {1: fight(start=10_000)})
        assert row[0] | {"fight": None} == {
            "fight": None,
            "pid": 1,
            "t": 30_000,
            "at": 20.0,
            "nth": 1,
            "killing_blow": "Melee",
            "source": "Boss",
            "window": 1.5,
            "overkill": 99,
            "status": "missed",
            "note": "no HP pot / healthstone, potion was ready",
        }
        assert (row[1]["killing_blow"], row[1]["source"], row[1]["nth"]) == ("Unknown", "?", 2)

    def test_cast_between_fights_has_no_fight(self):
        pot = {"timestamp": 5_000, "kind": "HP Pot", "name": "Major Healing Potion"}
        row = death_rows([self.death(1, 30_000)], {1: [pot]}, {1: fight(start=10_000)})
        # Not a save on this pull, but it still put potions on cooldown.
        assert row[0]["status"] == "cd"


def test_clip_keeps_only_the_parts_inside_windows():
    assert clip([(0, 100), (150, 160)], [(50, 80), (90, 155)]) == [(50, 80), (90, 100), (150, 155)]
    assert clip([(0, 10)], []) == []


@pytest.mark.parametrize(
    ("label", "group"),
    [
        ("Giants", "Giants"),
        ("Greater Arcane", "Greater Arcane"),
        ("Mageblood", "Mageblood"),
        ("Greater Mageblood", "Mageblood"),
        ("Greater Cleric's", "Cleric's"),
        ("Phalanx", "Phalanx/Fort"),
        ("Fortitude", "Phalanx/Fort"),
        ("Greater Agility", None),
        ("Arcane", None),
    ],
)
def test_elixir_group(label, group):
    assert elixir_group(label) == group


class TestGroundingDrops:
    def drop(self, t, instance=1, **kw):
        return {"type": "summon", "timestamp": t, "sourceID": 7, "targetID": 60, "fight": 1} | {
            "targetInstance": instance,
            **kw,
        }

    def cast(self, t, instance=1, **kw):
        return {"type": "cast", "timestamp": t, "targetID": 60, "fight": 1, "abilityGameID": 9} | {
            "targetInstance": instance,
            **kw,
        }

    def ate(self, summons, casts):
        return [[e["timestamp"] for e in d["ate"]] for d in grounding_drops(summons, casts)]

    def test_matches_each_cast_to_its_totem(self):
        summons = [self.drop(200, 2), self.drop(100, 1), self.drop(300, 3)]
        casts = [self.cast(110, 1), self.cast(120, 1), self.cast(210, 2)]
        assert self.ate(summons, casts) == [[110, 120], [210], []]

    def test_reused_instance_goes_to_the_latest_drop(self):
        assert self.ate([self.drop(100), self.drop(200)], [self.cast(210)]) == [[], [210]]

    def test_ignores_other_targets_unfinished_casts_and_other_fights(self):
        casts = [
            self.cast(110, targetID=1),
            self.cast(110, type="begincast"),
            self.cast(110, fight=2),
            self.cast(90),
        ]
        assert self.ate([self.drop(100)], casts) == [[]]


class TestTotemIntervals:
    NAMES = {
        25361: "Strength of Earth Totem",
        8143: "Tremor Totem",
        25587: "Windfury Totem",
        10627: "Grace of Air Totem",
        10497: "Mana Spring Totem",
        36936: "Totemic Recall",
        437009: "Totemic Call",
        133: "Fireball",
    }
    L = FOREVER_LONG  # Strength of Earth, Windfury, Grace of Air, Tremor
    MS = 60_000  # Mana Spring

    def cast(self, t, aid, pid=7, typ="cast"):
        return {"timestamp": t, "abilityGameID": aid, "sourceID": pid, "type": typ}

    def run(self, casts, deaths=None):
        return totem_intervals(casts, self.NAMES, deaths or {})

    def test_full_duration(self):
        assert self.run([self.cast(0, 25361), self.cast(0, 10497)]) == {
            (7, "Strength of Earth Totem"): [(0, self.L)],
            (7, "Mana Spring Totem"): [(0, self.MS)],
        }

    def test_same_element_replaces_other_elements_do_not(self):
        out = self.run([self.cast(0, 25587), self.cast(10_000, 25361), self.cast(30_000, 10627)])
        assert out[7, "Windfury Totem"] == [(0, 30_000)]
        assert out[7, "Strength of Earth Totem"] == [(10_000, 10_000 + self.L)]
        assert out[7, "Grace of Air Totem"] == [(30_000, 30_000 + self.L)]

    def test_recast_and_earth_swap(self):
        out = self.run([self.cast(0, 25361), self.cast(50_000, 8143), self.cast(60_000, 25361)])
        assert out[7, "Strength of Earth Totem"] == [(0, 50_000), (60_000, 60_000 + self.L)]
        assert out[7, "Tremor Totem"] == [(50_000, 60_000)]

    def test_expires_before_a_later_cast(self):
        out = self.run([self.cast(0, 10497), self.cast(self.MS + 5_000, 10497)])
        assert out[7, "Mana Spring Totem"] == [(0, self.MS), (self.MS + 5_000, 2 * self.MS + 5_000)]

    def test_recall_and_death_end_totems(self):
        out = self.run(
            [self.cast(0, 25361), self.cast(20_000, 36936), self.cast(30_000, 10497)],
            {7: [5_000, 40_000]},
        )
        # Totems die with the shaman.
        assert out[7, "Strength of Earth Totem"] == [(0, 5_000)]
        assert out[7, "Mana Spring Totem"] == [(30_000, 40_000)]

    def test_recall_ends_totems(self):
        out = self.run([self.cast(0, 25361), self.cast(20_000, 36936)])
        assert out[7, "Strength of Earth Totem"] == [(0, 20_000)]

    def test_per_shaman_and_non_totems_ignored(self):
        out = self.run(
            [
                self.cast(0, 25361),
                self.cast(10_000, 25361, pid=8),
                self.cast(5_000, 133),
                self.cast(1, 25361, typ="begincast"),
            ]
        )
        assert out == {
            (7, "Strength of Earth Totem"): [(0, self.L)],
            (8, "Strength of Earth Totem"): [(10_000, 10_000 + self.L)],
        }

    def test_totemic_call_restarts_active_totems(self):
        calls = [self.cast(0, 25361), self.cast(30_000, 10497), self.cast(100_000, 437009)]
        out = self.run([*calls, self.cast(100_000 + self.L - 1, 437009)])
        # SoE refreshed at 100s, and again just before that refresh ran out.
        assert out[7, "Strength of Earth Totem"] == [(0, 100_000 + self.L - 1 + self.L)]
        # Mana Spring had expired before the first call, so nothing restarts it.
        assert out[7, "Mana Spring Totem"] == [(30_000, 30_000 + self.MS)]

    def test_totemic_call_with_nothing_down(self):
        assert self.run([self.cast(0, 437009)]) == {}


class TestIncompleteNotes:
    BOSSES = [{"id": 1, "name": "First"}, {"id": 2, "name": "Second"}, {"id": 3, "name": "Third"}]

    def pull(self, fid, enc, start, kill=True, players=4):
        return {
            "id": fid,
            "encounterID": enc,
            "name": f"Boss {enc}",
            "kill": kill,
            "startTime": start,
            "endTime": start + 60_000,
            "friendlyPlayers": list(range(players)),
        }

    def test_whole_log(self):
        pulls = [self.pull(2, 2, 200_000), self.pull(1, 1, 0)]
        assert incomplete_notes(pulls, 500_000, self.BOSSES, {1: 4, 2: 4}) == []
        assert incomplete_notes([], 0, self.BOSSES, {}) == []

    def test_started_mid_pull(self):
        notes = incomplete_notes([self.pull(1, 1, 0)], 500_000, self.BOSSES, {1: 1})
        assert notes == [
            "Logging started partway into the first boss pull (Boss 1), so buffs and totems "
            "from before it are missing."
        ]
        # Half the raid snapshotted is enough.
        assert incomplete_notes([self.pull(1, 1, 0)], 500_000, self.BOSSES, {1: 2}) == []

    def test_missing_early_bosses(self):
        one = incomplete_notes([self.pull(1, 2, 0)], 500_000, self.BOSSES, {1: 4})
        two = incomplete_notes([self.pull(1, 3, 0)], 500_000, self.BOSSES, {1: 4})
        assert one == [
            "No pulls on First, the zone's first boss: logging may have started late, or the raid skipped them."
        ]
        assert two == [
            "No pulls on First, Second, the zone's first bosses: logging may have started late, or the raid skipped them."
        ]
        # A zone WCL lists no bosses for can't be checked.
        assert incomplete_notes([self.pull(1, 3, 0)], 500_000, [], {1: 4}) == []

    def test_ended_mid_pull(self):
        wipe = self.pull(1, 1, 0, kill=False)
        assert incomplete_notes([wipe], 60_000 + 3_000, self.BOSSES, {1: 4}) == [
            "The log ends 3s after a wipe on Boss 1: the logger may have stopped mid-raid."
        ]
        assert incomplete_notes([wipe], 60_000 + END_GRACE_MS, self.BOSSES, {1: 4}) == []
        killed = self.pull(1, 1, 0)
        assert incomplete_notes([killed], 60_000, self.BOSSES, {1: 4}) == []

    def test_no_snapshots_anywhere_is_not_mid_pull(self):
        pulls = [self.pull(1, 1, 0), self.pull(2, 2, 200_000)]
        # Recorded without advanced combat logging: no snapshots at all.
        assert incomplete_notes(pulls, 500_000, self.BOSSES, {}) == []
        # A single pull with none still started mid-pull.
        assert len(incomplete_notes(pulls[:1], 500_000, self.BOSSES, {})) == 1


# A boss swinging every 2s from t=0, with one gap left open for the parries under test.
def swings_with_gap(gap_start: int, gap_len: int) -> list[int]:
    before = list(range(0, gap_start + 1, 2000))
    return before + [gap_start + gap_len + 2000 * i for i in range(4)]


@pytest.mark.parametrize(
    ("parry_at", "cut"),
    [
        (200, 800.0),  # 90% of the swing left: loses 40% of a swing
        (1000, 600.0),  # 50% left: drops to 20% left
        (1700, 0.0),  # 15% left: no change
    ],
)
def test_haste_cuts_follow_the_vanilla_rule(parry_at, cut):
    swings = swings_with_gap(10_000, 2000 - cut)
    period, cuts = haste_cuts(swings, [10_000 + parry_at])
    assert period == 2000
    assert cuts == [cut]


def test_haste_cuts_compound_within_one_swing():
    # First parry: due 12000 -> 11200. Second at 10600 has 600 of 2000 left (30%): to 400.
    period, cuts = haste_cuts(swings_with_gap(10_000, 1000), [10_600, 10_100])
    assert period == 2000
    assert cuts == [200.0, 800.0]


def test_haste_cuts_ignore_parries_while_the_boss_was_not_swinging():
    # 6s without a swing (boss casting): a parry 3s in is past its normal swing time.
    _, cuts = haste_cuts(swings_with_gap(10_000, 6000), [13_000])
    assert cuts == [0.0]


def test_haste_cuts_need_a_later_swing_and_enough_clean_gaps():
    swings = list(range(0, 12_001, 2000))
    _, cuts = haste_cuts(swings, [12_500])
    assert cuts == [0.0]
    assert haste_cuts([0, 2000, 4000], [1000]) == (None, [0.0])


def test_gear_audit_flags_unenchanted_and_empty_slots():
    gear = [{"id": 1, "permanentEnchant": 5} for _ in range(19)]
    gear[0] = {"id": 1}  # head: never expected
    gear[1] = {"id": 1}  # neck: expected
    gear[6] = {"id": 1}  # legs: expected
    gear[10] = {"id": 0}  # a ring slot left empty
    gear[16] = {"id": 0}  # no off-hand: a two-hander, fine
    gear[3] = gear[18] = {"id": 0}  # shirt and tabard don't matter
    assert gear_audit(gear) == (["Neck", "Legs"], ["Ring 1"])


def test_gear_audit_counts_an_unenchanted_off_hand():
    gear = [{"id": 1, "permanentEnchant": 5} for _ in range(19)]
    gear[16] = {"id": 7}
    assert gear_audit(gear) == (["Off hand"], [])


class TestDebuffWindows:
    FIGHTS = {1: fight(1, 0, 100_000)}

    @staticmethod
    def ev(t, typ, target=1, ability=99):
        return {
            "timestamp": t,
            "type": typ,
            "targetID": target,
            "abilityGameID": ability,
            "fight": 1,
        }

    def test_dispelled_expired_and_still_up(self):
        debuffs = [
            self.ev(1000, "applydebuff"),
            self.ev(4000, "removedebuff"),  # dispelled 3s in
            self.ev(10_000, "applydebuff", target=2),
            self.ev(20_000, "removedebuff", target=2),  # ran out
            self.ev(90_000, "applydebuff", target=3),  # up at the end of the pull
            self.ev(5000, "removedebuff", target=4),  # applied before the pull: skipped
            {**self.ev(2000, "applydebuff"), "fight": 9},  # not a boss pull
        ]
        dispels = [
            {"timestamp": 4050, "type": "dispel", "targetID": 1, "extraAbilityGameID": 99},
            # An offensive dispel of the same spell on someone else doesn't count.
            {
                "timestamp": 20_000,
                "type": "dispel",
                "targetID": 2,
                "extraAbilityGameID": 99,
                "isBuff": True,
            },
        ]
        ticks = [
            {"timestamp": t, "targetID": 1, "abilityGameID": 99, "tick": True} for t in (2000, 3000)
        ] + [
            {"timestamp": 1000, "targetID": 1, "abilityGameID": 99},  # the initial hit
            {"timestamp": 15_000, "targetID": 2, "abilityGameID": 99, "tick": True},
        ]
        out = debuff_windows(debuffs, dispels, ticks, self.FIGHTS)
        assert [(w["target"], w["start"], w["end"], w["dispelled"], w["ticks"]) for w in out] == [
            (1, 1000, 4000, True, 2),
            (2, 10_000, 20_000, False, 1),
            (3, 90_000, 100_000, False, 0),
        ]

    def test_a_debuff_left_up_after_a_kill_does_not_run_into_the_next_pull(self):
        fights = {1: fight(1, 0, 10_000), 2: fight(2, 50_000, 60_000)}
        debuffs = [
            self.ev(9000, "applydebuff"),  # removed after the boss died: not in the events
            {**self.ev(51_000, "applydebuff"), "fight": 2},
            {**self.ev(52_000, "removedebuff"), "fight": 2},
        ]
        out = debuff_windows(debuffs, [], [], fights)
        assert [(w["start"], w["end"]) for w in out] == [(51_000, 52_000), (9000, 10_000)]


class TestCastOutcomes:
    @staticmethod
    def cast(t, typ, src=50, spell=99):
        return {"timestamp": t, "type": typ, "sourceID": src, "abilityGameID": spell}

    @staticmethod
    def kick(t, target=50, spell=99):
        return {
            "timestamp": t,
            "type": "interrupt",
            "targetID": target,
            "extraAbilityGameID": spell,
        }

    def test_completed_interrupted_and_stopped_otherwise(self):
        casts = [
            self.cast(0, "begincast"),
            self.cast(2000, "cast"),  # completed
            self.cast(3000, "begincast"),  # kicked at 3500
            self.cast(5000, "begincast"),  # never finished: stunned or died
            self.cast(9000, "cast", src=51),  # instant: started and completed
        ]
        out = cast_outcomes(casts, [self.kick(3500), {"timestamp": 1, "type": "removebuff"}])
        assert out == {99: {"started": 4, "completed": 2, "interrupted": 1}}

    def test_an_interrupted_channel_is_not_completed(self):
        out = cast_outcomes([self.cast(0, "cast")], [self.kick(1500)])
        assert out == {99: {"started": 1, "completed": 0, "interrupted": 1}}
