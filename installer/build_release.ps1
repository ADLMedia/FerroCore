# One-command release build script for FerroCore (tests -> PyInstaller -> Windows Setup.exe + SHA256SUMS.txt)
param(
    [string]$Version = "",
    [ValidateSet("Auto", "Native", "Inno")]
    [string]$InstallerType = "Auto",
    [switch]$SkipTests
)

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if ([string]::IsNullOrWhiteSpace($Version)) {
    $InitText = Get-Content -Path "$Root\src\ferrocore\__init__.py" -Raw
    if ($InitText -match '__version__\s*=\s*"([^"]+)"') {
        $Version = $Matches[1]
    } else {
        throw "Could not determine version from src\ferrocore\__init__.py"
    }
}
$Version = $Version.Trim().TrimStart("v")

if (-not $SkipTests) {
    Write-Host "[1/4] Running FerroCore test suite (v$Version)..." -ForegroundColor Cyan
    $env:QT_QPA_PLATFORM = "offscreen"
    $env:QT_QPA_FONTDIR = "C:\Windows\Fonts"
    python -m unittest discover -s tests -v
    if ($LASTEXITCODE -ne 0) { throw "Unit tests failed!" }
} else {
    Write-Host "[1/4] Skipping unit tests (-SkipTests specified)." -ForegroundColor DarkGray
}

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

$SetupFileName = "FerroCore_Setup_v$Version.exe"
$OutSetup = "$Root\release\$SetupFileName"
Write-Host "[4/4] Building single-file $SetupFileName (mode: $InstallerType)..." -ForegroundColor Cyan

$Iscc = $null
if ($InstallerType -ne "Native") {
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
    if ($Iscc -and $InstallerType -eq "Auto") {
        $TurkishIsl = Join-Path (Split-Path -Parent $Iscc) "Languages\Turkish.isl"
        if (-not (Test-Path $TurkishIsl)) {
            Write-Host "Inno Setup found without Turkish.isl -> falling back to native .NET 4.8 GUI Setup Wizard..." -ForegroundColor Yellow
            $Iscc = $null
        }
    }
}

if ($InstallerType -eq "Inno" -and -not $Iscc) {
    throw "Inno Setup (ISCC.exe) requested via -InstallerType Inno, but ISCC.exe was not found."
}

if ($Iscc) {
    & $Iscc "/DMyAppVersion=$Version" "$Root\installer\ferrocore.iss"
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup build failed!" }
} else {
    Write-Host "Building native .NET 4.8 zero-admin GUI Setup Wizard..." -ForegroundColor Yellow
    $PayloadZip = "$Root\build\FerroCore_Payload.zip"
    if (Test-Path $PayloadZip) { Remove-Item $PayloadZip -Force }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [System.IO.Compression.ZipFile]::CreateFromDirectory("$Root\dist\FerroCore", $PayloadZip, [System.IO.Compression.CompressionLevel]::Optimal, $false)

    $Csc = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
    if (-not (Test-Path $Csc)) { throw ".NET 4.8 compiler not found at $Csc" }
    & $Csc /nologo /optimize+ /target:winexe /platform:x64 `
        "/out:$OutSetup" `
        "/win32icon:$Root\assets\ferrocore.ico" `
        "/resource:$PayloadZip,FerroCore_Payload.zip" `
        /r:System.Windows.Forms.dll /r:System.Drawing.dll /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll `
        "$Root\installer\FerroCoreSetup.cs"
    if ($LASTEXITCODE -ne 0) { throw "Native Setup.exe compilation failed!" }
}

if (-not (Test-Path $OutSetup)) { throw "Expected installer not found at $OutSetup" }

$Hash = (Get-FileHash -Path $OutSetup -Algorithm SHA256).Hash
$SumsPath = "$Root\release\SHA256SUMS.txt"
[System.IO.File]::WriteAllText($SumsPath, "$Hash  $SetupFileName`n", (New-Object System.Text.UTF8Encoding($false)))

Write-Host "RELEASE READY: $OutSetup" -ForegroundColor Green
Write-Host "SHA-256:       $Hash" -ForegroundColor Green
Write-Host "CHECKSUMS:     $SumsPath" -ForegroundColor Green
