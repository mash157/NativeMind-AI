# NativeMind Cloud Deployment Guide

## Architecture Overview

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

### Desktop Mode (default)
- **Frontend**: React/Vite dev server (localhost:5173)
- **Backend**: FastAPI + SQLite (localhost:8000)
- **AI**: Local Ollama with qwen3:8b + qwen3-vl:4b
- **Storage**: Local filesystem (backend/storage/)
- **Runtime**: Python 3.11+ on Windows/Mac/Linux

### Cloud Mode
- **Frontend**: Vercel (static React build)
- **Backend**: Render (FastAPI + PostgreSQL)
- **AI**: Cloud AI provider (OpenAI-compatible API)
- **Storage**: Local on Render (ephemeral) or cloud storage (future)
- **Runtime**: Python 3.11.x on Render

---

## Python 3.11 Requirement

The NativeMind backend **must** be compatible with Python 3.11.x.

- `runtime.txt` is set to `python-3.11.13`
- Backend Dockerfile uses `python:3.11-slim`
- All dependencies are verified compatible with Python 3.11
- The code uses Python 3.10+ features (PEP 604 union types `X | Y`) which work in 3.11

### Local Python 3.11 Setup

```bash
# Create a Python 3.11 virtual environment
py -3.11 -m venv .venv311

# Activate it
# Windows:
.venv311\Scripts\Activate.ps1
# Mac/Linux:
source .venv311/bin/activate

# Verify
python --version  # Should show Python 3.11.x

# Install dependencies
pip install -r backend/requirements.txt
```

---

## Environment Variables

### Desktop Mode (default)

No configuration needed — works out of the box with defaults.

### Cloud Mode

Set these in your Render dashboard:

| Variable | Required | Description | Example |
|---|---|---|---|
| `ENVIRONMENT` | Yes | Set to `production` | `production` |
| `AI_PROVIDER` | Yes | Set to `cloud` | `cloud` |
| `JWT_SECRET_KEY` | Yes | Strong unique secret | `python -c "import secrets; print(secrets.token_urlsafe(64))"` |
| `DATABASE_URL` | Yes | PostgreSQL connection | Auto-set by Render |
| `CORS_ORIGINS` | Yes | Vercel frontend URL | `["https://your-app.vercel.app"]` |
| `CLOUD_AI_API_KEY` | Yes | Cloud AI API key | Your API key |
| `CLOUD_AI_BASE_URL` | Yes | Cloud AI endpoint | `https://api.openai.com/v1` |
| `CLOUD_AI_MODEL` | No | Text model | `gpt-4o-mini` (default) |
| `CLOUD_AI_VISION_MODEL` | No | Vision model | `gpt-4o-mini` (default) |

For the Vercel frontend, set:

| Variable | Required | Description | Example |
|---|---|---|---|
| `VITE_API_BASE_URL` | Yes | Render backend URL | `https://nativemind-api.onrender.com` |

---

## PostgreSQL Setup

### On Render (Automatic)

When you create a PostgreSQL database in Render and link it to your service, Render automatically sets the `DATABASE_URL` environment variable.

### Locally for Testing

```bash
# Install PostgreSQL locally, then:
createdb nativemind

# Set DATABASE_URL in your .env:
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/nativemind
```

---

## Storage

### Desktop Mode
- Files stored in `backend/storage/`
- Persistent across restarts

### Cloud Mode (Current)
- Files stored on Render's ephemeral filesystem
- **Warning**: Files are lost on redeploy
- Future: Add S3-compatible cloud storage

---

## AI Provider Configuration

### Desktop Mode (Ollama)
```env
AI_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
DEFAULT_MODEL=qwen3:8b
VISION_MODEL=qwen3-vl:4b
```

### Cloud Mode (OpenAI-compatible)
```env
AI_PROVIDER=cloud
CLOUD_AI_API_KEY=sk-your-key-here
CLOUD_AI_BASE_URL=https://api.openai.com/v1
CLOUD_AI_MODEL=gpt-4o-mini
CLOUD_AI_VISION_MODEL=gpt-4o-mini
```

Cloud AI credentials are **server-side only** — never exposed to the frontend.

Supported providers (any OpenAI-compatible API):
- OpenAI (api.openai.com)
- Together AI (api.together.xyz)
- Groq (api.groq.com)
- Anthropic (via OpenAI-compatible proxy)
- Local models via LiteLLM or similar

---

## Render Backend Deployment

### Option A: Using render.yaml (Recommended)

1. Push code to GitHub
2. Go to [render.com](https://render.com)
3. Create a new "Blueprint" from your repo
4. Render will detect `render.yaml` and set up:
   - Web service (FastAPI backend)
   - PostgreSQL database
5. Set additional environment variables in the dashboard:
   - `CORS_ORIGINS` — Your Vercel URL
   - `CLOUD_AI_API_KEY` — Your API key
   - `CLOUD_AI_BASE_URL` — Your AI endpoint
6. Deploy

### Option B: Manual Setup

1. Create a new "Web Service" on Render
2. Connect your GitHub repo
3. Settings:
   - **Runtime**: Python 3.11
   - **Build Command**: `pip install -r backend/requirements.txt`
   - **Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Python Version**: 3.11
4. Create a PostgreSQL database and link it
5. Set environment variables (see table above)
6. Deploy

### Verifying Render Deployment

```bash
# Check health endpoint
curl https://your-app.onrender.com/api/health

# Expected response:
# {"status":"ok","environment":"production","ai_provider":"cloud",...}
```

---

## Vercel Frontend Deployment

### Setup

1. Go to [vercel.com](https://vercel.com)
2. Import your GitHub repo
3. Framework: Vite
4. Root directory: `frontend`
5. Build command: `npm run build`
6. Output directory: `dist`
7. Set environment variable:
   - `VITE_API_BASE_URL` = `https://your-render-app.onrender.com`
8. Deploy

### Vercel Configuration

Vercel automatically handles:
- Static file serving
- SPA routing (index.html fallback)
- HTTPS
- Global CDN

### Custom Domain

After deployment, you can add a custom domain in Vercel's dashboard. Then update:
- `CORS_ORIGINS` on Render to include your custom domain

---

## Connecting Vercel to Render

1. Deploy Render backend → note the URL (e.g., `https://nativemind-api.onrender.com`)
2. Deploy Vercel frontend with `VITE_API_BASE_URL=https://nativemind-api.onrender.com`
3. On Render, set `CORS_ORIGINS=["https://your-vercel-app.vercel.app"]`
4. Test the connection: open your Vercel URL and sign up

---

## CORS Configuration

### Desktop Mode
- Development: localhost origins are automatically included
- No manual configuration needed

### Cloud Mode
- Set `CORS_ORIGINS` to your Vercel frontend URL
- Example: `["https://nativemind.vercel.app"]`
- Never use `["*"]` for authenticated APIs

---

## Production Security Checklist

- [ ] `JWT_SECRET_KEY` is changed from the default
- [ ] `DATABASE_URL` points to PostgreSQL (not SQLite)
- [ ] `CORS_ORIGINS` only includes your Vercel URL
- [ ] `CLOUD_AI_API_KEY` is set and kept secret
- [ ] `ENVIRONMENT=production` is set
- [ ] No secrets are hardcoded in source code
- [ ] No API keys are exposed to the frontend
- [ ] Health endpoint doesn't expose sensitive information
- [ ] Rate limiting is active

---

## Testing Production

### Health Check
```bash
curl https://your-render-url/api/health
```

### Authentication
```bash
# Signup
curl -X POST https://your-render-url/api/auth/signup \
  -H "Content-Type: application/json" \
  -d '{"name":"Test","email":"test@example.com","password":"securepassword123"}'

# Login
curl -X POST https://your-render-url/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"securepassword123"}'
```

### Chat (with token from login)
```bash
curl -X POST https://your-render-url/api/chat \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{"model":"auto","messages":[{"role":"user","content":"Hello!"}]}'
```

---

## Rollback

If something goes wrong:

1. **Render**: Go to your service → "Manual Deploy" → select a previous deployment
2. **Vercel**: Go to your project → "Deployments" → promote a previous deployment
3. **Database**: Render PostgreSQL has automatic backups (paid plans)

---

## Troubleshooting

### "CORS error" in browser
- Check `CORS_ORIGINS` on Render matches your Vercel URL exactly
- Include `https://` and no trailing slash

### "Database connection refused"
- Ensure PostgreSQL is linked to your Render service
- Check `DATABASE_URL` is set correctly

### "AI provider not available"
- Verify `CLOUD_AI_API_KEY` is set
- Verify `CLOUD_AI_BASE_URL` is correct
- Check the API key is valid

### Frontend shows "Could not connect to authentication service"
- Check `VITE_API_BASE_URL` in Vercel environment variables
- Ensure the Render backend is running (check `/api/health`)

### Render service won't start
- Check build logs for dependency issues
- Ensure Python 3.11 is selected
- Verify `requirements.txt` is in the root or correct path

---

## How Desktop and Cloud Modes Coexist

The same codebase supports both modes through environment-based configuration:

| Feature | Desktop | Cloud |
|---|---|---|
| `ENVIRONMENT` | `development` | `production` |
| `AI_PROVIDER` | `ollama` | `cloud` |
| Database | SQLite (local file) | PostgreSQL (managed) |
| Frontend | Vite dev server | Vercel (static) |
| Backend | localhost:8000 | Render (managed) |
| Storage | Local filesystem | Ephemeral / cloud (future) |
| Models | qwen3:8b, qwen3-vl:4b | gpt-4o-mini (configurable) |

**The Windows desktop version is completely unaffected by cloud mode.** The default configuration (`ENVIRONMENT=development`, `AI_PROVIDER=ollama`) keeps everything working locally with Ollama.

---

## DO NOT REMOVE OLLAMA/QWEN YET

The cloud deployment is an **additional** deployment mode, not a replacement.

- Ollama and Qwen models remain required for desktop mode
- The Windows installer, launcher scripts, and offline functionality are unchanged
- Cloud mode is additive — it adds capabilities without removing existing ones
