$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Virtual environment not found at .venv. Create it and install requirements first."
}

$remote = (& git remote get-url origin 2>$null)
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($remote)) {
    throw "No 'origin' remote is configured. Add one before running the daily update."
}

& $python scripts/update_corpus.py
if ($LASTEXITCODE -ne 0) {
    throw "Corpus update failed; nothing was committed."
}

& $python -m pytest -q
if ($LASTEXITCODE -ne 0) {
    throw "Tests failed; nothing was committed."
}

$paths = @(
    "data/source/tunisia_weather_en.pdf",
    "data/source/tunisia_weather_fr.pdf",
    "data/source/tunisia_weather_ar.pdf",
    "data/manifest.json"
)

& git add -- $paths
if ($LASTEXITCODE -ne 0) {
    throw "git add failed."
}

$status = & git status --porcelain -- $paths
if ($LASTEXITCODE -ne 0) {
    throw "git status failed."
}

if (-not $status) {
    Write-Host "No corpus changes to commit."
    exit 0
}

$today = Get-Date -Format "yyyy-MM-dd"
& git commit -m "chore: refresh Tunisia weather corpus $today"
if ($LASTEXITCODE -ne 0) {
    throw "git commit failed."
}

$branch = (& git rev-parse --abbrev-ref HEAD).Trim()
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($branch) -or $branch -eq "HEAD") {
    throw "Could not determine the current branch."
}

& git push -u origin $branch
if ($LASTEXITCODE -ne 0) {
    throw "git push failed. The commit is local and needs to be pushed manually."
}

Write-Host "Corpus updated, committed, and pushed to $branch."
