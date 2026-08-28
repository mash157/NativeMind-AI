from fastapi import APIRouter

from ..config import settings
from ..services.ai_provider import get_ai_provider

router = APIRouter(prefix="/api", tags=["models"])

# Known models and their types (Ollama-specific names)
OLLAMA_MODELS = {
    "qwen3:8b": {"type": "text", "description": "Fast general AI • Coding • Reasoning • Writing"},
    "qwen3-vl:4b": {"type": "vision", "description": "Vision AI • Images • OCR • Screenshots • Documents"},
}

# Cloud AI model names (configured via env vars)
CLOUD_MODELS = {
    "text": {"description": "Cloud text AI model"},
    "vision": {"description": "Cloud vision AI model"},
}


@router.get("/models")
async def list_models():
    """Get available models with availability status.

    Returns available models for the configured AI provider.
    In cloud mode, returns the configured cloud model names.
    In Ollama mode, returns the known Qwen models with availability checks.
    """
    provider = get_ai_provider()
    installed = await provider.list_models()
    installed_names = {m["name"] for m in installed}

    models = []

    if settings.AI_PROVIDER == "cloud":
        # Cloud mode: return configured cloud models
        text_model = settings.CLOUD_AI_MODEL
        vision_model = settings.CLOUD_AI_VISION_MODEL

        models.append({
            "name": text_model,
            "type": "text",
            "available": text_model in installed_names or bool(installed_names),
            "description": CLOUD_MODELS["text"]["description"],
            "provider": "cloud",
        })
        if vision_model != text_model:
            models.append({
                "name": vision_model,
                "type": "vision",
                "available": vision_model in installed_names or bool(installed_names),
                "description": CLOUD_MODELS["vision"]["description"],
                "provider": "cloud",
            })
    else:
        # Ollama mode: return known Qwen models
        for model_name, info in OLLAMA_MODELS.items():
            available = model_name in installed_names or any(
                installed_name.startswith(model_name.split(":")[0])
                for installed_name in installed_names
            )
            models.append({
                "name": model_name,
                "type": info["type"],
                "available": available,
                "description": info["description"],
                "provider": "ollama",
            })

    return {"models": models}
