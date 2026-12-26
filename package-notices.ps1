$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
Copy-Item -LiteralPath 'README.md' -Destination 'Slipframe\Quick start.md' -Force
New-Item -ItemType Directory -Force -Path 'Slipframe\docs' | Out-Null
Copy-Item -LiteralPath 'docs\slipframe.png' -Destination 'Slipframe\docs\slipframe.png' -Force
$destination = New-Item -ItemType Directory -Force -Path 'Slipframe\_internal\licenses'
$dependencies = Get-ChildItem -LiteralPath '.venv\Lib\site-packages' -Filter '*.dist-info' |
    Where-Object { $_.Name -match '^(av|numpy|pyvirtualcam|cv2_enumerate_cameras|opencv_python_headless|shiboken6|pyside6_essentials)-' }
foreach ($package in $dependencies) {
    $out = New-Item -Path (Join-Path $destination.FullName $package.BaseName) -ItemType Directory -Force
    Get-ChildItem -LiteralPath $package.FullName -Filter 'LICENSE*' |
        Copy-Item -Destination $out.FullName -Recurse -Force
}
$shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $PSScriptRoot 'Launch Slipframe.lnk'))
$shortcut.TargetPath = Join-Path $PSScriptRoot 'Slipframe\Slipframe.exe'
$shortcut.WorkingDirectory = Join-Path $PSScriptRoot 'Slipframe'
$shortcut.Description = 'Slipframe live datamosh camera'
$shortcut.Save()
