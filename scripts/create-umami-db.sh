#!/usr/bin/env bash
# create-umami-db.sh — create the `umami` role and database for visitor
# analytics (docs/features/analytics.md) on the stack's Postgres.
#
#   make prod-umami-db
#
# Idempotent: creates what is missing and re-applies UMAMI_DB_PASSWORD, so it
# is also how that password is rotated. db/init.sql cannot do this because it
# only runs on an empty volume, and production's volume is long past that.
#
# The role owns only its own database. CONNECT on both databases is revoked
# from PUBLIC so the umami login cannot open the warehouse; Postgres is
# published to the internet for DBeaver, so that matters. Every other login
# role is granted CONNECT on the warehouse directly first, and superusers
# bypass it anyway, so only umami loses access. Umami creates its own tables
# with Prisma migrations when the container starts.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

export COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-nba}"
COMPOSE="${COMPOSE:-docker compose}"

# Same host-side .env read as backup-postgres.sh.
if [[ -z "${UMAMI_DB_PASSWORD:-}" && -f .env ]]; then
  UMAMI_DB_PASSWORD="$(sed -n 's/^UMAMI_DB_PASSWORD=//p' .env | tail -n1)"
fi

# Restricted to a charset that needs no quoting: the password is spliced into
# SQL below and into DATABASE_URL in docker-compose.prod.yml.
if ! [[ "${UMAMI_DB_PASSWORD:-}" =~ ^[A-Za-z0-9_-]{24,}$ ]]; then
  echo "create-umami-db: set UMAMI_DB_PASSWORD in .env (24+ letters, digits, - or _; openssl rand -hex 32)" >&2
  exit 2
fi

# The password travels on stdin, not argv, so it never shows up in `ps`.
$COMPOSE exec -T postgres sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v warehouse="$POSTGRES_DB"' <<SQL
\set pw '${UMAMI_DB_PASSWORD}'
SELECT format('CREATE ROLE umami LOGIN PASSWORD %L', :'pw')
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'umami') \gexec
SELECT format('ALTER ROLE umami LOGIN PASSWORD %L', :'pw') \gexec
SELECT 'CREATE DATABASE umami OWNER umami'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'umami') \gexec
REVOKE CONNECT ON DATABASE umami FROM PUBLIC;
-- Any other login role (say a read-only one made by hand) kept CONNECT only
-- through PUBLIC; grant it directly first so only umami loses access.
SELECT format('GRANT CONNECT ON DATABASE %I TO %I', :'warehouse', rolname)
FROM pg_roles
WHERE rolcanlogin AND NOT rolsuper AND rolname <> 'umami' \gexec
REVOKE CONNECT ON DATABASE :"warehouse" FROM PUBLIC;
SQL

echo "create-umami-db: ok (role and database umami)"
