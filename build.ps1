$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
& $python -m PyInstaller --noconfirm --clean --windowed --onedir --name Slipframe --icon assets\Slipframe.ico --add-data "assets;assets" --add-binary ".venv\Lib\site-packages\cv2_enumerate_cameras.libs\*.dll;cv2_enumerate_cameras.libs" --collect-submodules av --collect-binaries pyvirtualcam --exclude-module tkinter --distpath . slipframe.py
if ($LASTEXITCODE -ne 0) {throw "Build failed"}
& .\package-notices.ps1
