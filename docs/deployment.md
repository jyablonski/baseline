# Deployment

How a merge to `main` reaches https://baseline.jyablonski.dev. Everything lives in [.github/workflows/ci.yml](../.github/workflows/ci.yml) and the `prod-*` targets in the [Makefile](../Makefile). Day-to-day production commands are in [operations.md](operations.md).

```mermaid
flowchart TD
    trigger([push to main / PR / workflow_dispatch]) --> tests

    subgraph tests [Test suite: every event, in parallel]
        quality[Quality]
        unit[Unit Tests]
        e2e[E2E]
    end

    tests -->|all green, main or dispatch only| images[images: bake arm64, push to GHCR]
    images --> deploy[deploy: SSH make prod-deploy]
    deploy --> vm

    subgraph vm [OCI VM: prod-release]
        pull[pull images] --> migrate[Alembic] --> up[compose up + Caddy] --> health[prod-health] --> record[record deploy]
    end

    vm --> smoke[smoke: checks from the GitHub runner]
    smoke --> notify([Slack: success or failure])
    tests -.->|any failure| notify
```

## When it runs

| Event               | Tests | Images, deploy, smoke | Slack |
| ------------------- | ----- | --------------------- | ----- |
| Pull request        | yes   | no                    | no    |
| Push to `main`      | yes   | yes                   | yes   |
| `workflow_dispatch` | yes   | yes                   | no    |

Shipping also needs the repo variable `ENABLE_OCI_DEPLOY=true`. Without it, `main` only runs the tests and notifies.

## 1. Test suite

All jobs run in parallel and must pass before anything is built. Each is one `make` target, so CI runs what you run locally ([testing.md](testing.md)).

- **Quality**: pre-commit hooks (`make quality`: ruff, prettier, `ty`, eslint, tsc) and dbt metadata linting (`make dbt-score`).
- **Unit Tests**: Vitest for the frontend, plus one matrix job for the Python services (`lib`, `api`, `scraper`, `mcp`, `cube`, `ml`, `migrate`, `wow`). They share one setup (uv, pytest, Testcontainers), so the job is written once and runs `make test-<service>` per service. `fail-fast: false` keeps one failure from hiding the rest. Testcontainers integration tests run here too, since they're the only tests that hit Alembic and real SQL.
- **E2E**: Playwright against a mocked API, a full dbt build on a throwaway Postgres, and the `/admin` job runner against a real Postgres.

## 2. Build images to GHCR

The `images` job runs `docker buildx bake --push prod` ([docker-bake.hcl](../docker-bake.hcl)), building every production image: `api`, `frontend`, `migrate`, `mcp` and `cube` for the live site, `scraper`, `dbt` and `ml` for the daily refresh, and `wow` for the raid reports cron job.

- **arm64 runner.** The VM is ARM (OCI Ampere A1), so images build natively on `ubuntu-24.04-arm`. Emulating ARM is about 10x slower.
- **Tagged by commit.** Images push as `ghcr.io/<owner>/nba-<service>:<sha>` and `:latest`. Deploys use the sha, so you always know what's live.
- **Sha baked in.** The frontend compiles in `NEXT_PUBLIC_GIT_SHA`, which the `/about` page links and the smoke test checks.
- **Analytics id baked in.** The frontend also compiles in `NEXT_PUBLIC_UMAMI_WEBSITE_ID` from the `UMAMI_WEBSITE_ID` repo variable. Unset ships no analytics script ([features/analytics.md](features/analytics.md)). Umami itself is an upstream image, so it is pulled on the server, not baked.

Building in CI keeps the work off the 12 GB VM, where a 2-4 GB Next.js build would compete with the live site.

## 3. Deploy on the server

The `deploy` job SSHs to the VM and runs:

```bash
cd /opt/nba && make prod-deploy IMAGE_PREFIX=ghcr.io/<owner>/ IMAGE_TAG=<sha>
```

`prod-deploy` pulls `main` so the Makefile, Compose files and Caddyfile match the images, then runs `make prod-release`:

1. **Pull** every image at `<sha>`. Nothing builds on the VM.
2. **Migrate** the database with Alembic.
3. **Start** `api`, `frontend`, `mcp`, `cube` and `caddy`.
4. **Recreate Caddy** so Caddyfile changes take effect (a plain reload keeps the old file).
5. **Health check** api, frontend, cube and mcp from inside the VM. Any failure stops the deploy.
6. **Record the deploy** in `.env.deploy`, so the daily refresh uses the same images. This comes after the health check so a broken release never becomes the refresh image.
7. **Prune** image tags and build cache older than `PRUNE_UNTIL` (default 7 days) that no container uses. Each release is a new sha tag, so without this every deploy leaves about 1 GB behind. Best effort: a failed prune does not fail the deploy.

No step runs `compose down -v`, so the database survives every deploy.

**Rollback**: on the server, run `make prod-release IMAGE_PREFIX=ghcr.io/<owner>/ IMAGE_TAG=<old-sha>`. No rebuild, no migration. The old sha is pulled from GHCR, so it does not need to still be on disk after a prune.

## 4. Smoke test from GitHub

The `smoke` job runs `make prod-smoke EXPECTED_SHA=<sha>` ([scripts/smoke-test.sh](../scripts/smoke-test.sh)) against the public URL.

**Why from outside:** the step 5 health check runs inside the VM, so it can't see DNS, TLS or Caddy routing, which is how users actually arrive. The smoke test goes through all of it and confirms the new commit is the one being served, which catches a stale container that would pass everything else.

It checks the home page, the deployed sha on `/about`, the API, auth routing, and that `/mcp` still requires its token (401). Checks are read-only, need no secrets, and retry so a slow-starting container doesn't fail the run. The script's header lists each one.

Run it any time with `make prod-smoke`.

## WoW raid reports: one-time setup

`wow.jyablonski.dev` serves static reports from `/opt/nba/wow`, written by the `prod-wow` cron job ([features/wow-reports.md](features/wow-reports.md), [0017](decisions/0017-wow-reports-are-static-files.md)). CI bakes and pushes `nba-wow` with the other images, and Caddy mounts the directory read-only. On the VM, once:

1. Add a grey-cloud (DNS only) A record for `wow.jyablonski.dev` pointing at the VM, like `baseline` and `stats`. Caddy gets the certificate over HTTP-01 on :80.
2. Set `WCL_CLIENT_ID`, `WCL_CLIENT_SECRET` and `WCL_GUILD_ID` in `/opt/nba/.env`, plus `DISCORD_WEBHOOK_URL` if you want posts. The others have defaults (`.env.example`).
3. `mkdir -p /opt/nba/wow` as the deploy user, before the first deploy that mounts it. Otherwise Docker creates it as root and `prod-wow` cannot write to it.
4. Deploy, then `make prod-caddy-reload` (a deploy already recreates Caddy; this is only needed if Caddy was started before the directory existed).
5. Add the raid-night `prod-wow` crontab line from [operations.md](operations.md#scheduling), then run `make prod-wow` once by hand and check the log.

## 5. Slack notification

`notify` runs last on pushes to `main`, even if an earlier job failed. It waits on every job and sends `pipeline-failure` if any failed, `deployment-success` otherwise. Add new jobs to its `needs` list, or their failures won't turn the message red.

A cancelled job doesn't count as failed, so cancelling a run still sends the success message.
