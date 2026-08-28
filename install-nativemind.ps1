# ============================================================
#  NativeMind PowerShell Installer
# ============================================================
#
#  Installs NativeMind with:
#  - Prerequisite detection
#  - Safe installation
#  - Desktop shortcuts
#  - Model validation
#
#  Usage:
#    .\install-nativemind.ps1
#    .\install-nativemind.ps1 -InstallDir "C:\NativeMind"
#    .\install-nativemind.ps1 -SkipDependencies
#
# ============================================================

param(
    [string]$InstallDir = "$env:LOCALAPPDATA\NativeMind",
    [switch]$SkipDependencies,
    [switch]$SkipBuild,
    [switch]$Force
)

$ErrorActionPreference = "Stop"
$AppName = "NativeMind"
$AppVersion = "1.0.0"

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

function Test-CommandExists {
    param([string]$Command)
    try {
        $null = Get-Command $Command -ErrorAction Stop
        return $true
    } catch {
        return $false
    }
}

function Get-CommandVersion {
    param([string]$Command)
    try {
        $version = & $Command --version 2>&1 | Select-Object -First 1
        return $version
    } catch {
        return "unknown"
    }
}

function Test-PortInUse {
    param([int]$Port)
    try {
        $conn = New-Object System.Net.Sockets.TcpClient
        $conn.Connect("127.0.0.1", $Port)
        $conn.Close()
        return $true
    } catch {
        return $false
    }
}

function New-Shortcut {
    param(
        [string]$Path,
        [string]$TargetPath,
        [string]$Description = "",
        [string]$IconLocation = ""
    )
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut($Path)
    $shortcut.TargetPath = $TargetPath
    if ($Description) { $shortcut.Description = $Description }
    if ($IconLocation) { $shortcut.IconLocation = $IconLocation }
    $shortcut.Save()
}

# ── Banner ──────────────────────────────────────────────────

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  NativeMind Installer v$AppVersion" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# ── Step 1: Detect OS ──────────────────────────────────────

Write-Host "Step 1: Checking system..." -ForegroundColor Yellow
Write-Host ""

$osInfo = Get-CimInstance Win32_OperatingSystem
Write-Status "Windows $($osInfo.Caption) detected" "Success"
Write-Status "PowerShell $($PSVersionTable.PSVersion)" "Success"
Write-Host ""

# ── Step 2: Detect Python ───────────────────────────────────

Write-Host "Step 2: Checking Python..." -ForegroundColor Yellow
Write-Host ""

$pythonCmd = $null
$pythonVersion = $null

if (Test-CommandExists "python") {
    $pythonCmd = "python"
    $pythonVersion = Get-CommandVersion "python"
} elseif (Test-CommandExists "python3") {
    $pythonCmd = "python3"
    $pythonVersion = Get-CommandVersion "python3"
}

if ($pythonCmd) {
    Write-Status "Python found: $pythonVersion" "Success"
    # Check version is 3.10+
    if ($pythonVersion -match "Python (3\.\d+)") {
        $ver = [version]$Matches[1]
        if ($ver -lt [version]"3.10") {
            Write-Status "Python 3.10+ required (found $pythonVersion)" "Warning"
        }
    }
} else {
    Write-Status "Python not found" "Error"
    Write-Host ""
    Write-Host "  Please install Python 3.10+ from:" -ForegroundColor Yellow
    Write-Host "  https://www.python.org/downloads/" -ForegroundColor Cyan
    Write-Host ""
    exit 1
}
Write-Host ""

# ── Step 3: Detect Node.js ─────────────────────────────────

Write-Host "Step 3: Checking Node.js..." -ForegroundColor Yellow
Write-Host ""

$nodeVersion = $null
if (Test-CommandExists "node") {
    $nodeVersion = Get-CommandVersion "node"
    Write-Status "Node.js found: $nodeVersion" "Success"
} else {
    Write-Status "Node.js not found (optional for development)" "Warning"
    Write-Host "  Install from: https://nodejs.org/" -ForegroundColor Gray
}
Write-Host ""

# ── Step 4: Detect npm ─────────────────────────────────────

$npmAvailable = $false
if (Test-CommandExists "npm") {
    $npmAvailable = $true
    Write-Status "npm available" "Success"
} else {
    Write-Status "npm not found (optional for development)" "Warning"
}
Write-Host ""

# ── Step 5: Detect Ollama ──────────────────────────────────

Write-Host "Step 4: Checking Ollama..." -ForegroundColor Yellow
Write-Host ""

$ollamaRunning = $false
$ollamaInstalled = $false

if (Test-CommandExists "ollama") {
    $ollamaInstalled = $true
    Write-Status "Ollama found" "Success"

    # Check if running
    if (Test-PortInUse 11434) {
        $ollamaRunning = $true
        Write-Status "Ollama is running on port 11434" "Success"
    } else {
        Write-Status "Ollama is installed but not running" "Warning"
        Write-Host "  Start Ollama with: ollama serve" -ForegroundColor Gray
    }
} else {
    Write-Status "Ollama not found" "Error"
    Write-Host ""
    Write-Host "  Ollama is required for NativeMind AI features." -ForegroundColor Yellow
    Write-Host "  Install from: https://ollama.com/download" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "  Continue without Ollama? (y/N): " -NoNewline -ForegroundColor Yellow
    $response = Read-Host
    if ($response -ne "y" -and $response -ne "Y") {
        exit 1
    }
}
Write-Host ""

# ── Step 6: Check Required Models ──────────────────────────

Write-Host "Step 5: Checking AI models..." -ForegroundColor Yellow
Write-Host ""

$qwen3Installed = $false
$qwen3vlInstalled = $false

if ($ollamaRunning) {
    try {
        $tags = & ollama list 2>&1
        if ($tags -match "qwen3:8b") {
            $qwen3Installed = $true
            Write-Status "qwen3:8b installed" "Success"
        } else {
            Write-Status "qwen3:8b missing" "Error"
            Write-Host "  Required for text chat. Install with:" -ForegroundColor Yellow
            Write-Host "    ollama pull qwen3:8b" -ForegroundColor Cyan
        }

        if ($tags -match "qwen3-vl:4b") {
            $qwen3vlInstalled = $true
            Write-Status "qwen3-vl:4b installed" "Success"
        } else {
            Write-Status "qwen3-vl:4b missing (optional)" "Warning"
            Write-Host "  Required for image analysis. Install with:" -ForegroundColor Yellow
            Write-Host "    ollama pull qwen3-vl:4b" -ForegroundColor Cyan
        }
    } catch {
        Write-Status "Could not check models" "Warning"
    }
} else {
    Write-Status "Cannot check models (Ollama not running)" "Warning"
}
Write-Host ""

# ── Step 7: Check Existing Installation ────────────────────

Write-Host "Step 6: Preparing installation..." -ForegroundColor Yellow
Write-Host ""

if (Test-Path $InstallDir) {
    Write-Status "Existing installation found at $InstallDir" "Info"

    # Check for user data
    $dbPath = Join-Path $InstallDir "backend\nativemind.db"
    if (Test-Path $dbPath) {
        $dbSize = (Get-Item $dbPath).Length
        Write-Status "User data detected ($([math]::Round($dbSize/1KB, 1)) KB)" "Info"
    }

    if (-not $Force) {
        Write-Host ""
        Write-Host "  Continue installation? (y/N): " -NoNewline -ForegroundColor Yellow
        $response = Read-Host
        if ($response -ne "y" -and $response -ne "Y") {
            Write-Host "  Installation cancelled." -ForegroundColor Red
            exit 0
        }
    }
} else {
    Write-Status "Fresh installation at $InstallDir" "Info"
}
Write-Host ""

# ── Step 8: Create Installation Directory ──────────────────

Write-Host "Step 7: Installing files..." -ForegroundColor Yellow
Write-Host ""

# Create directories
$dirs = @(
    $InstallDir,
    "$InstallDir\backend",
    "$InstallDir\backend\app",
    "$InstallDir\backend\storage",
    "$InstallDir\frontend",
    "$InstallDir\runtime",
    "$InstallDir\logs"
)

foreach ($dir in $dirs) {
    if (-not (Test-Path $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }
}
Write-Status "Directories created" "Success"

# Copy application files
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path

# Backend files
Copy-Item -Path "$scriptDir\backend\*.py" -Destination "$InstallDir\backend\" -Force -ErrorAction SilentlyContinue
Copy-Item -Path "$scriptDir\backend\requirements.txt" -Destination "$InstallDir\backend\" -Force -ErrorAction SilentlyContinue
Copy-Item -Path "$scriptDir\backend\app\*" -Destination "$InstallDir\backend\app\" -Recurse -Force -ErrorAction SilentlyContinue

# Root files
Copy-Item -Path "$scriptDir\start-nativemind.bat" -Destination "$InstallDir\" -Force -ErrorAction SilentlyContinue
Copy-Item -Path "$scriptDir\stop-nativemind.bat" -Destination "$InstallDir\" -Force -ErrorAction SilentlyContinue
Copy-Item -Path "$scriptDir\README.md" -Destination "$InstallDir\" -Force -ErrorAction SilentlyContinue
Copy-Item -Path "$scriptDir\WINDOWS_SETUP.md" -Destination "$InstallDir\" -Force -ErrorAction SilentlyContinue
Copy-Item -Path "$scriptDir\.env.example" -Destination "$InstallDir\" -Force -ErrorAction SilentlyContinue

Write-Status "Application files copied" "Success"

# ── Step 9: Install Dependencies ───────────────────────────

Write-Host ""
Write-Host "Step 8: Installing dependencies..." -ForegroundColor Yellow
Write-Host ""

if (-not $SkipDependencies) {
    if ($pythonCmd) {
        Write-Status "Installing Python packages..." "Info"
        & $pythonCmd -m pip install -r "$InstallDir\backend\requirements.txt" --quiet 2>&1 | Out-Null
        if ($LASTEXITCODE -eq 0) {
            Write-Status "Python packages installed" "Success"
        } else {
            Write-Status "Python package installation failed" "Warning"
            Write-Host "  Run manually: pip install -r $InstallDir\backend\requirements.txt" -ForegroundColor Gray
        }
    }
} else {
    Write-Status "Skipping dependency installation" "Info"
}
Write-Host ""

# ── Step 10: Build Frontend ────────────────────────────────

Write-Host "Step 9: Building frontend..." -ForegroundColor Yellow
Write-Host ""

if (-not $SkipBuild -and $npmAvailable) {
    Write-Status "Building production frontend..." "Info"
    Push-Location "$InstallDir\frontend"

    # Copy frontend source
    Copy-Item -Path "$scriptDir\frontend\*" -Destination "$InstallDir\frontend\" -Recurse -Force -ErrorAction SilentlyContinue

    & npm install --silent 2>&1 | Out-Null
    & npm run build --silent 2>&1 | Out-Null

    Pop-Location

    if (Test-Path "$InstallDir\frontend\dist\index.html") {
        Write-Status "Frontend built successfully" "Success"
    } else {
        Write-Status "Frontend build failed" "Warning"
        Write-Host "  NativeMind will use development mode" -ForegroundColor Gray
    }
} else {
    Write-Status "Skipping frontend build" "Info"
    if (-not $npmAvailable) {
        Write-Host "  npm not available" -ForegroundColor Gray
    }
}
Write-Host ""

# ── Step 11: Create Shortcuts ──────────────────────────────

Write-Host "Step 10: Creating shortcuts..." -ForegroundColor Yellow
Write-Host ""

# Desktop shortcut
$desktopPath = [Environment]::GetFolderPath("Desktop")
$desktopShortcut = Join-Path $desktopPath "$AppName.lnk"
$batchPath = Join-Path $InstallDir "start-nativemind.bat"

New-Shortcut -Path $desktopShortcut `
    -TargetPath $batchPath `
    -Description "Launch $AppName" `
    -IconLocation "$InstallDir\start-nativemind.bat,0"
Write-Status "Desktop shortcut created" "Success"

# Start Menu shortcuts
$startMenuPath = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"
$startMenuDir = Join-Path $startMenuPath $AppName
if (-not (Test-Path $startMenuDir)) {
    New-Item -ItemType Directory -Path $startMenuDir -Force | Out-Null
}

New-Shortcut -Path (Join-Path $startMenuDir "$AppName.lnk") `
    -TargetPath $batchPath `
    -Description "Launch $AppName" `
    -IconLocation "$InstallDir\start-nativemind.bat,0"

New-Shortcut -Path (Join-Path $startMenuDir "Stop $AppName.lnk") `
    -TargetPath (Join-Path $InstallDir "stop-nativemind.bat") `
    -Description "Stop $AppName services"

New-Shortcut -Path (Join-Path $startMenuDir "Uninstall $AppName.lnk") `
    -TargetPath (Join-Path $InstallDir "uninstall.exe") `
    -Description "Uninstall $AppName"

Write-Status "Start Menu shortcuts created" "Success"
Write-Host ""

# ── Step 12: Register Uninstaller ──────────────────────────

Write-Host "Step 11: Registering application..." -ForegroundColor Yellow
Write-Host ""

$uninstallRegKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\$AppName"
if (-not (Test-Path $uninstallRegKey)) {
    New-Item -Path $uninstallRegKey -Force | Out-Null
}

Set-ItemProperty -Path $uninstallRegKey -Name "DisplayName" -Value $AppName
Set-ItemProperty -Path $uninstallRegKey -Name "DisplayVersion" -Value $AppVersion
Set-ItemProperty -Path $uninstallRegKey -Name "Publisher" -Value "NativeMind"
Set-ItemProperty -Path $uninstallRegKey -Name "InstallLocation" -Value $InstallDir
Set-ItemProperty -Path $uninstallRegKey -Name "UninstallString" -Value "`"$InstallDir\uninstall.exe`""

Write-Status "Application registered in Windows" "Success"
Write-Host ""

# ── Step 13: Summary ───────────────────────────────────────

Write-Host "========================================" -ForegroundColor Green
Write-Host "  Installation Complete!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host ""
Write-Host "  $AppName has been installed to:" -ForegroundColor White
Write-Host "    $InstallDir" -ForegroundColor Cyan
Write-Host ""
Write-Host "  Shortcuts:" -ForegroundColor White
Write-Host "    Desktop: $desktopShortcut" -ForegroundColor Gray
Write-Host "    Start Menu: $startMenuDir" -ForegroundColor Gray
Write-Host ""

if (-not $ollamaInstalled) {
    Write-Host "  [ACTION REQUIRED] Install Ollama:" -ForegroundColor Yellow
    Write-Host "    https://ollama.com/download" -ForegroundColor Cyan
    Write-Host ""
}

if ($ollamaInstalled -and -not $qwen3Installed) {
    Write-Host "  [ACTION REQUIRED] Pull required model:" -ForegroundColor Yellow
    Write-Host "    ollama pull qwen3:8b" -ForegroundColor Cyan
    Write-Host ""
}

if ($ollamaInstalled -and -not $qwen3vlInstalled) {
    Write-Host "  [OPTIONAL] Pull vision model:" -ForegroundColor Yellow
    Write-Host "    ollama pull qwen3-vl:4b" -ForegroundColor Cyan
    Write-Host ""
}

Write-Host "  To launch NativeMind:" -ForegroundColor White
Write-Host "    Double-click the Desktop shortcut" -ForegroundColor Cyan
Write-Host "    or run: $InstallDir\start-nativemind.bat" -ForegroundColor Cyan
Write-Host ""
Write-Host "========================================" -ForegroundColor Green
