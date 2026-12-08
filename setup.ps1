# Library Management System setup for Windows PowerShell.
# Run from the project folder:  powershell -ExecutionPolicy Bypass -File .\setup.ps1
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

Write-Host "== Library setup =="

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
  Write-Error "Python was not found. Install Python 3.11+ and reopen PowerShell."
}
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
  Write-Error "npm was not found. Install Node.js 20+ and reopen PowerShell."
}

$VenvPython = Join-Path $Root "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
  Write-Host "Creating Python virtualenv..."
  python -m venv (Join-Path $Root "backend\.venv")
}

Write-Host "Installing Python packages..."
& $VenvPython -m pip install --upgrade pip
& $VenvPython -m pip install -r (Join-Path $Root "backend\requirements.txt")

Write-Host "Installing frontend packages..."
Push-Location (Join-Path $Root "frontend")
npm install
Pop-Location

$Settings = Join-Path $Root "config\settings.json"
if (-not (Test-Path $Settings)) {
  Copy-Item (Join-Path $Root "config\settings.example.json") $Settings
  Write-Host "Created config\settings.json"
} else {
  Write-Host "config\settings.json already exists"
}

if (-not (Test-Path (Join-Path $Root ".env"))) {
  Copy-Item (Join-Path $Root ".env.example") (Join-Path $Root ".env")
  Write-Host "Created .env"
}

Write-Host ""
Write-Host "Setup finished."
Write-Host "1. Edit config\settings.json and set databases.lms (host, user, password)."
Write-Host "2. Load the schema into MySQL 8:"
Write-Host "     mysql -u root -p < database\lms.sql"
Write-Host "3. Start the API:"
Write-Host "     backend\.venv\Scripts\python -m uvicorn app.main:app --app-dir backend --reload --port 8000"
Write-Host "4. Start the UI in another terminal:"
Write-Host "     cd frontend; npm run dev"
Write-Host "5. Open http://localhost:5173"
Write-Host "   Admin: admin@library.local / ChangeMe123!  (from config\settings.json admin block)"
