#!/usr/bin/env bash
# DEV ONLY: drops the database, recreates it and runs "alembic upgrade head".
set -euo pipefail
cd "$(dirname "$0")/.."
export MSYS_NO_PATHCONV=1   # stops Git Bash on Windows rewriting /tmp paths

[ -f .env ] || { echo "No .env file. Copy .env.example to .env first." >&2; exit 1; }
app_env="${APP_ENV:-$(sed -n 's/^APP_ENV=//p' .env | tr -d '\r')}"
[ "$app_env" = "dev" ] || { echo "Refusing: APP_ENV is '$app_env', not 'dev'." >&2; exit 1; }

docker compose up -d --wait db
docker compose exec -T db sh -ec '
  dropdb --if-exists --force -U $POSTGRES_USER $POSTGRES_DB
  createdb -U $POSTGRES_USER $POSTGRES_DB
'

# Python with alembic: .venv/bin (Linux/macOS) or .venv/Scripts (Git Bash on Windows).
if   [ -x .venv/bin/python ];         then py=.venv/bin/python
elif [ -x .venv/Scripts/python.exe ]; then py=.venv/Scripts/python.exe
else echo "No .venv found. See One-time setup in README.md." >&2; exit 1
fi
"$py" -m alembic -c backend/alembic.ini upgrade head
echo "Database recreated and migrated to the latest version."
