# 0017: WoW raid reports are static files built by host cron

**Status:** Accepted; partly superseded by [0018](0018-wow-reports-on-raid-nights-and-from-admin.md) (cron only on raid nights, plus a "Build WoW reports" button in `/admin`). **Decided:** 2026-12-18.

## Context

The owner wanted the guild's post-raid Warcraft Logs reports published automatically at `wow.jyablonski.dev`. The reports are read a handful of times after each raid, change only when a new log is uploaded, and have nothing to do with Baseline's data. The VM is shared with the live site and Cube, so memory is the scarce resource, and every long-running container is another thing to deploy, health-check and restart.

## Decision

`services/wow` is a one-shot container. Host cron runs `make prod-wow` every 20 minutes. It writes self-contained HTML, `index.html` and `manifest.json` to `/opt/nba/wow`, and the existing `caddy` service serves that directory read-only with `file_server`. There is no wow web server, no port, no database table, and no route in the API or frontend. Details are in [features/wow-reports.md](../features/wow-reports.md).

## Consequences

- Nothing runs between ticks, and a broken run leaves the last good pages up.
- Reports appear up to 20 minutes after a log settles, not instantly, and there is no "build now" button. Run `make prod-wow` by hand if needed.
- `manifest.json` is the only state. Deleting `/opt/nba/wow` rebuilds the guild's latest 25 reports on the next tick; older ones are gone.
- Turning this into a web service, adding on-demand builds, or moving its state into Postgres needs a new record that supersedes this one.
