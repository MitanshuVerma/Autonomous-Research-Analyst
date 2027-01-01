# Veritas Research demo preflight check (read-only; prints no secrets)
param(
  [string]$ApiBaseUrl = "http://localhost:8000"
)

$ErrorActionPreference = "Continue"
$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")

Write-Host "== Veritas Research Demo Preflight ==" -ForegroundColor Cyan
Write-Host "Repo root: $repoRoot"

Write-Host "`n[1/5] Runtime versions"
node -v
npm -v
python --version

Write-Host "`n[2/5] Frontend lint & typecheck"
npm --prefix (Join-Path $repoRoot "frontend") run lint
npm --prefix (Join-Path $repoRoot "frontend") run typecheck

Write-Host "`n[3/5] Frontend production build"
npm --prefix (Join-Path $repoRoot "frontend") run build

Write-Host "`n[4/5] Python evaluation metric tests"
Push-Location $repoRoot
python -m unittest evaluation/test_calculate_metrics.py
Pop-Location

Write-Host "`n[5/5] Backend health check ($ApiBaseUrl/api/v1/health)"
try {
  $resp = Invoke-RestMethod -Uri "$ApiBaseUrl/api/v1/health" -Method Get -TimeoutSec 5
  Write-Host "Backend reachable:" ($resp | ConvertTo-Json -Compress) -ForegroundColor Green
} catch {
  Write-Host "Backend not reachable at $ApiBaseUrl/api/v1/health (expected if backend is not running yet)." -ForegroundColor Yellow
}

Write-Host "`nPreflight complete." -ForegroundColor Cyan
