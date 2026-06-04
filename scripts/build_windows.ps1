$ErrorActionPreference = "Stop"

python -m pip install -r requirements.txt

python -m PyInstaller `
  --noconfirm `
  --windowed `
  --name TelegramAccountManager `
  --paths src `
  main.py

Write-Host "Build complete: dist\TelegramAccountManager.exe"
