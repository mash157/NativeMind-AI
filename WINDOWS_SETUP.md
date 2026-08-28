# NativeMind - Windows Setup Guide

NativeMind is a local-first AI chat application that runs entirely on your Windows PC. No data leaves your machine.

## Requirements

| Software | Version | Purpose |
|----------|---------|---------|
| **Windows** | 10/11 | Operating system |
| **Python** | 3.10+ | Backend server |
| **Node.js** | 18+ | Frontend build tools (optional for end users) |
| **Ollama** | Latest | Local AI runtime |
| **qwen3:8b** | - | Text chat model (required) |
| **qwen3-vl:4b** | - | Image analysis model (recommended) |

## Installation Methods

### Method A: PowerShell Installer (Recommended)

The PowerShell installer provides a guided, automated installation experience.

#### Install
```powershell
# Open PowerShell in the NativeMind directory
.\install-nativemind.ps1

# Or with options:
.\install-nativemind.ps1 -InstallDir "C:\NativeMind"  # Custom location
.\install-nativemind.ps1 -SkipDependencies              # Skip pip install
.\install-nativemind.ps1 -SkipBuild                      # Skip frontend build
.\install-nativemind.ps1 -Force                          # No prompts
```

#### What it does:
1. Detects Windows and PowerShell version
2. Checks Python, Node.js, npm availability
3. Detects Ollama and required models
4. Installs application files
5. Installs Python dependencies
6. Builds production frontend (if Node.js available)
7. Creates Desktop and Start Menu shortcuts
8. Registers with Windows for uninstall support

#### Uninstall
```powershell
# Remove application only (preserves user data)
.\uninstall-nativemind.ps1

# Remove application AND user data
.\uninstall-nativemind.ps1 -RemoveUserData

# Force removal without prompts
.\uninstall-nativemind.ps1 -Force
```

### Method B: Windows GUI Installer (NSIS)

The GUI installer provides a familiar Windows installation wizard.

#### Build the Installer
```bash
# Requires NSIS (https://nsis.sourceforge.io/)
cd installer
makensis nativemind.nsi
# Output: NativeMind-Setup.exe
```

#### Install
1. Download `NativeMind-Setup.exe`
2. Run the installer
3. Choose components:
   - **Core files** (required)
   - **Python dependencies** (requires Python 3.10+)
   - **Production build** (requires Node.js 18+)
4. Desktop and Start Menu shortcuts are created automatically
5. Click "Finish" to launch NativeMind

#### Uninstall
- Via Settings > Apps > Installed apps > NativeMind > Uninstall
- Via Start Menu > NativeMind > Uninstall NativeMind
- Or run the uninstaller directly: `%LOCALAPPDATA%\NativeMind\uninstall.exe`

### Method C: Developer/Portable Installation

For developers who want full control.

```bash
# Clone the repository
git clone <repo-url> NativeMind
cd NativeMind

# Install Python dependencies
cd backend
pip install -r requirements.txt
cd ..

# Install frontend dependencies
cd frontend
npm install
cd ..

# Launch
start-nativemind.bat
```

## Quick Start (One-Click)

**Double-click `start-nativemind.bat`** (or the Desktop/Start Menu shortcut)

The launcher will:
1. Check that Python, Node.js, and curl are available
2. Detect if Ollama is already running
3. Start Ollama if needed
4. Verify required models are installed
5. Start or reuse the FastAPI backend (port 8000)
6. Start or reuse the React frontend (port 5173)
7. Wait for all services to be healthy
8. Open NativeMind in your default browser

```
========================================
       NativeMind - Local AI
========================================

Checking prerequisites...

  [OK] Python 3.11.0
  [OK] v18.17.0
  [OK] npm available
  [OK] curl available

[1/6] Checking Ollama...

  [OK] Ollama running on port 11434

[2/6] Checking required models...

  [OK] qwen3:8b available
  [OK] qwen3-vl:4b available

[3/6] Checking backend...

  [OK] Backend ready on port 8000

[4/6] Checking frontend...

  [OK] Frontend ready on port 5173

[5/6] Final verification...

  [OK] Backend responding
  [OK] Frontend responding
  [OK] Ollama responding

[6/6] Opening NativeMind...

========================================
  NativeMind is ready!
========================================

  Frontend URL: http://localhost:5173
```

## Stopping NativeMind

**Option A:** Press any key in the launcher window.

**Option B:** Double-click `stop-nativemind.bat` (or Start Menu shortcut)

The stop script only kills processes that NativeMind started. It will not stop:
- Ollama (if it was already running before NativeMind)
- Other Python or Node.js applications

## First-Run Setup

On first launch, NativeMind checks for:

- ✓ Ollama detected
- ✓ qwen3:8b installed
- ✓ qwen3-vl:4b installed
- ✓ Backend ready
- ✓ Database ready

If something is missing, clear messages explain what to do.

## Settings: Local AI Status

Open **Settings** (gear icon in the header) to view:

### Local AI Status
- **Ollama**: Running / Not Running
- **qwen3:8b**: Installed / Missing
- **qwen3-vl:4b**: Installed / Missing
- **Backend**: Connected / Unreachable / Error
- **Database**: Available / Error
- **Connection**: Connected / Disconnected

### Actions
- **Refresh**: Force refresh all status indicators
- **Copy Install Command**: One-click copy of model install commands

### Storage
- Total conversations
- Total messages
- Database file size
- Data folder location

### Storage Actions
- **Export All**: Download JSON backup of all conversations
- **Import**: Restore from a NativeMind backup file
- **Clear All**: Permanently delete all conversations (with confirmation)

## Offline Usage

NativeMind works completely offline after initial setup:

- **Frontend** loads from local files
- **Backend** runs locally via FastAPI/Uvicorn
- **AI inference** runs locally via Ollama
- **Database** is local SQLite (no cloud)
- **No telemetry, analytics, or external calls**

To verify offline operation:
1. Disconnect from the internet
2. Start NativeMind
3. All features (chat, search, PDF, images, export) work normally

## Port Configuration

Default ports can be overridden via environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `NATIVEMIND_FRONTEND_PORT` | `5173` | Frontend dev/preview server |
| `NATIVEMIND_BACKEND_PORT` | `8000` | FastAPI backend |
| `OLLAMA_HOST` | `127.0.0.1:11434` | Ollama API address |

Example (in Command Prompt):
```cmd
set NATIVEMIND_FRONTEND_PORT=5180
set NATIVEMIND_BACKEND_PORT=8080
start-nativemind.bat
```

## Logs

Logs are stored in the `logs/` directory:

| File | Content |
|------|---------|
| `logs/launcher.log` | Launcher startup/shutdown events |
| `logs/backend.log` | FastAPI server output |
| `logs/frontend.log` | Vite dev server output |

## Development Mode

In development mode (default), the frontend runs via Vite's dev server with hot reload:

```bash
start-nativemind.bat
```

## Production Mode

For a production-ready setup:

```bash
cd frontend
npm run build
cd ..

set ENVIRONMENT=production
set JWT_SECRET_KEY=your-strong-secret-here
start-nativemind.bat
```

When `ENVIRONMENT=production` and `frontend/dist` exists:
- The backend serves the frontend directly (no separate Node.js server needed)
- Single port (8000) for everything
- No hot reload
- Optimized assets

## Power User Commands

### Start NativeMind
```cmd
start-nativemind.bat
```
Or double-click the Desktop shortcut.

### Stop NativeMind
```cmd
stop-nativemind.bat
```
Or press any key in the launcher window.

### Install Dependencies
```cmd
cd backend
pip install -r requirements.txt
```

### Build Frontend
```cmd
cd frontend
npm install
npm run build
```

### Pull Models
```cmd
ollama pull qwen3:8b
ollama pull qwen3-vl:4b
```

### Check Status
```cmd
curl http://localhost:8000/api/health
```

## Troubleshooting

### "Python not found"
Install Python 3.10+ from https://www.python.org/downloads/ and ensure it's in your PATH.

### "Node.js not found"
Install Node.js 18+ from https://nodejs.org/ and ensure it's in your PATH.

### "Ollama is not installed"
Install Ollama from https://ollama.com/download

### "qwen3:8b not found"
Run: `ollama pull qwen3:8b`

### "qwen3-vl:4b not found"
Run: `ollama pull qwen3-vl:4b`
(Image analysis will be unavailable without this model)

### "Port 8000 is already being used"
Either:
1. Stop the conflicting application, or
2. Set a different port: `set NATIVEMIND_BACKEND_PORT=8080`

### "Backend failed to start"
Check `logs/backend.log` for details. Common issues:
- Missing Python packages: `pip install -r backend/requirements.txt`
- Port conflict: change `NATIVEMIND_BACKEND_PORT`

### "Frontend failed to start"
Check `logs/frontend.log` for details. Common issues:
- Missing npm packages: `cd frontend && npm install`
- Port conflict: change `NATIVEMIND_FRONTEND_PORT`

### PowerShell Execution Policy
If you get an execution policy error:
```powershell
# Run as Administrator
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

### Model errors during chat
Ensure models are loaded:
```bash
ollama list
```

Check model status in **Settings > General > Local AI Status**.

## Data Locations

| Data | Location |
|------|----------|
| Database | `backend/nativemind.db` |
| Document storage | `backend/storage/` |
| Logs | `logs/` |
| Runtime state | `runtime/` |
| Frontend build | `frontend/dist/` |
| User config | `backend/.env` |

## Upgrade Behavior

When upgrading NativeMind:
1. **Application files** are replaced (backend, frontend, scripts)
2. **User data** is preserved (database, storage, config)
3. **Shortcuts** are updated
4. **Registry entries** are updated

Your conversations, documents, and settings remain intact.

## Uninstall Behavior

When uninstalling NativeMind:
1. **Application files** are removed
2. **Shortcuts** are removed
3. **Registry entries** are removed
4. **User data** is PRESERVED by default

To remove data, use the explicit `-RemoveUserData` flag or manually delete the installation directory.

## Ollama Safety

NativeMind will:
- ✓ Detect if Ollama is already running
- ✓ Reuse existing Ollama instance
- ✓ Start Ollama if not running
- ✓ Stop Ollama only if NativeMind started it
- ✓ Leave Ollama running if it was already active

NativeMind will NOT:
- ✗ Uninstall Ollama
- ✗ Delete Qwen models
- ✗ Kill unrelated processes
