# DEV ONLY: drops the database, recreates it and runs "alembic upgrade head".
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')

function Invoke-Compose {
    & docker compose @args
    if ($LASTEXITCODE -ne 0) { throw "docker compose failed (exit code $LASTEXITCODE)" }
}

if (-not (Test-Path .env)) { throw 'No .env file. Copy .env.example to .env first.' }
$appEnv = $env:APP_ENV
if (-not $appEnv) {
    $appEnv = (Get-Content .env | Where-Object { $_ -match '^APP_ENV=' }) -replace '^APP_ENV=', ''
}
if ($appEnv -ne 'dev') { throw "Refusing: APP_ENV is '$appEnv', not 'dev'." }

Invoke-Compose up -d --wait db
Invoke-Compose exec -T db sh -ec 'dropdb --if-exists --force -U $POSTGRES_USER $POSTGRES_DB; createdb -U $POSTGRES_USER $POSTGRES_DB'

$python = '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'No .venv found. See One-time setup in README.md.' }
& $python -m alembic -c backend\alembic.ini upgrade head
if ($LASTEXITCODE -ne 0) { throw "alembic upgrade failed (exit code $LASTEXITCODE)" }
Write-Host 'Database recreated and migrated to the latest version.'
