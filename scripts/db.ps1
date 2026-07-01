# VoiceCover - local DB (Docker) helper. Uses docker-compose.local.yml.
# The production DB lives on a separate server (see docker-compose.prod.yml),
# so this Docker DB is LOCAL-ONLY.
# (Keep this file ASCII-only: Windows PowerShell 5.1 reads .ps1 as cp932 on JP Windows.)
#
#   .\scripts\db.ps1 up        start the DB container only
#   .\scripts\db.ps1 down      stop the DB container (data kept)
#   .\scripts\db.ps1 reset     remove DB container + data volume, then recreate
#   .\scripts\db.ps1 logs      follow DB logs
#   .\scripts\db.ps1 psql      open psql inside the DB container
#   .\scripts\db.ps1 migrate   alembic upgrade head (uses local venv)
#   .\scripts\db.ps1 status    compose services status
#
# To run the WHOLE stack (app + frontend + db):
#   docker compose --env-file docker/db/.env -f docker-compose.local.yml up -d
param(
  [Parameter(Position = 0)]
  [ValidateSet("up", "down", "reset", "logs", "psql", "migrate", "status")]
  [string]$Cmd = "up",
  [string]$Python = ""
)
$ErrorActionPreference = "Stop"
$Root    = Split-Path -Parent $PSScriptRoot
$Compose = Join-Path $Root "docker-compose.local.yml"
$EnvFile = Join-Path $Root "docker\db\.env"
$DbDir   = Join-Path $Root "src\voicecover_db"

if (-not (Test-Path $EnvFile)) {
  Write-Host "[!] docker/db/.env not found. Create it first:" -ForegroundColor Yellow
  Write-Host "    Copy-Item docker/db/.env.example docker/db/.env" -ForegroundColor Yellow
  throw "docker/db/.env is required."
}

function Invoke-Compose {
  param([string[]]$Rest)
  & docker compose --env-file $EnvFile -f $Compose @Rest
  if ($LASTEXITCODE -ne 0) { throw "docker compose failed (exit $LASTEXITCODE)." }
}

function Get-EnvValue {
  param([string]$Key, [string]$Default)
  $line = Select-String -Path $EnvFile -Pattern "^\s*$Key=(.+)$" | Select-Object -First 1
  if ($line) { return $line.Matches.Groups[1].Value.Trim() }
  return $Default
}

switch ($Cmd) {
  "up" {
    Invoke-Compose @("up", "-d", "db")
    Write-Host ("[ok] PostgreSQL up on 127.0.0.1:" + (Get-EnvValue 'POSTGRES_PORT' '5432')) -ForegroundColor Green
    Write-Host "     next: .\scripts\db.ps1 migrate" -ForegroundColor Cyan
  }
  "down"   { Invoke-Compose @("stop", "db") }
  "reset"  {
    Write-Host "[!] removing DB container and data volume" -ForegroundColor Yellow
    Invoke-Compose @("rm", "-sf", "db")
    docker volume rm voicecover_pgdata 2>$null | Out-Null
    Invoke-Compose @("up", "-d", "db")
    Write-Host "[ok] recreated. run: .\scripts\db.ps1 migrate" -ForegroundColor Green
  }
  "logs"   { Invoke-Compose @("logs", "-f", "db") }
  "status" { Invoke-Compose @("ps") }
  "psql"   {
    $u = Get-EnvValue "POSTGRES_USER" "voicecover"
    $d = Get-EnvValue "POSTGRES_DB"   "voicecover"
    Invoke-Compose @("exec", "db", "psql", "-U", $u, "-d", $d)
  }
  "migrate" {
    if (-not $Python) {
      $local  = Join-Path $Root ".venv\Scripts\python.exe"
      $legacy = Join-Path (Split-Path -Parent $Root) "sbv2-test\venv\Scripts\python.exe"
      if (Test-Path $local)      { $Python = $local }
      elseif (Test-Path $legacy) { $Python = $legacy; Write-Host "[info] reusing venv: $Python" -ForegroundColor Yellow }
      else { throw "Python venv not found. Pass -Python <python.exe>." }
    }
    if (-not (Test-Path (Join-Path $DbDir ".env"))) {
      throw "src/voicecover_db/.env not found. Copy .env.example and set the same password as docker/db/.env."
    }
    Push-Location $DbDir
    try { & $Python -m alembic upgrade head }
    finally { Pop-Location }
    if ($LASTEXITCODE -ne 0) { throw "alembic failed (exit $LASTEXITCODE)." }
    Write-Host "[ok] migration applied." -ForegroundColor Green
  }
}
