# Krishimitra: Crop Health Agent

Helps paddy farmers identify rice diseases from a photo and get a treatment plan.

## Layout

| Folder | Owner | What it holds |
|---|---|---|
| `backend/` | A | FastAPI service |
| `knowledge/` | B | Disease and treatment CSVs |
| `engine/` | C | Diagnosis engine |
| `client/` | D | PWA and message rendering |
| `docs/contracts/` | all (frozen) | API, database and engine contracts |
| `docs/STATUS.md` | all | Who is doing what |
| `training/` | | Classifier training |

## One-time setup

Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) (and start it) and [uv](https://docs.astral.sh/uv/getting-started/installation/). Then, from the repository root:

```powershell
uv venv --python 3.11 .venv
uv pip install --python .venv -r backend/requirements.txt
```

## Run locally in 4 commands

Windows (PowerShell):

```powershell
Copy-Item .env.example .env
docker compose up -d
powershell -ExecutionPolicy Bypass -File scripts\db_init.ps1
.venv\Scripts\python -m uvicorn app.main:app --app-dir backend --reload
```

Linux / macOS:

```bash
cp .env.example .env
docker compose up -d
bash scripts/db_init.sh
.venv/bin/python -m uvicorn app.main:app --app-dir backend --reload
```

Check it, in a second window (on Windows type `curl.exe`):

```bash
curl http://127.0.0.1:8000/healthz
# {"status":"ok","db":"ok"}
```

- Copy `.env` only the first time; copying again overwrites your changes.
- **`db_init` erases the dev database** and recreates it with `alembic upgrade head`. `bash scripts/schema_diff.sh` checks that the migrations still match `docs/contracts/schema.sql`.
- **Port 5432 already in use** (for example by a local PostgreSQL): in `.env`, change the port to 5433 in both `POSTGRES_PORT` and `DATABASE_URL` before `docker compose up -d`.
- **Password errors after editing `.env`:** the database keeps the password it was first created with. `docker compose down -v` deletes the database so the next start uses the new one.

## Run the mock API (no backend needed)

For client work, and for anyone who wants to call the API before `backend/` is finished. Needs Node 18 or newer.

```bash
cd client
npm install        # first time only
npm run mock       # http://localhost:4010
```

Then `curl http://localhost:4010/healthz` should answer `{"status":"ok","mock":true}`. It follows `docs/contracts/openapi.yaml`, keeps state per `case_id` (q1, q2, diagnosis, plan) and accepts real photo uploads. Unhappy paths and the demo script are in `client/README.md`. `POST /__mock/reset` forgets all cases.

## Run tests

With the database running:

```powershell
.venv\Scripts\python -m pytest backend -v
.venv\Scripts\python -m ruff check backend
```

On Linux / macOS use `.venv/bin/python`.
