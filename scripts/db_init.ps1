# DEV ONLY: drops the database, recreates it and applies docs/contracts/schema.sql.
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
Invoke-Compose cp docs/contracts/schema.sql db:/tmp/schema.sql
Invoke-Compose exec -T db sh -ec 'dropdb --if-exists --force -U $POSTGRES_USER $POSTGRES_DB; createdb -U $POSTGRES_USER $POSTGRES_DB; psql -v ON_ERROR_STOP=1 -q -U $POSTGRES_USER -d $POSTGRES_DB -f /tmp/schema.sql'
Write-Host 'Database recreated and schema applied.'
