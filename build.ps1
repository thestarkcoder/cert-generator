# Builds dist\CertGen.exe. Run from the project root: .\build.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path .venv\Scripts\python.exe)) {
    python -m venv .venv
}
$py = ".\.venv\Scripts\python.exe"

& $py -m pip install --quiet -r requirements-dev.txt
if ($LASTEXITCODE -ne 0) { throw "Dependency install failed." }

& $py -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "Tests failed. The .exe was not built." }

& $py -m PyInstaller --noconfirm --onefile --windowed --name CertGen --specpath build --paths "$PSScriptRoot\src" src\certgen\__main__.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed." }

New-Item -ItemType Directory -Force dist\samples, dist\templates | Out-Null
Copy-Item -Force samples\attendees.csv dist\samples
Copy-Item -Recurse -Force templates\* dist\templates
Copy-Item -Force README.md dist\README.md

Get-Item dist\CertGen.exe | Select-Object Name, @{n = "SizeMB"; e = { [math]::Round($_.Length / 1MB, 1) } }
