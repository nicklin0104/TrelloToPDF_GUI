# Build TrelloToPDF_GUI.exe (single file, no console) and copy it to the repo root.
# Requires: pip install pyinstaller customtkinter tkinterdnd2
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

python -m unittest discover -s tests -t .
if ($LASTEXITCODE -ne 0) { throw 'Unit tests failed, build aborted.' }

python -m PyInstaller --noconfirm --onefile --windowed `
    --name TrelloToPDF_GUI `
    --add-data "assets;assets" `
    --collect-data customtkinter `
    --collect-all tkinterdnd2 `
    --exclude-module numpy `
    TrelloToPDF_GUI.py
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed.' }

Copy-Item -Force dist\TrelloToPDF_GUI.exe .\TrelloToPDF_GUI.exe
Write-Host "Built: $(Resolve-Path .\TrelloToPDF_GUI.exe)"
