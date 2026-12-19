# 0018: WoW reports build on raid nights and from an Admin button

**Status:** Accepted. **Decided:** 2026-12-19. Supersedes [0017](0017-wow-reports-are-static-files.md) where it says cron runs every 20 minutes and there is no "build now" button; the reports are still static files Caddy serves, with no wow service.

## Context

The guild raids Tuesday and Wednesday, 6 to 9 pm Pacific. Cron every 20 minutes ran about 72 times a day to find new logs on two nights a week. A run with nothing new is cheap (one token, one listing query, a no-op image pull and a short container), so this is about not running pointless work, not about load. Dropping cron for a button alone was considered and rejected: Discord posts would then depend on someone remembering to click, a click inside the settle window builds nothing, and choosing the best of several uploads of one raid needs a run after they have all settled.

## Decision

- Host cron runs `make prod-wow` every 20 minutes only from 04:00 to 09:40 UTC on Wednesday and Thursday, which is after the raid ends through the early morning, Pacific, in both standard and daylight time.
- `/admin` has a "Build WoW reports" button that queues a `wow` admin job. The host runner maps it to `make prod-wow`, the same run as a cron tick (settle window, duplicate grouping and Discord posts included). It is admin-only like every other job.
- A `wow` job holds the wow cron's lock as well as the refresh lock, so a button press and a cron tick never write the manifest at once.

## Consequences

- A raid on another night is built only when someone presses the button (or runs `make prod-wow`). If the raid nights change, change the crontab line in [operations.md](../operations.md#scheduling).
- A `wow` job is a row in `source.admin_jobs`, so the wow service itself still never touches Postgres; only the runner does.
- A `wow` job takes the one pending-job slot, so it blocks the other `/admin` jobs while it runs, and waits behind the daily refresh.
- It also holds the refresh lock, like every admin job, so one still running at 12:00 UTC makes that day's refresh skip; the hourly catch-up from 13:00 re-runs it. Taking wow off that lock would mean teaching the runner's stale-job reaper about a second lock.
