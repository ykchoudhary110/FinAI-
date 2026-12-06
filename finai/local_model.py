from __future__ import annotations

import json
import urllib.error
import urllib.request


def list_models() -> list[str]:
    try:
        request = urllib.request.Request("http://127.0.0.1:11434/api/tags", method="GET")
        with urllib.request.urlopen(request, timeout=2) as response:
            return [item.get("name", "") for item in json.load(response).get("models", []) if item.get("name")]
    except Exception:
        return []


def active_model(preferred: str = "qwen2.5:1.5b") -> str | None:
    models = list_models()
    if not models:
        return None
    if preferred in models:
        return preferred
    for fallback in ("qwen2.5:1.5b", "qwen2.5:0.5b", "qwen2.5:3b"):
        if fallback in models:
            return fallback
    return models[0]


def status(model: str = "qwen2.5:1.5b") -> tuple[bool, str]:
    models = list_models()
    if not models:
        return False, "Ollama is not running; deterministic + Offline RAG mode is active"
    chosen = active_model(model)
    return True, f"Ollama active locally ({chosen})"


def generate(prompt: str, system: str = "", model: str | None = None, timeout: int = 25) -> str | None:
    """Generate a grounded response from local Ollama if available."""
    chosen = model or active_model()
    if not chosen:
        return None
    try:
        payload = json.dumps({
            "model": chosen,
            "prompt": prompt,
            "system": system,
            "stream": False,
            "options": {"temperature": 0.2, "num_ctx": 1536, "num_predict": 260},
        }).encode()
        req = urllib.request.Request(
            "http://127.0.0.1:11434/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.load(resp).get("response", "").strip() or None
    except Exception:
        return None
