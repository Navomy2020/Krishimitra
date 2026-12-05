#!/usr/bin/env bash
# DEV ONLY: drops the database, recreates it and applies docs/contracts/schema.sql.
set -euo pipefail
cd "$(dirname "$0")/.."
export MSYS_NO_PATHCONV=1   # stops Git Bash on Windows rewriting /tmp paths

[ -f .env ] || { echo "No .env file. Copy .env.example to .env first." >&2; exit 1; }
app_env="${APP_ENV:-$(sed -n 's/^APP_ENV=//p' .env | tr -d '\r')}"
[ "$app_env" = "dev" ] || { echo "Refusing: APP_ENV is '$app_env', not 'dev'." >&2; exit 1; }

docker compose up -d --wait db
docker compose cp docs/contracts/schema.sql db:/tmp/schema.sql
docker compose exec -T db sh -ec '
  dropdb --if-exists --force -U $POSTGRES_USER $POSTGRES_DB
  createdb -U $POSTGRES_USER $POSTGRES_DB
  psql -v ON_ERROR_STOP=1 -q -U $POSTGRES_USER -d $POSTGRES_DB -f /tmp/schema.sql
'
echo "Database recreated and schema applied."
