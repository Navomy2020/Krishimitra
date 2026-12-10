#!/usr/bin/env bash
# Schema drift check: does "alembic upgrade head" build exactly docs/contracts/schema.sql?
#
#   1. database "contract" <- psql -f docs/contracts/schema.sql
#   2. database "app"      <- alembic upgrade head
#   3. pg_dump --schema-only of both, normalised, then diff.
#
# Exit 0 = no drift. Exit 1 = drift (the diff is printed). Exit 2 = setup error.
#
# Needs psql + pg_dump on PATH (same major version as the server or newer) and
# DATABASE_URL (env var, else the root .env). The databases "contract" and "app"
# are dropped and recreated on that server; the DATABASE_URL database itself is
# only used to connect and is never changed.
set -euo pipefail
cd "$(dirname "$0")/.."

die() { echo "schema_diff: $*" >&2; exit 2; }

url="${DATABASE_URL:-}"
if [ -z "$url" ] && [ -f .env ]; then
  url="$(sed -n 's/^DATABASE_URL=//p' .env | tr -d '\r')"
fi
[ -n "$url" ] || die "DATABASE_URL is not set (env var or .env)."
case "$url" in
  postgresql://*/*) ;;
  *) die "DATABASE_URL must look like postgresql://user:password@host:port/dbname" ;;
esac
case "$url" in *\?*) die "DATABASE_URL with ?options is not supported." ;; esac
base="${url%/*}"            # postgresql://user:password@host:port
admin_db="${url##*/}"       # e.g. krishimitra
case "$admin_db" in contract|app) die "DATABASE_URL must not point at '$admin_db' (it gets dropped)." ;; esac

# Python with alembic: the repo's .venv if there is one (local), else python on PATH (CI).
if   [ -x .venv/Scripts/python.exe ]; then py=.venv/Scripts/python.exe
elif [ -x .venv/bin/python ];         then py=.venv/bin/python
else py=python
fi

command -v psql    >/dev/null || die "psql not found on PATH."
command -v pg_dump >/dev/null || die "pg_dump not found on PATH."
echo "Using $(pg_dump --version)"

recreate() {
  psql "$url" -q -v ON_ERROR_STOP=1 -c "SET client_min_messages = warning" \
    -c "DROP DATABASE IF EXISTS $1 WITH (FORCE)" \
    -c "CREATE DATABASE $1"
}

# Keep only real schema: drop comment lines, SET lines, the search_path call,
# pg_dump 17.6+ \restrict / \unrestrict lines (random per run) and blank lines.
# Also drop "ALTER COLUMN x SET (pg_attver=<n>);": the PostgreSQL 16.16 server
# stores this option on every column by itself (not from schema.sql or the
# migration), with a number that differs per database; pg_dump 16 skips it,
# newer pg_dump prints it. Only that exact form is dropped.
normalised_dump() {
  pg_dump "$base/$1" --schema-only --no-owner --no-privileges \
      --exclude-table=public.alembic_version \
    | grep -v -E '^(--|SET |SELECT pg_catalog\.set_config|\\(un)?restrict )' \
    | grep -v -E '^ALTER TABLE ONLY [a-z_.]+ ALTER COLUMN [a-z_0-9]+ SET \(pg_attver=[0-9]+\);$' \
    | sed '/^[[:space:]]*$/d' \
    | tr -d '\r'
}

echo "1/3 contract <- docs/contracts/schema.sql"
recreate contract
psql "$base/contract" -q -v ON_ERROR_STOP=1 -f docs/contracts/schema.sql >/dev/null

echo "2/3 app      <- alembic upgrade head"
recreate app
DATABASE_URL="$base/app" "$py" -m alembic -c backend/alembic.ini upgrade head

echo "3/3 comparing pg_dump --schema-only"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
normalised_dump contract >"$tmp/contract.sql"
normalised_dump app      >"$tmp/app.sql"

if diff -u --label contract --label app "$tmp/contract.sql" "$tmp/app.sql"; then
  echo "No drift: migrations match docs/contracts/schema.sql ($(wc -l <"$tmp/app.sql") lines compared)."
else
  echo "DRIFT: migrations do not match docs/contracts/schema.sql (diff above: - contract, + app)." >&2
  exit 1
fi
