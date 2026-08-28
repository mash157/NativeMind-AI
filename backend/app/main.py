import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.responses import FileResponse

from .config import settings
from .database import init_db
from .api import chat as chat_api
from .api import models as models_api
from .api import documents as documents_api
from .api import conversations as conversations_api
from .api import system as system_api
from .auth import auth_router
from .middleware.security import RateLimitMiddleware, SecurityHeadersMiddleware

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown lifecycle."""
    # ── Startup ──
    logger.info("Initializing database …")
    await init_db()
    logger.info("Database ready")
    logger.info("AI provider: %s", settings.AI_PROVIDER)
    yield
    # ── Shutdown ──


app = FastAPI(
    title="NativeMind API",
    description="Your Intelligence. Anywhere.",
    version="1.0.0",
    lifespan=lifespan,
)

# Security headers (added first, so they wrap all responses)
app.add_middleware(SecurityHeadersMiddleware)

# Rate limiting
app.add_middleware(RateLimitMiddleware, settings=settings)

# CORS — explicit origins (no wildcard with credentials)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(auth_router)
app.include_router(chat_api.router)
app.include_router(models_api.router)
app.include_router(documents_api.router)
app.include_router(conversations_api.router)
app.include_router(system_api.router)

# ── Production static file serving ───────────────────────────
# When running in desktop production mode and the frontend has been built,
# serve the dist files directly from the backend.
# In cloud mode, Vercel serves the frontend separately.
FRONTEND_DIST = os.path.join(os.path.dirname(__file__), "..", "..", "..", "frontend", "dist")

if settings.ENVIRONMENT == "production" and settings.AI_PROVIDER == "ollama" and os.path.isdir(FRONTEND_DIST):
    # Desktop production mode: serve built frontend from backend
    _assets_dir = os.path.join(FRONTEND_DIST, "assets")
    if os.path.isdir(_assets_dir):
        app.mount("/assets", StaticFiles(directory=_assets_dir), name="static-assets")

    _public_dir = os.path.join(FRONTEND_DIST, "..", "public")
    if os.path.isdir(_public_dir):
        app.mount("/favicon.svg", StaticFiles(directory=_public_dir, html=True), name="favicon")

    @app.get("/{full_path:path}")
    async def serve_frontend(full_path: str):
        """Serve the React SPA. All non-API routes return index.html."""
        file_path = os.path.join(FRONTEND_DIST, full_path)
        if full_path and os.path.isfile(file_path):
            return FileResponse(file_path)
        return FileResponse(os.path.join(FRONTEND_DIST, "index.html"))


@app.get("/api/health")
async def health_check():
    """Health check that verifies AI provider is reachable and lists available models.

    In cloud mode, checks the cloud AI provider.
    In desktop mode, checks Ollama and specific Qwen models.
    """
    from .services.ai_provider import get_ai_provider
    provider = get_ai_provider()
    provider_ok = await provider.is_available()
    models = []
    if provider_ok:
        models = await provider.list_models()

    installed_names = [m["name"] for m in models]

    result = {
        "status": "ok",
        "environment": settings.ENVIRONMENT,
        "ai_provider": settings.AI_PROVIDER,
        "models": models,
    }

    # Desktop-specific model checks
    if settings.AI_PROVIDER == "ollama":
        qwen3_8b = any("qwen3:8b" in n or ("qwen3" in n and "vl" not in n) for n in installed_names)
        qwen3_vl_4b = any("qwen3-vl" in n for n in installed_names)
        result["ollama"] = provider_ok
        result["qwen3_8b"] = qwen3_8b
        result["qwen3_vl_4b"] = qwen3_vl_4b
    else:
        result["cloud_ai"] = provider_ok

    return result
