# VoiceCover Studio - production start (serves built frontend).
# Open the app at http://127.0.0.1:8000  (NOT localhost -> hits Docker / 404)
param([string]$Python = "", [int]$Port = 8000)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

# Python: -Python arg > local .venv > (transition) reuse sbv2-test venv
if (-not $Python) {
  $local  = Join-Path $Root ".venv\Scripts\python.exe"
  $legacy = Join-Path (Split-Path -Parent $Root) "sbv2-test\venv\Scripts\python.exe"
  if (Test-Path $local)  { $Python = $local }
  elseif (Test-Path $legacy) { $Python = $legacy; Write-Host "[info] reusing existing venv: $Python" -ForegroundColor Yellow }
  else { throw "Python venv not found. Pass -Python <path-to-python.exe>." }
}

# Build frontend if not built yet
$dist = Join-Path $Root "frontend\dist"
if (-not (Test-Path $dist)) {
  Write-Host "[info] building frontend..." -ForegroundColor Cyan
  Push-Location (Join-Path $Root "frontend")
  npm install
  npm run build
  Pop-Location
}

Write-Host "[ok] http://127.0.0.1:$Port  (use 127.0.0.1, not localhost)" -ForegroundColor Green
& $Python -m uvicorn voicecover.main:app --app-dir (Join-Path $Root "src") --host 127.0.0.1 --port $Port
