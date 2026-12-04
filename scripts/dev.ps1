$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $Root "backend"
$FrontendDir = Join-Path $Root "frontend"

Write-Host "Starting ClimateIQ FastAPI Backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
$backendProc = Start-Process -FilePath (Join-Path $BackendDir ".venv\Scripts\uvicorn.exe") `
  -ArgumentList "app.main:app", "--host", "127.0.0.1", "--port", "8000", "--reload" `
  -WorkingDirectory $BackendDir `
  -PassThru

Write-Host "Starting ClimateIQ Frontend on http://localhost:3000 ..." -ForegroundColor Cyan
$frontendProc = Start-Process -FilePath "npm.cmd" `
  -ArgumentList "run", "dev", "--", "--port", "3000", "--host" `
  -WorkingDirectory $FrontendDir `
  -PassThru

Write-Host "ClimateIQ running! Press Ctrl+C or stop processes to exit." -ForegroundColor Green
Write-Host "  Frontend: http://localhost:3000"
Write-Host "  Backend API Docs: http://localhost:8000/docs"

try {
  Wait-Process -Id $backendProc.Id, $frontendProc.Id
} finally {
  Stop-Process -Id $backendProc.Id -ErrorAction SilentlyContinue
  Stop-Process -Id $frontendProc.Id -ErrorAction SilentlyContinue
}
