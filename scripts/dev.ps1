# VoiceCover Studio - dev mode (backend with --reload).
# Run the frontend separately:  cd frontend ; npm run dev   (Vite proxies /api to :8000)
param([string]$Python = "", [int]$Port = 8000)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

if (-not $Python) {
  $local  = Join-Path $Root ".venv\Scripts\python.exe"
  $legacy = Join-Path (Split-Path -Parent $Root) "sbv2-test\venv\Scripts\python.exe"
  if (Test-Path $local)  { $Python = $local }
  elseif (Test-Path $legacy) { $Python = $legacy }
  else { throw "Python venv not found. Pass -Python <path-to-python.exe>." }
}

Write-Host "[dev] backend reload on :$Port . In another terminal: cd frontend ; npm run dev" -ForegroundColor Cyan
& $Python -m uvicorn voicecover.main:app --app-dir (Join-Path $Root "src") --reload --host 127.0.0.1 --port $Port
