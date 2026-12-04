---
summary: Anonymous visitor analytics — page views, visitors, sessions and a few named actions, counted by self-hosted, cookieless Umami at stats.jyablonski.dev.
status: current
code:
  - services/frontend/src/lib/analytics.ts
  - services/frontend/src/components/analytics/
  - services/frontend/src/components/account/sign-in-buttons.tsx
  - services/frontend/src/app/privacy/page.tsx
  - scripts/create-umami-db.sh
  - scripts/backup-postgres.sh
  - docker-compose.prod.yml
  - Caddyfile
related:
  - docs/decisions/0010-cookieless-self-hosted-analytics.md
  - docs/features/accounts-and-follows.md
  - docs/operations.md
---

# Analytics

## What users see

Nothing on the page. The `/privacy` page's "Counting visits" section says what is kept and how to opt out. Visitors whose browser sends Do Not Track, or who block the script, are not counted, and the site works the same for them.

The owner reads the numbers in Umami's own dashboard at `https://stats.jyablonski.dev`, behind Umami's own login. That login is separate from the Baseline admin gate.

## How it works

- **Collector.** The `umami` service in `docker-compose.prod.yml` runs the upstream image, pinned. Caddy serves it on its own host, because Umami's endpoints live under `/api/*`, which on `baseline.` belong to FastAPI. Its data is in a separate `umami` database on the shared Postgres, owned by a `umami` role that cannot connect to the warehouse. It is never a dbt source or a Cube model.
- **Tracker.** `Analytics` (`components/analytics/analytics.tsx`) is mounted once in the root layout and loads `https://stats.jyablonski.dev/s.js` with `next/script`. It renders nothing unless the build has `NEXT_PUBLIC_UMAMI_WEBSITE_ID`, which CI passes from the `UMAMI_WEBSITE_ID` repo variable. Local, Tilt, CI and e2e builds have none and send nothing.
- **Page views** come from Umami's auto-tracking, client-side navigations included. URLs are recorded without their query strings (`data-exclude-search`), and only on `baseline.jyablonski.dev` (`data-domains`).
- **Visitors and sessions.** Umami derives an anonymous session id on the server, salted with `UMAMI_APP_SECRET` and a salt that rotates monthly. No cookie is set, and the IP address is not stored. Location is reduced to country, region and city.
- **Events** go through `track()` in `lib/analytics.ts`, which does nothing when the build has no website id. An event raised before the script has loaded waits in a small queue (20 at most) and is sent from the script's `onLoad`.

### Events

Each one is sent from the browser after the action succeeded.

| Event             | Sent from                                                | Data                                  |
| ----------------- | -------------------------------------------------------- | ------------------------------------- |
| `pick_saved`      | `hooks/use-picks.ts`, a saved pick or stake              | —                                     |
| `pick_removed`    | `hooks/use-picks.ts`, a cleared pick                     | —                                     |
| `chat_asked`      | `app/chat/page.tsx`, each question once it returns       | `answered`: true, or false if refused |
| `ask_asked`       | `app/ask/page.tsx`, each question once it returns        | `answered`: true, or false on error   |
| `team_followed`   | `hooks/use-profile.ts`                                   | —                                     |
| `team_unfollowed` | `hooks/use-profile.ts`                                   | —                                     |
| `feedback_sent`   | `components/feedback/feedback-form.tsx`, a stored report | `kind`: data, bug, idea or other      |
| `signed_in`       | `SignInTracker`, see below                               | `provider`: github or google          |

### Sign-ins

The OAuth round trip leaves the site, so no client code sees a sign-in finish. `SignInButtons` adds `?signed_in=<provider>` to the `redirectTo` path it gives NextAuth. `SignInTracker`, mounted with the tracker, sees the marker on the first page after the redirect, sends `signed_in` for `github` or `google` only, and `router.replace`s the URL without it. A cancelled or failed sign-in never returns to `redirectTo`, so it counts nothing. Owner sign-ins through `/admin/signin` count too. A first sign-in cannot be told from a returning one.

## Surfaces

- `https://stats.jyablonski.dev`: the dashboard, `/s.js` and Umami's collect endpoint.
- The `umami` database, dumped daily by `make prod-db-backup` as `umami-<stamp>.dump` beside the warehouse dump.

## Knobs

- `UMAMI_DB_PASSWORD`, `UMAMI_APP_SECRET`: server `.env`. Rotating the app secret signs dashboard users out and restarts the current month's visitor counts. Rotating the password means re-running `make prod-umami-db`, then recreating `umami`.
- `UMAMI_WEBSITE_ID`: GitHub repo variable, baked into the frontend build. Unset ships no script.
- `TRACKER_SCRIPT_NAME` (`s.js`) in `docker-compose.prod.yml` must match `UMAMI_SCRIPT_URL` in `lib/analytics.ts`.

## Invariants

- **No cookies, and nothing that identifies a person.** Event data never carries a user id, game id, team id, question text, email or anything typed. Whoever reads the dashboard sees it, and it is kept for good.
- **Every event name is in `AnalyticsEvent`** and in the table above, so the dashboard and the code agree.
- **`/privacy` changes with this feature.** A new kind of data, a new event or a third party means updating the "Counting visits" section in the same change.
- **Nothing is tracked outside production builds.**

## Gotchas

- Ad blockers and Do Not Track hide some visitors, so the numbers are a floor.
- Visitor counts are exact within a month and not across months, because the salt rotates. One person on a phone and a laptop counts as two.
- `TRUSTED_PROXIES=private` relies on Caddy replacing any `X-Forwarded-For` a client sends, as the feedback rate limit does. A CDN in front of Caddy would change that.
- `prod-db-restore` recreates the warehouse database, which gives `PUBLIC` back its default `CONNECT`. Re-run `make prod-umami-db` afterwards so the `umami` login is shut out again.
- To keep your own visits out, run `localStorage.setItem('umami.disabled', 1)` in each browser you use on the site.

## Out of scope

Traffic numbers inside `/admin` or the warehouse, per-account tracking, session replay, heatmaps, Caddy access logs, and any tool that needs a consent banner ([0010](../decisions/0010-cookieless-self-hosted-analytics.md)).
