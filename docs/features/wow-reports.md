---
summary: Post-raid HTML reports for the guild's Warcraft Logs (WoW Forever) raids, built by host cron on raid nights (or from a button in `/admin`) and served as static files at wow.jyablonski.dev. Not NBA data.
status: current
code:
  - services/wow/
  - Caddyfile
  - docker-compose.prod.yml
related:
  - docs/decisions/0017-wow-reports-are-static-files.md
  - docs/decisions/0018-wow-reports-on-raid-nights-and-from-admin.md
  - docs/features/admin.md
  - docs/operations.md
  - docs/deployment.md
---

# WoW raid reports

A side project that shares the VM, Caddy and the CI pipeline with Baseline and nothing else. It never touches Postgres, dbt, Cube, the API or the frontend.

## What users see

`https://wow.jyablonski.dev` (titled "god I miss her Raid Reports") shows the last 10 reports, newest first, with date, title (the zone when the uploader left it blank), zone, kills, wipes and players, plus a "last updated" time. Below that, a calendar has one month grid per month from the first report to today, newest first, with each raid on its day (its zone, linking to the report) and today outlined. Each report links to one self-contained HTML page per Warcraft Logs report at `/reports/<YYYYMMDD>_<code>.html`, in the same dark styling. Every table sorts by clicking its header, and hovering a cell shows details. When `DISCORD_WEBHOOK_URL` is set, each newly built report is also posted to Discord with its title, date, kills and wipes, and link.

**Incomplete logs** are marked orange: an "incomplete" badge next to the title in the Last 10 table (hover for why), an orange zone with ⚠ on the calendar, an orange banner at the top of the report listing each reason, and a warning line in the Discord post. A log is flagged when:

- **Logging started mid-pull:** fewer than half the players on the first boss pull have a gear/buff snapshot, which Warcraft Logs records as each pull starts.
- **The zone's first bosses have no pulls:** using the zone's boss order from Warcraft Logs. Logging may have started late, or the raid may have skipped them, so the banner says both.
- **It ended mid-pull:** the last boss pull is a wipe and the log ends less than 10 seconds (`END_GRACE_MS`) after it. This also fires when people log off right after a final wipe.
- **Another upload has more:** another upload of the same raid has a boss pull this one lacks (same boss, starting within 30 seconds, `SAME_PULL_MS`). Typical when one person logged the first half and another the second. Those notes are kept in the manifest and only ever added to: a new upload that shows a built report is missing pulls rebuilds it, and the flag stays after the other upload drops out of the 25 listed reports.

The first three come from `incomplete_notes` in `services/wow/src/analysis.py`, the last from `missing_pulls` in `runner.py`. Bosses the raid didn't kill don't count: that is progress, not a missing log.

A report covers boss pulls only. Dungeon runs logged as encounters (`difficulty == 10`, e.g. UBRS) and trash are left out, except for potion counts (below).

- **Overview:** kills, wipes, boss time, deaths on bosses, deaths without an HP pot while one was ready, and one row per pull linking to that fight on Warcraft Logs.
- **Raid flow:** raid time (first fight to last, trash included), time on bosses, on trash and out of combat. Per boss pull: when it was pulled, the time since the last boss pull ended and since the raid was last in combat, and who started it: the first player to hit or debuff an enemy, or to be hit, in the pull's first 5 seconds (`PULL_START_MS`), a pet counting for its owner. Red when that wasn't a tank and the tank engaged more than a second (`PULL_GRACE_MS`) later, or not within the 5 seconds.
- **Consumables:** per player, uptime across the boss pulls they were in for flask, Mongoose, food and juju/firewater, plus one column each for Giants, Greater Arcane, Mageblood (vanilla or Forever's Greater Mageblood), Cleric's, and Phalanx or Fortitude. Any other elixir is listed with its uptime under "Other elixirs". An elixir none of the log's pull snapshots list (Greater Mageblood and Greater Cleric's in every December 2026 raid checked) shows as "seen" instead of a percentage, with a note above the table. It also shows the share of pulls started with a weapon oil, stone, poison or imbue on the main hand, Windfury Totem procs on boss pulls with a per-minute rate, and HP pot, healthstone, mana pot, rune and other potion counts. Mongoose and Windfury show as missing (red) only for players who want them: Mongoose for agility classes and specs, Windfury for melee.
- **Gear:** from each player's last gear snapshot of the night, a ✔ / ✘ per slot that should carry a permanent enchant (neck, chest, legs, feet, wrists, hands, back, main hand, off-hand), a count of the missing ones, and any slot left empty. It only checks that an enchant is there, not which one. Head and shoulders aren't checked (they need raid reputation), and an empty off-hand (a two-hander) or shirt or tabard isn't flagged.
- **Boss debuffs:** uptime per pull for Sunder (any stack and 5 stacks), Expose, a combined "5x Sunder or Expose" armor column (they don't stack), Thunder Clap, Curse of the Elements and Faerie Fire. Demo Shout/Roar, other curses, judgements, Hunter's Mark, Winter's Chill and Fire Vulnerability appear only when someone applied them. A debuff is only expected (colored) on a pull with someone whose job it is, and hovering a cell names them: Sunder, Sunder 5x and Thunder Clap need a warrior tank, Demo a warrior or druid tank, Expose counts only through the armor column (a warrior tank or a rogue), and the rest need the class (`DEBUFF_CLASSES`). Below that, each player's casts of those debuffs on boss pulls, with a per-minute rate.
- **Totems** (marked WIP until totem durations on Forever are confirmed): per shaman, the share of their boss-pull time that Strength of Earth, Grace of Air, Windfury, Mana Spring and Tranquil Air were down (columns only for totems someone dropped), with a per-pull breakdown on hover. Below that, when anyone dropped one, **Grounding Totem** across the whole log: per shaman, how many were dropped, how many ate at least one spell, and which spells; then for each spell eaten at least once, every enemy cast of it, eaten or not. It has no uptime, since it dies to what it eats. An eaten spell is an enemy cast logged with the totem as its target, matched to the totem by unit (`grounding_drops`). On the 2026-12-22 Hyjal raid none of the 39 eaten casts also hit a player.
- **Deaths:** pull, time, the death's order in the pull, killing blow, source, death window (first damage to death; under 2s is red), overkill, and the HP pot status: **potted** (HP pot or healthstone used earlier in the same pull), **pot on CD** (any potion within the 2 minute shared cooldown, Thistle Tea excluded), **no pot** (one was ready and not used) or **wipe**. On a wipe, deaths after the first quarter of the raid has died (at least 2) are wipe deaths and are not counted against anyone. Then totals by player and the top killing blows.
- **Dispels:** per player by type on boss pulls (pet dispels count for the owner), and what was removed. Then how fast: for each debuff the raid dispelled at least once, every time it went on a player during a boss pull, how many were dispelled and how many weren't (ran out, the player died with it, or still up at the pull's end), the median and slowest time from application to dispel, and its damage ticks while up.
- **Interrupts:** per player across the whole log, trash included, since interrupts rarely happen on bosses, with a count of those on boss pulls and what was interrupted. Only casts that actually stopped a spell count, so an Earth Shock for damage doesn't. Pet kicks count for the owner. For each spell someone kicked, every enemy cast of it across the log: interrupted, completed (red), or stopped another way (a stun, the caster dying or moving). A kickable spell nobody kicked all night isn't listed, since only a kick shows it can be kicked.
- **CC:** per player across the whole log, landed / cast for Hammer of Justice, Concussion Blow, Bash, Kidney Shot and Cheap Shot, with total landed and landed on bosses, plus the most-stunned targets. A stun has landed when its debuff appears on the target, so casts on an immune boss or a resisted stun count as cast only. Matched by name, since Forever uses its own spell IDs for some of these. `CC_SPELLS` in `services/wow/src/analysis.py` is the list to extend.
- **Parries:** attacks a boss parried on boss pulls. Per pull: the boss's normal swing time, its swings, tank and other parries, and the extra boss swings that parry haste caused, in total and from non-tanks (red at one or more), with their share of the boss's swings. Per player: parries (a pet's count for its owner), how many hastened the boss, the extra boss swings they caused (red for a non-tank at one or more), and what got parried. Tanks stand in front, so their parries are expected; anyone else parried was in front of the boss.

## How it works

One run is one cron tick or one press of the `/admin` button (`python -m main run`):

1. Get an OAuth token from `WCL_HOST` with the client credentials.
2. List the guild's 25 most recent reports, with each report's encounter fights.
3. Skip a report when it has no non-dungeon boss pulls. Group the rest by raid: several raiders may upload (or live-log) the same night, so reports in the same zone whose time ranges overlap are one raid. Wait on a whole raid until `WOW_SETTLE_MINUTES` after the last boss pull in any of its uploads, since a still-growing upload may turn out to be the best. Counting from the last boss pull means a logger left running after the raid doesn't delay the report. Once any upload of the raid is on the site, a rebuild or replacement instead waits until every upload's last activity (`endTime`) is that old, so that logger doesn't cause a rebuild on every tick. Of each raid, keep only the most complete upload: most boss kills, then most boss pulls, then most time on bosses, then the longest log; a tie keeps the one already built so the site doesn't flip between them. Skip it when `manifest.json` already has it with the same `endTime` and the same `REPORT_VERSION`.
   Only 25 reports are listed, so of two uploads of one raid the earlier (usually the kept one) can drop off the list first. A listed upload that overlaps a built report in the same zone that is no longer listed counts as its duplicate and is never built (manifest entries record `startTime` for this).
4. When a kept upload replaces another upload of the same raid that is already on the site, that one's page and manifest entry are removed once the replacement is written (step 5), and the raid isn't posted to Discord again.
5. Build the rest, oldest first. Each page is written to a temp file and renamed into `reports/`, so Caddy never serves a half-written page. The manifest is saved after every report.
6. Rewrite `index.html` from the manifest, even if the run stopped early.
7. Post each **new** report (not a rebuild) to Discord. A failed post is logged and the run carries on.

Consumable uptime comes from one aliased GraphQL request of per-`abilityID` Buffs tables, since those count buffs applied before the pull and raw events don't. That relies on the snapshot of gear and auras the log takes at each pull (`CombatantInfo`). A pull without one, usually because logging started mid-pull, shows no buff applied before it, so a player's uptime leaves out any pull they have no snapshot for. With no snapshot at all, every pull counts. Potion, healthstone and rune counts come from cast events over the whole log.

A report rebuilds by itself when its log gets longer (a later upload moves `endTime`) or when `REPORT_VERSION` in `services/wow/src/report.py` is bumped, which rebuilds every report in the manifest on the next tick. Rebuilds don't post to Discord. Reports that drop out of the guild's latest 25 stay on the site.

`manifest.json` is keyed by report code: `endTime`, `report_version`, `built_at`, `title`, `zone`, `date`, `kills`, `wipes`, `pulls`, `players` and `path`. It is served too, which is harmless since everything in it is on Warcraft Logs already.

**Throttling.** When Warcraft Logs answers "no database points remaining" (or HTTP 429), the run stops with one log line saying when points reset, and exits 0. Refused requests still cost points, so it never retries. Whatever was built before that is in the manifest, and the next tick picks up the rest. Any other failure exits non-zero.

## Surfaces

- `https://wow.jyablonski.dev`: Caddy's `wow.jyablonski.dev` block serves `/opt/nba/wow` (mounted read-only at `/srv/wow`) with `file_server`. No directory browsing; `index.html` is the listing.
- `make wow`: local run through the `tools` profile into `./wow-out` (or `WOW_OUT_DIR_HOST=<dir> make wow`), as the calling user.
- `make wow-report CODE=<code or URL>`: build one report now, ignoring the settle window and the manifest, then update the manifest and index. Never posts to Discord, so a later tick treats it as already built and won't post it either. Handy for a log that is still uploading or after editing the rules. It ignores duplicate grouping too, so if it built the less complete upload of a raid, the next tick replaces it with the better one.
- `make prod-wow`: production run on the deployed `nba-wow` image into `/opt/nba/wow`. Host cron runs it every 20 minutes from 04:00 to 09:40 UTC on Wednesday and Thursday, the hours after the guild's Tuesday and Wednesday raids, 6 to 9 pm Pacific ([operations.md](../operations.md#scheduling), [0018](../decisions/0018-wow-reports-on-raid-nights-and-from-admin.md)).
- **Build WoW reports** in `/admin` (admin only): queues a `wow` admin job, which the host runner turns into `make prod-wow` within a minute. Exactly a cron tick: the settle window still applies, so pressing it builds nothing for a new raid until `WOW_SETTLE_MINUTES` after its last boss pull, and new reports are posted to Discord. Use it for a raid on another night, or to not wait for the next tick.

## Knobs

| Variable              | Default                      | Purpose                                                                         |
| --------------------- | ---------------------------- | ------------------------------------------------------------------------------- |
| `WCL_CLIENT_ID`       | required                     | Warcraft Logs API client (client credentials)                                   |
| `WCL_CLIENT_SECRET`   | required                     | Its secret. Never logged                                                        |
| `WCL_GUILD_ID`        | required                     | The number in `https://forever.warcraftlogs.com/guild/id/<id>`                  |
| `WCL_HOST`            | `forever.warcraftlogs.com`   | API host; guild lookups only work on the guild's own subdomain                  |
| `WOW_SETTLE_MINUTES`  | `60`                         | Wait after a raid's last boss pull before it is built (rebuilds: last activity) |
| `WOW_PUBLIC_URL`      | `https://wow.jyablonski.dev` | Base of the links posted to Discord                                             |
| `WOW_TIMEZONE`        | `America/New_York`           | Report dates and file names, so an evening raid isn't dated the next day (UTC)  |
| `DISCORD_WEBHOOK_URL` | unset (no posts)             | One post per new report. A credential: never logged                             |
| `WOW_OUT_DIR`         | `/out` in the image          | Where the site is written; Compose mounts the host directory there              |

On raid nights reports appear about `WOW_SETTLE_MINUTES` plus up to 20 minutes after the last pull; any other night, only once someone presses the button. A break between bosses longer than the settle time publishes the report early: it rebuilds once the log goes quiet, but the Discord post keeps the early kill and wipe counts. The same applies to lowering the settle time.

## Invariants

- No long-running container and no web server of its own: cron or an admin job writes files and Caddy serves them ([0017](../decisions/0017-wow-reports-are-static-files.md), [0018](../decisions/0018-wow-reports-on-raid-nights-and-from-admin.md)).
- Every write to the output directory is atomic (temp file + rename).
- A run never fails because of Discord, and a throttle is not a failure.
- Discord posts never ping anyone: the title comes from whoever uploaded the log, so posts send `allowed_mentions` with nothing allowed and an "@everyone" title stays plain text.
- Tokens, the client secret and the webhook URL are never logged. Discord errors log only the HTTP status or exception type, because a requests error message contains the URL.
- No database tables; the manifest is the only state. The `/admin` button's job row lives in `source.admin_jobs`, which the runner reads, never the wow service.

## Gotchas

- **Council fights** (several bosses up at once) count a debuff as up when any boss has it.
- **Potion counts cover the whole log**, trash included. Only the death "potted" check is limited to the pull.
- **Matching is by name**, because Forever adds custom consumables with new spell IDs (the Hyjal flasks of Natural Accuracy, Aggression, Precision and Swiftness, Major Frenzy Potion, …). Anything named "Flask of …" or containing "Elixir" is picked up, and so is any cast with the word "Potion" (so "Satchel of Potions" is not). Greater protection potions are matched by ID, since their cast name clashes with the priest buff. To track more, edit the tables at the top of `services/wow/src/analysis.py` (`FLASKS`, `ELIXIRS`, `FOODS`, `OTHER_BUFFS`, `OTHER_POTIONS`, `BOSS_DEBUFFS`, …), add a test case, and bump `REPORT_VERSION` so existing reports pick it up.
- **Spell ranks are stripped.** Warcraft Logs started adding "(Rank 5)" to many spell names in December 2026, for old logs too, which zeroed every debuff, totem and Windfury number. `spell_name` in `services/wow/src/analysis.py` drops the suffix wherever names come in; use it for any new source of spell names.
- **Some elixirs are missing from the snapshots.** Without a snapshot, the only trace of an elixir drunk before the pull is it dropping, usually on death, so the Buffs table shows it only on pulls its owner died on. That read as 5-10% uptime for someone who had it all night, hence "seen". Which elixirs are missing is worked out per log (`unsnapped` in `report.py`), so one the snapshots start listing gets its percentage back.
- **Totems come from casts, not buffs.** Forever's combat log has no aura for any totem buff (Strength of Earth, Grace of Air, Mana Spring, …) on the players it covers; Battle Shout and other party buffs are logged normally. So the Totems table times each totem from the shaman's cast, including casts before the pull, until it expires, another totem of the same element replaces it, Totemic Recall, or the shaman dies. Forever's **Totemic Call** restarts the timer on every totem the shaman still has down. Totems that last 2 minutes in vanilla are taken as **5 minutes** (`FOREVER_LONG`); shorter ones such as Mana Spring keep vanilla's duration, unverified, so their numbers may read low. A pull without a gear/buff snapshot (logging started mid-pull) is left out and shows n/a on hover, as for consumable uptime. It can't show who was in range or in the shaman's group, or a totem the boss killed. Durations and elements live in `TOTEMS` in `services/wow/src/analysis.py`.
- **How the totem model was checked.** Windfury procs prove a Windfury Totem was up, so they were used to fit the model on the two December 2026 raids (Hyjal Summit, Barrow Deeps). With vanilla's 2 minutes, a third of procs fell in time the model called "down". Totemic Call refreshing plus a duration of 4 minutes or more explains every proc; 3 minutes doesn't. Nothing in the log separates 4 minutes from 5, hence the WIP badge. Re-run that check if Forever changes totems.
- **Who started a pull is a heuristic.** Combat starts with the first damage or debuff, so a pull by body (walking into aggro range) shows as the player hit first, and a buff or a taunt with no damage doesn't show at all. Damage a tank takes from a reactive aura (Thorns, Retribution Aura) counts for the tank. Damage with no source (falling, lava) doesn't count. Each kind of event in the window is capped at 200 (`PULL_EVENTS`); when a busy opener hits the cap, a tank missing from what was fetched is only known absent up to its last event, and the cell says how long that was (red only past the 1 second grace).
- **Dispel timing** matches a dispel to the debuff's removal on the same player within 100 ms (`DISPEL_MATCH_MS`), since the two are logged together. A debuff applied before the pull is left out.
- **Completed casts:** a cast with a begincast completes at its cast event. One without (instant, or a channel starting) counts as started and completed at once, and a kick right after a channel's cast event takes the completion back.
- **Parry haste is modelled, not logged.** The log has no haste event, only the boss's swings and the parried hits. `haste_cuts` in `services/wow/src/analysis.py` applies vanilla's rule (over 60% of the swing left: lose 40% of a swing; 20-60% left: drop to 20%; under 20%: nothing) against the boss's normal swing time, the median gap between its swings with no parry in between, per boss per pull. Extra boss swings = the time cut divided by that swing time. On the December 2026 raids the gap after a lone parry matched the rule's prediction at every point of the swing, so Forever uses vanilla's rule. A parry after the boss stopped swinging past its normal time (casting, moving), or after its last swing of the pull, counts as not hastened. With fewer than 5 parry-free gaps on a pull the swing time is n/a and nothing is modelled.
- **Warcraft Logs filter quirks.** In a `filterExpression`, `type = "damage"` drops missed, dodged and parried hits even though those events come back as `damage`, and `target.id` matches nothing (`target.name` works). So parries and Windfury procs filter on type in Python, and the boss hits are fetched by boss name. And a page request with a `startTime` but no `endTime` comes back empty, so `fetch_events` sends an end time (`OPEN_END`) on every later page; until that fix, any fight-ID request with more than one page lost everything after the first.
- **Windfury is procs, not uptime.** Forever's combat log has no Windfury Totem aura on the melee it buffs (the Buffs table never lists it). The only trace is the extra-attack hits, logged as damage under the totem's buff spell ("Windfury Totem", e.g. 10610). So the report counts each player's procs on boss pulls; a melee player outside a Windfury group gets none. A proc the boss parried, dodged or that missed still counts. Procs per minute also rise with attack speed and extra yellow attacks, so compare players of the same spec. The enhancement shaman's own Windfury Weapon imbue is a separate ability and is not counted.
- `/opt/nba/wow` must exist and belong to the deploy user. If it is missing, `prod-wow` refuses to run rather than letting Docker create it as root.
- The site has no auth. Reports only hold data that is already public on Warcraft Logs. To restrict it later, add Caddy `basic_auth` to the `wow.jyablonski.dev` block.

## Out of scope

- Database tables, API routes or frontend pages for this data.
- Reports for other guilds.
- Trash analysis, DPS/HPS meters and parses, which Warcraft Logs already shows.
