# NativeMind

**Your Intelligence. Anywhere.**

NativeMind is a premium AI chat application with local-first architecture. It connects to Ollama for private AI inference, supports conversation history, document analysis, and works offline.

## Quick Start (Windows)

**Double-click `start-nativemind.bat`** - that's it!

The launcher handles everything: checks prerequisites, starts/reuses services, opens your browser.

See [WINDOWS_SETUP.md](WINDOWS_SETUP.md) for detailed setup instructions.

## Deployment Architecture

NativeMind supports two deployment modes that coexist in the same codebase:

```
                    NativeMind
                        |
              +---------+---------+
              |                   |
        OFFLINE MODE         ONLINE MODE
        (Desktop)            (Cloud)
              |                   |
           Ollama              Vercel
              |                   |
         Qwen models          Render
                                  |
                              Cloud AI
```

### Windows Desktop Mode (default)

```
React/Vite Frontend (localhost:5173)
        |
   FastAPI Backend (localhost:8000)
        |
      Ollama (localhost:11434)
        |
   qwen3:8b + qwen3-vl:4b
```

- **No internet required** after initial setup
- SQLite database (local file)
- Local filesystem storage
- Full offline AI inference

### Cloud Mode

```
Vercel Frontend (static React)
        |
Render FastAPI Backend (Python 3.11)
        |
   PostgreSQL Database
        |
Cloud AI Provider (OpenAI-compatible)
```

- Requires internet
- PostgreSQL database
- Cloud AI provider (server-side only)
- Frontend and backend deployed separately

See [CLOUD_DEPLOYMENT.md](CLOUD_DEPLOYMENT.md) for detailed cloud deployment instructions.

### Python 3.11 Requirement

The backend **must** be compatible with Python 3.11.x for Render deployment.

- `runtime.txt` is set to `python-3.11.13`
- Backend Dockerfile uses `python:3.11-slim`
- All dependencies are verified compatible with Python 3.11

## Architecture

```
React + Vite + JSX          (Frontend)
        ↓
     FastAPI                 (Backend API)
        ↓
      Ollama                 (AI Runtime - desktop mode)
        |
   Cloud AI                  (AI Runtime - cloud mode)
        ↓
   Qwen3 8B / Vision Model  (Local Inference)
```

## Features

- **Premium Chat UI** — Clean, modern AI assistant interface
- **Streaming Responses** — Real-time token-by-token display
- **Multiple Conversations** — Create, switch, rename, delete conversations
- **Search** — Search across titles and message content
- **Dark/Light Theme** — Persistent theme switching
- **Font Size Controls** — Small, Medium, Large typography settings
- **Collapsible Sidebar** — Desktop toggle, mobile drawer
- **Model Selection** — Switch between text and vision models in the composer
- **Image Analysis** — Upload images for vision model analysis
- **PDF Upload** — Document processing and analysis
- **Offline Reading** — IndexedDB-cached conversations available offline
- **PWA-Ready** — Installable web app with service worker support
- **Docker** — Containerized deployment support
- **Mobile-First** — Responsive design from 320px to 1920px+

## Project Structure

```
NativeMind/
├── frontend/          # React + Vite + JavaScript + JSX
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── context/
│   │   ├── hooks/
│   │   ├── styles/
│   │   └── utils/
│   ├── package.json
│   └── vite.config.js
│
├── backend/           # Python + FastAPI + Uvicorn
│   ├── app/
│   │   ├── api/
│   │   ├── services/
│   │   └── schemas/
│   ├── requirements.txt
│   └── Dockerfile
│
├── data/              # Document storage
├── docker-compose.yml
├── .env.example
└── README.md
```

## Local Development

### Prerequisites

- Node.js 18+ and npm
- Python 3.10+ and pip
- Ollama installed and running

### Windows (One-Click)

```bash
# Double-click start-nativemind.bat
# Or from terminal:
start-nativemind.bat
```

### macOS / Linux (Manual)

```bash
# 1. Install Ollama
curl -fsSL https://ollama.com/install.sh | sh

# 2. Pull models
ollama pull qwen3:8b
ollama pull qwen3-vl:4b

# 3. Start backend
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000 &

# 4. Start frontend
cd frontend
npm install
npm run dev
```

Opens at `http://localhost:5173`
API runs at `http://localhost:8000`

## Build Commands

### Frontend Build

```bash
cd frontend
npm run build    # Output: frontend/dist/
```

### Production

```bash
cd frontend
npm run build
```

## Docker

### Full Stack with Docker Compose

```bash
# Start everything
docker-compose up -d

# Pull Ollama models (inside the container)
docker-compose exec ollama ollama pull qwen3:8b

# View logs
docker-compose logs -f

# Stop
docker-compose down
```

### Individual Containers

```bash
# Frontend
cd frontend
docker build -t nativemind-frontend .
docker run -p 3000:80 nativemind-frontend

# Backend
cd backend
docker build -t nativemind-backend .
docker run -p 8000:8000 nativemind-backend
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/health` | Health check with Ollama status |
| GET | `/api/models` | List installed Ollama models |
| POST | `/api/chat` | Stream chat response via SSE |
| POST | `/api/documents/upload` | Upload image or PDF |
| POST | `/api/documents/analyze` | Analyze document with AI |

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama API URL |
| `DEFAULT_MODEL` | `qwen3:8b` | Primary text model |
| `VISION_MODEL` | `qwen3:8b` | Vision/multimodal model |
| `CORS_ORIGINS` | `["http://localhost:5173"]` | Allowed origins |
| `MAX_UPLOAD_SIZE_MB` | `20` | Max file upload size |

### Changing Models

Edit `backend/.env`:

```env
DEFAULT_MODEL=qwen3:8b
VISION_MODEL=qwen3:8b
```

## Windows Desktop Experience

### Installation Methods

| Method | Command | Description |
|--------|---------|-------------|
| **PowerShell** | `install-nativemind.ps1` | Guided CLI installer with prerequisites check |
| **GUI Installer** | `NativeMind-Setup.exe` | Windows wizard with component selection |
| **Developer** | `start-nativemind.bat` | Direct launch from source |

### Features

- **One-click startup** via `start-nativemind.bat` or Desktop shortcut
- **Duplicate prevention** - never creates multiple server instances
- **Process tracking** - only stops processes it started
- **Health checks** - waits for services to be truly ready
- **Production mode** - serves frontend from backend (single port)
- **Configurable ports** via environment variables
- **Clean shutdown** via `stop-nativemind.bat` or Start Menu
- **Desktop/Start Menu shortcuts** - proper Windows shortcuts
- **Uninstaller** - safe removal with user data preservation
- **Local AI Status** - Settings shows Ollama, model, backend, and database status
- **Storage Management** - View counts, size, export/import/clear data
- **First-run Diagnostics** - Clear messages when Ollama or models are missing
- **Refresh Status** - One-click refresh of all status indicators
- **Copy Install Commands** - One-click copy of model install commands

See [WINDOWS_SETUP.md](WINDOWS_SETUP.md) for full details.

### Building the GUI Installer

```bash
# Requires NSIS (https://nsis.sourceforge.io/)
cd installer
makensis nativemind.nsi
# Output: NativeMind-Setup.exe
```

### PowerShell Installation

```powershell
# Install
.\install-nativemind.ps1

# Install with options
.\install-nativemind.ps1 -InstallDir "C:\NativeMind"
.\install-nativemind.ps1 -SkipDependencies
.\install-nativemind.ps1 -Force

# Uninstall (preserves data)
.\uninstall-nativemind.ps1

# Uninstall with data removal
.\uninstall-nativemind.ps1 -RemoveUserData
```

## Offline Support

NativeMind works completely offline after initial setup:

- Frontend loads from local files
- Backend runs locally via FastAPI/Uvicorn
- AI inference runs locally via Ollama
- Database is local SQLite (no cloud)
- No telemetry, analytics, or external calls

AI generation requires Ollama running locally.

## Design System

- **Dark Theme**: Near-black backgrounds with blue/indigo accents
- **Light Theme**: Soft off-white with blue accents
- **Typography**: Inter font family, scalable via Small/Medium/Large
- **Spacing**: Consistent 4px grid system
- **Animations**: Subtle, respects prefers-reduced-motion

## Technology

| Layer | Technology |
|-------|-----------|
| Frontend | React 19, Vite, JavaScript, JSX, CSS |
| Backend | Python 3.11, FastAPI, Uvicorn |
| AI Runtime (Desktop) | Ollama + Qwen3 8B / Qwen3-VL 4B |
| AI Runtime (Cloud) | OpenAI-compatible API (configurable) |
| Database (Desktop) | SQLite (aiosqlite) |
| Database (Cloud) | PostgreSQL (asyncpg) |
| Storage | IndexedDB, localStorage (frontend), filesystem (backend) |
| Deployment | Docker, Render, Vercel |

## License

MIT
