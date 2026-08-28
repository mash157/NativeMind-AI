# ============================================================
#  NativeMind PowerShell Uninstaller
# ============================================================
#
#  Removes NativeMind application files while preserving user data.
#
#  Usage:
#    .\uninstall-nativemind.ps1
#    .\uninstall-nativemind.ps1 -RemoveUserData
#    .\uninstall-nativemind.ps1 -Force
#
#  User data (conversations, database, storage) is preserved
#  unless -RemoveUserData is explicitly specified.
#
# ============================================================

param(
    [switch]$RemoveUserData,
    [switch]$Force
)

$ErrorActionPreference = "Stop"
$AppName = "NativeMind"

# ── Helper Functions ────────────────────────────────────────

function Write-Status {
    param([string]$Message, [string]$Type = "Info")
    switch ($Type) {
        "Success" { Write-Host "  [OK] $Message" -ForegroundColor Green }
        "Warning" { Write-Host "  [!!] $Message" -ForegroundColor Yellow }
        "Error"   { Write-Host "  [XX] $Message" -ForegroundColor Red }
        "Info"    { Write-Host "  [..] $Message" -ForegroundColor Cyan }
        default   { Write-Host "  $Message" }
    }
}

# ── Banner ──────────────────────────────────────────────────

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  NativeMind Uninstaller" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# ── Step 1: Find Installation ──────────────────────────────

Write-Host "Step 1: Finding NativeMind installation..." -ForegroundColor Yellow
Write-Host ""

# Check registry for install location
$installDir = $null
$regKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\$AppName"
if (Test-Path $regKey) {
    $installDir = (Get-ItemProperty -Path $regKey -Name "InstallLocation" -ErrorAction SilentlyContinue).InstallLocation
}

# Fallback to common locations
if (-not $installDir -or -not (Test-Path $installDir)) {
    $possiblePaths = @(
        "$env:LOCALAPPDATA\$AppName",
        "$env:PROGRAMFILES\$AppName",
        "${env:PROGRAMFILES(X86)}\$AppName",
        "$env:USERPROFILE\$AppName"
    )

    foreach ($path in $possiblePaths) {
        if (Test-Path $path) {
            $installDir = $path
            break
        }
    }
}

if (-not $installDir -or -not (Test-Path $installDir)) {
    Write-Status "NativeMind installation not found" "Error"
    Write-Host ""
    Write-Host "  Searched locations:" -ForegroundColor Yellow
    Write-Host "    $env:LOCALAPPDATA\$AppName" -ForegroundColor Gray
    Write-Host "    $env:PROGRAMFILES\$AppName" -ForegroundColor Gray
    Write-Host "    ${env:PROGRAMFILES(X86)}\$AppName" -ForegroundColor Gray
    Write-Host ""
    exit 1
}

Write-Status "Found at: $installDir" "Success"
Write-Host ""

# ── Step 2: Check User Data ────────────────────────────────

Write-Host "Step 2: Checking user data..." -ForegroundColor Yellow
Write-Host ""

$dbPath = Join-Path $installDir "backend\nativemind.db"
$storagePath = Join-Path $installDir "backend\storage"
$envPath = Join-Path $installDir "backend\.env"

$hasUserData = $false
if (Test-Path $dbPath) {
    $hasUserData = $true
    $dbSize = (Get-Item $dbPath).Length
    Write-Status "Database found ($([math]::Round($dbSize/1KB, 1)) KB)" "Info"
}

if (Test-Path $storagePath) {
    $hasUserData = $true
    $storageItems = (Get-ChildItem $storagePath -Recurse -File -ErrorAction SilentlyContinue).Count
    Write-Status "Storage contains $storageItems files" "Info"
}

if ($hasUserData) {
    Write-Host ""
    Write-Host "  Your data includes:" -ForegroundColor Yellow
    Write-Host "    - Conversations and messages" -ForegroundColor Gray
    Write-Host "    - Uploaded files and documents" -ForegroundColor Gray
    if (Test-Path $envPath) {
        Write-Host "    - Configuration settings" -ForegroundColor Gray
    }
}
Write-Host ""

# ── Step 3: Confirmation ──────────────────────────────────

Write-Host "Step 3: Confirmation..." -ForegroundColor Yellow
Write-Host ""

if (-not $Force) {
    Write-Host "  Remove NativeMind application files?" -ForegroundColor White
    Write-Host "  (User data will be preserved unless -RemoveUserData is specified)" -ForegroundColor Gray
    Write-Host ""
    Write-Host "  Continue? (y/N): " -NoNewline -ForegroundColor Yellow
    $response = Read-Host
    if ($response -ne "y" -and $response -ne "Y") {
        Write-Host ""
        Write-Host "  Uninstall cancelled." -ForegroundColor Red
        exit 0
    }
}
Write-Host ""

# ── Step 4: Remove Shortcuts ──────────────────────────────

Write-Host "Step 4: Removing shortcuts..." -ForegroundColor Yellow
Write-Host ""

# Desktop shortcut
$desktopPath = [Environment]::GetFolderPath("Desktop")
$desktopShortcut = Join-Path $desktopPath "$AppName.lnk"
if (Test-Path $desktopShortcut) {
    Remove-Item $desktopShortcut -Force
    Write-Status "Desktop shortcut removed" "Success"
}

# Start Menu shortcuts
$startMenuPath = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\$AppName"
if (Test-Path $startMenuPath) {
    Remove-Item $startMenuPath -Recurse -Force
    Write-Status "Start Menu shortcuts removed" "Success"
}
Write-Host ""

# ── Step 5: Remove Registry ───────────────────────────────

Write-Host "Step 5: Removing registry entries..." -ForegroundColor Yellow
Write-Host ""

$uninstallRegKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\$AppName"
if (Test-Path $uninstallRegKey) {
    Remove-Item $uninstallRegKey -Force
    Write-Status "Uninstall registry entry removed" "Success"
}

$appRegKey = "HKCU:\Software\$AppName"
if (Test-Path $appRegKey) {
    Remove-Item $appRegKey -Recurse -Force
    Write-Status "Application registry entry removed" "Success"
}
Write-Host ""

# ── Step 6: Remove Application Files ──────────────────────

Write-Host "Step 6: Removing application files..." -ForegroundColor Yellow
Write-Host ""

# Remove backend application code (not user data)
$backendAppPath = Join-Path $installDir "backend\app"
if (Test-Path $backendAppPath) {
    Remove-Item $backendAppPath -Recurse -Force
    Write-Status "Backend application code removed" "Success"
}

# Remove Python cache
$pycachePath = Join-Path $installDir "backend\__pycache__"
if (Test-Path $pycachePath) {
    Remove-Item $pycachePath -Recurse -Force
}

# Remove Python files
Get-ChildItem (Join-Path $installDir "backend\*.py") -ErrorAction SilentlyContinue | Remove-Item -Force
Get-ChildItem (Join-Path $installDir "backend\*.pyc") -ErrorAction SilentlyContinue | Remove-Item -Force
Remove-Item (Join-Path $installDir "backend\requirements.txt") -Force -ErrorAction SilentlyContinue

# Remove frontend files
$frontendSrc = Join-Path $installDir "frontend\src"
if (Test-Path $frontendSrc) {
    Remove-Item $frontendSrc -Recurse -Force
    Write-Status "Frontend source removed" "Success"
}

$frontendModules = Join-Path $installDir "frontend\node_modules"
if (Test-Path $frontendModules) {
    Remove-Item $frontendModules -Recurse -Force
}

$frontendDist = Join-Path $installDir "frontend\dist"
if (Test-Path $frontendDist) {
    Remove-Item $frontendDist -Recurse -Force
}

Get-ChildItem (Join-Path $installDir "frontend\*.json") -ErrorAction SilentlyContinue | Remove-Item -Force
Get-ChildItem (Join-Path $installDir "frontend\*.js") -ErrorAction SilentlyContinue | Remove-Item -Force
Get-ChildItem (Join-Path $installDir "frontend\*.html") -ErrorAction SilentlyContinue | Remove-Item -Force

# Remove root files
Remove-Item (Join-Path $installDir "start-nativemind.bat") -Force -ErrorAction SilentlyContinue
Remove-Item (Join-Path $installDir "stop-nativemind.bat") -Force -ErrorAction SilentlyContinue
Remove-Item (Join-Path $installDir "README.md") -Force -ErrorAction SilentlyContinue
Remove-Item (Join-Path $installDir "WINDOWS_SETUP.md") -Force -ErrorAction SilentlyContinue
Remove-Item (Join-Path $installDir ".env.example") -Force -ErrorAction SilentlyContinue
Remove-Item (Join-Path $installDir "uninstall.exe") -Force -ErrorAction SilentlyContinue

# Remove empty directories
$emptyDirs = @(
    "backend",
    "frontend",
    "logs",
    "runtime"
)

foreach ($dir in $emptyDirs) {
    $dirPath = Join-Path $installDir $dir
    if (Test-Path $dirPath) {
        $items = (Get-ChildItem $dirPath -ErrorAction SilentlyContinue).Count
        if ($items -eq 0) {
            Remove-Item $dirPath -Force
        }
    }
}

Write-Status "Application files removed" "Success"
Write-Host ""

# ── Step 7: Handle User Data ──────────────────────────────

Write-Host "Step 7: User data..." -ForegroundColor Yellow
Write-Host ""

if ($hasUserData) {
    if ($RemoveUserData) {
        Write-Host "  WARNING: This will permanently delete:" -ForegroundColor Red
        Write-Host "    - All conversations and messages" -ForegroundColor Red
        Write-Host "    - All uploaded files" -ForegroundColor Red
        if (Test-Path $envPath) {
            Write-Host "    - Configuration settings" -ForegroundColor Red
        }
        Write-Host ""

        if (-not $Force) {
            Write-Host "  Are you sure? This cannot be undone. (y/N): " -NoNewline -ForegroundColor Red
            $response = Read-Host
            if ($response -ne "y" -and $response -ne "Y") {
                Write-Host "  User data preserved." -ForegroundColor Green
            } else {
                if (Test-Path $dbPath) { Remove-Item $dbPath -Force }
                Get-ChildItem (Join-Path $installDir "backend\*.db") -ErrorAction SilentlyContinue | Remove-Item -Force
                if (Test-Path $storagePath) { Remove-Item $storagePath -Recurse -Force }
                if (Test-Path $envPath) { Remove-Item $envPath -Force }
                Write-Status "User data removed" "Success"
            }
        } else {
            if (Test-Path $dbPath) { Remove-Item $dbPath -Force }
            Get-ChildItem (Join-Path $installDir "backend\*.db") -ErrorAction SilentlyContinue | Remove-Item -Force
            if (Test-Path $storagePath) { Remove-Item $storagePath -Recurse -Force }
            if (Test-Path $envPath) { Remove-Item $envPath -Force }
            Write-Status "User data removed" "Success"
        }
    } else {
        Write-Status "User data PRESERVED at:" "Success"
        if (Test-Path $dbPath) {
            Write-Host "    Database: $dbPath" -ForegroundColor Gray
        }
        if (Test-Path $storagePath) {
            Write-Host "    Storage:  $storagePath" -ForegroundColor Gray
        }
        Write-Host ""
        Write-Host "  To remove data later, run:" -ForegroundColor Yellow
        Write-Host "    .\uninstall-nativemind.ps1 -RemoveUserData" -ForegroundColor Cyan
    }
} else {
    Write-Status "No user data found" "Info"
}
Write-Host ""

# ── Step 8: Try to Remove Parent Directory ─────────────────

$remainingItems = (Get-ChildItem $installDir -ErrorAction SilentlyContinue).Count
if ($remainingItems -eq 0) {
    Remove-Item $installDir -Force -ErrorAction SilentlyContinue
    Write-Status "Installation directory removed" "Success"
} else {
    Write-Status "Data directory preserved (contains user data)" "Info"
    Write-Host "    $installDir" -ForegroundColor Gray
}
Write-Host ""

# ── Summary ────────────────────────────────────────────────

Write-Host "========================================" -ForegroundColor Green
Write-Host "  NativeMind Uninstalled" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host ""

if ($hasUserData -and -not $RemoveUserData) {
    Write-Host "  Your data has been preserved." -ForegroundColor Yellow
    Write-Host "  To reinstall NativeMind later, your conversations" -ForegroundColor Gray
    Write-Host "  will be restored automatically." -ForegroundColor Gray
    Write-Host ""
    Write-Host "  To remove all data:" -ForegroundColor Yellow
    Write-Host "    .\uninstall-nativemind.ps1 -RemoveUserData" -ForegroundColor Cyan
    Write-Host ""
}

Write-Host "  NativeMind has been removed from:" -ForegroundColor White
Write-Host "    $installDir" -ForegroundColor Gray
Write-Host ""
Write-Host "  Note: Ollama and Qwen models were NOT removed." -ForegroundColor Gray
Write-Host "  They remain on your system for other applications." -ForegroundColor Gray
Write-Host ""
