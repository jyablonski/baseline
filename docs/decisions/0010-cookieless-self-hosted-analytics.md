# 0010: Visitor analytics are cookieless and self-hosted

**Status:** Accepted. **Decided:** 2026-12-04.

## Context

Baseline had no analytics, and `/privacy` said so. The owner wanted visitors, sessions, page views and a few actions (picks, questions, follows, feedback, sign-ins). Google Analytics and PostHog set cookies by default and need a consent banner. Hosted cookieless tools send visitor data to a third party. Self-hosted Plausible needs ClickHouse, which does not fit beside Cube on the 12 GB VM. Caddy access logs were also considered and turned down.

## Decision

Count visits with self-hosted Umami at `stats.jyablonski.dev`, in its own `umami` database on the shared Postgres. No cookies, no stored IP addresses, no ids or free text in event data, and Do Not Track honoured. Details are in [features/analytics.md](../features/analytics.md).

## Consequences

- No consent banner, and `/privacy` describes the counting in a few lines.
- Numbers are a floor: ad blockers and Do Not Track hide some visitors, and visitor counts reset each month with the salt.
- Adding a tracker that sets cookies or sends data to a third party, or putting ids in events, needs a new record that supersedes this one, plus a rewrite of `/privacy`.
