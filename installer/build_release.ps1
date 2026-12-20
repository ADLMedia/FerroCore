# One-command release build script for FerroCore (tests -> PyInstaller -> Windows Setup.exe)
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "[1/4] Running FerroCore test suite..." -ForegroundColor Cyan
$env:QT_QPA_PLATFORM = "offscreen"
$env:QT_QPA_FONTDIR = "C:\Windows\Fonts"
python -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) { throw "Unit tests failed!" }

Write-Host "[2/4] Cleaning previous build artifacts..." -ForegroundColor Cyan
if (Test-Path "$Root\build") { Remove-Item "$Root\build" -Recurse -Force }
if (Test-Path "$Root\dist") { Remove-Item "$Root\dist" -Recurse -Force }
New-Item -ItemType Directory -Force -Path "$Root\release" | Out-Null

Write-Host "[3/4] Building standalone FerroCore.exe via PyInstaller..." -ForegroundColor Cyan
python -m PyInstaller --noconfirm --clean "$Root\installer\ferrocore.spec"
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed!" }

$ExePath = "$Root\dist\FerroCore\FerroCore.exe"
if (-not (Test-Path $ExePath)) { throw "FerroCore.exe not found at $ExePath" }
Write-Host "Built: $ExePath" -ForegroundColor Green

Write-Host "[4/4] Building single-file FerroCore_Setup_v1.0.0.exe..." -ForegroundColor Cyan
$IsccCandidates = @(
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    "C:\Program Files\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
)
$Iscc = $IsccCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $Iscc) {
    $cmd = Get-Command iscc -ErrorAction SilentlyContinue
    if ($cmd) { $Iscc = $cmd.Source }
}

if ($Iscc) {
    & $Iscc "$Root\installer\ferrocore.iss"
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup build failed!" }
} else {
    Write-Host "Inno Setup not installed -> building native .NET 4.8 GUI Setup Wizard..." -ForegroundColor Yellow
    $PayloadZip = "$Root\build\FerroCore_Payload.zip"
    if (Test-Path $PayloadZip) { Remove-Item $PayloadZip -Force }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [System.IO.Compression.ZipFile]::CreateFromDirectory("$Root\dist\FerroCore", $PayloadZip, [System.IO.Compression.CompressionLevel]::Optimal, $false)

    $Csc = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
    $OutSetup = "$Root\release\FerroCore_Setup_v1.0.0.exe"
    & $Csc /nologo /optimize+ /target:winexe /platform:x64 `
        "/out:$OutSetup" `
        "/win32icon:$Root\assets\ferrocore.ico" `
        "/resource:$PayloadZip,FerroCore_Payload.zip" `
        /r:System.Windows.Forms.dll /r:System.Drawing.dll /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll `
        "$Root\installer\FerroCoreSetup.cs"
    if ($LASTEXITCODE -ne 0) { throw "Native Setup.exe compilation failed!" }
}

Write-Host "RELEASE READY: $Root\release\FerroCore_Setup_v1.0.0.exe" -ForegroundColor Green
