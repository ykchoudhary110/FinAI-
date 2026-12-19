from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import time
from typing import Any
import urllib.error
import urllib.parse
import urllib.request

OLLAMA_BASE_URL = "http://127.0.0.1:11434"
OLLAMA_PREFERRED_MODELS = ("qwen2.5:1.5b", "qwen2.5:0.5b", "qwen2.5:3b")

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"
GEMINI_PREFERRED_MODELS = (
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3-flash-preview",
    "gemini-2.5-flash-lite",
    "gemini-2.5-flash",
)
_GEMINI_SKIP_SUBSTRINGS = (
    "tts",
    "image",
    "embedding",
    "aqa",
    "bisect",
    "learnlm",
    "robotics",
    "computer-use",
    "customtools",
    "deep-research",
    "live",
    "veo",
    "imagen",
    "lyria",
    "-pro",
    "ultra",
    "carbon",
    "argon",
    "neon",
)
_GEMINI_CACHE_TTL_SECONDS = 300.0
_OLLAMA_CACHE_TTL_SECONDS = 10.0
_GEMINI_MODEL_CACHE: dict[str, Any] = {
    "key_hash": "",
    "fetched_at": 0.0,
    "models": [],
    "auth_error": None,
    "active_model": None,
}
_OLLAMA_TAG_CACHE: dict[str, Any] = {
    "fetched_at": 0.0,
    "models": [],
}


def reset_runtime_cache() -> None:
    """Clear cached model discovery state (useful for tests or key rotation)."""
    _GEMINI_MODEL_CACHE.update(
        {
            "key_hash": "",
            "fetched_at": 0.0,
            "models": [],
            "auth_error": None,
            "active_model": None,
        }
    )
    _OLLAMA_TAG_CACHE.update({"fetched_at": 0.0, "models": []})


def is_deployment_site() -> bool:
    """Return True ONLY in online cloud deployment mode; local/desktop runs stay Ollama-only."""
    mode = (os.environ.get("FINAI_DEPLOY_MODE", "").strip() or _read_secret("FINAI_DEPLOY_MODE")).lower()
    if mode in {"local", "offline", "ollama", "desktop"}:
        return False
    if mode in {"cloud", "web", "hf", "huggingface", "streamlit", "gemini", "online"}:
        return True
    if any(
        bool(os.environ.get(var, "").strip())
        for var in ("SPACE_ID", "SPACE_HOST", "HF_SPACE", "STREAMLIT_SHARING_MODE", "IS_STREAMLIT_CLOUD")
    ):
        return True
    # Streamlit Community Cloud mounts GitHub repos under /mount/src/<repo>
    return os.name != "nt" and os.path.isdir("/mount/src")


def _read_secret(name: str) -> str:
    """Read configuration from environment first, then Streamlit secrets when inside runtime."""
    env_val = os.environ.get(name, "").strip()
    if env_val:
        return env_val
    try:
        from streamlit.runtime.scriptrunner import get_script_run_ctx

        if get_script_run_ctx(suppress_warning=True) is None:
            return ""
        import streamlit as st

        if name in st.secrets:
            return str(st.secrets[name]).strip()
    except Exception:
        return ""
    return ""


def _gemini_api_key() -> str:
    return _read_secret("GEMINI_API_KEY") or _read_secret("GOOGLE_API_KEY")


def _gemini_model_override() -> str:
    return _read_secret("GEMINI_MODEL").removeprefix("models/").strip()


def _rank_gemini_models(raw_names: list[str], preferred: str = "") -> list[str]:
    """Order available text-capable free-tier Flash/Flash-Lite Gemini models cleanly."""
    clean: list[str] = []
    seen: set[str] = set()
    for raw in raw_names:
        short = raw.removeprefix("models/").strip()
        lower = short.lower()
        if not short or short in seen or "gemini" not in lower:
            continue
        if short != preferred and any(bad in lower for bad in _GEMINI_SKIP_SUBSTRINGS):
            continue
        seen.add(short)
        clean.append(short)

    ranked: list[str] = []
    added: set[str] = set()

    if preferred and preferred in seen:
        ranked.append(preferred)
        added.add(preferred)

    for candidate in GEMINI_PREFERRED_MODELS:
        if candidate in seen and candidate not in added:
            ranked.append(candidate)
            added.add(candidate)

    remaining_flash = sorted(
        (m for m in clean if m not in added and "flash" in m.lower()),
        reverse=True,
    )
    for m in remaining_flash:
        ranked.append(m)
        added.add(m)

    for m in sorted((x for x in clean if x not in added), reverse=True):
        ranked.append(m)
        added.add(m)

    return ranked


def _fetch_gemini_models(api_key: str) -> list[str]:
    """Query Google AI Studio free-tier generateContent models with a short TTL cache."""
    if not api_key:
        return []
    key_hash = hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:16]
    override = _gemini_model_override()
    now = time.monotonic()
    if (
        _GEMINI_MODEL_CACHE["key_hash"] == key_hash
        and (now - float(_GEMINI_MODEL_CACHE["fetched_at"])) < _GEMINI_CACHE_TTL_SECONDS
    ):
        if _GEMINI_MODEL_CACHE.get("auth_error"):
            return []
        cached = list(_GEMINI_MODEL_CACHE.get("models") or [])
        if override and override not in cached:
            return [override, *cached]
        return cached

    req = urllib.request.Request(
        f"{GEMINI_API_BASE}/models?pageSize=100",
        headers={"x-goog-api-key": api_key},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=4) as response:
            payload = json.load(response)
        raw_names = [
            item.get("name", "")
            for item in payload.get("models", [])
            if item.get("name") and "generateContent" in item.get("supportedGenerationMethods", [])
        ]
        ranked = _rank_gemini_models(raw_names, preferred=override)
        if not ranked:
            ranked = [m for m in ([override] if override else []) + list(GEMINI_PREFERRED_MODELS) if m]
        _GEMINI_MODEL_CACHE.update(
            {
                "key_hash": key_hash,
                "fetched_at": now,
                "models": ranked,
                "auth_error": None,
            }
        )
        return list(ranked)
    except urllib.error.HTTPError as exc:
        if exc.code in (400, 401, 403):
            _GEMINI_MODEL_CACHE.update(
                {
                    "key_hash": key_hash,
                    "fetched_at": now,
                    "models": [],
                    "auth_error": f"HTTP {exc.code}",
                    "active_model": None,
                }
            )
            return []
    except Exception:
        pass

    fallback = list(dict.fromkeys(([override] if override else []) + list(GEMINI_PREFERRED_MODELS)))
    _GEMINI_MODEL_CACHE.update(
        {
            "key_hash": key_hash,
            "fetched_at": now - max(0.0, _GEMINI_CACHE_TTL_SECONDS - 60.0),
            "models": fallback,
            "auth_error": None,
        }
    )
    return fallback


def list_models() -> list[str]:
    """List available models for the active runtime (Gemini on deployment site, Ollama locally)."""
    if is_deployment_site():
        return _fetch_gemini_models(_gemini_api_key())
    now = time.monotonic()
    if (now - float(_OLLAMA_TAG_CACHE["fetched_at"])) < _OLLAMA_CACHE_TTL_SECONDS:
        return list(_OLLAMA_TAG_CACHE["models"])
    try:
        request = urllib.request.Request(f"{OLLAMA_BASE_URL}/api/tags", method="GET")
        with urllib.request.urlopen(request, timeout=0.35) as response:
            models = [item.get("name", "") for item in json.load(response).get("models", []) if item.get("name")]
    except Exception:
        models = []
    _OLLAMA_TAG_CACHE.update({"fetched_at": now, "models": models})
    return list(models)


def ensure_local_ollama(timeout_s: float = 10.0) -> bool:
    """Start local Ollama server detached if installed locally and not yet listening."""
    if is_deployment_site() or os.environ.get("PYTEST_CURRENT_TEST"):
        return False
    _OLLAMA_TAG_CACHE["fetched_at"] = 0.0
    if list_models():
        return True

    candidates = [
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Ollama", "ollama.exe"),
        shutil.which("ollama") or "",
    ]
    ollama_exe = next((p for p in candidates if p and os.path.isfile(p)), "")
    if not ollama_exe:
        return False

    try:
        flags = 0
        if os.name == "nt":
            flags = (
                getattr(subprocess, "DETACHED_PROCESS", 0)
                | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                | getattr(subprocess, "CREATE_NO_WINDOW", 0)
            )
        subprocess.Popen(
            [ollama_exe, "serve"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=flags,
            close_fds=(os.name != "nt"),
        )
    except Exception:
        return False

    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        time.sleep(0.35)
        _OLLAMA_TAG_CACHE["fetched_at"] = 0.0
        if list_models():
            return True
    return False


def _pick_gemini_model(models: list[str]) -> str | None:
    if not models:
        return None
    override = _gemini_model_override()
    if override:
        return override
    remembered = _GEMINI_MODEL_CACHE.get("active_model")
    if remembered and remembered in models:
        return str(remembered)
    return models[0]


def _pick_ollama_model(models: list[str], preferred: str = "qwen2.5:1.5b") -> str | None:
    if not models:
        return None
    if preferred in models:
        return preferred
    for fallback in OLLAMA_PREFERRED_MODELS:
        if fallback in models:
            return fallback
    return models[0]


def active_model(preferred: str = "qwen2.5:1.5b") -> str | None:
    """Resolve the active LLM identifier for the current environment."""
    models = list_models()
    if is_deployment_site():
        return _pick_gemini_model(models)
    return _pick_ollama_model(models, preferred)


def status(model: str = "qwen2.5:1.5b") -> tuple[bool, str]:
    """Return `(online, status_message)` tailored to deployment site vs local Ollama mode."""
    if is_deployment_site():
        key = _gemini_api_key()
        if not key:
            return False, "GEMINI_API_KEY not set in Space Secrets; deterministic + Offline RAG mode is active"
        chosen = _pick_gemini_model(list_models())
        auth_err = _GEMINI_MODEL_CACHE.get("auth_error")
        if auth_err:
            return False, f"Gemini API key rejected ({auth_err}); deterministic + Offline RAG mode is active"
        if not chosen:
            return False, "Gemini Free API unavailable; deterministic + Offline RAG mode is active"
        return True, f"Gemini Free API active ({chosen})"

    models = list_models()
    if not models:
        return False, "Ollama is not running; deterministic + Offline RAG mode is active"
    chosen = _pick_ollama_model(models, model)
    return True, f"Ollama active locally ({chosen})"


def backend_info(preferred: str = "qwen2.5:1.5b") -> dict[str, Any]:
    """Return structured UI/chatbot metadata without duplicate probing."""
    cloud = is_deployment_site()
    online, status_text = status(preferred)
    chosen = status_text.split("(")[-1].rstrip(")") if online and "(" in status_text else None
    if cloud:
        provider = "gemini"
        display_name = "Gemini Free API" if online else "Deterministic"
        short_label = chosen or "Set GEMINI_API_KEY"
        toggle_label = "Gemini Synthesis"
        source_label = "Gemini Free API Grounded on RAG"
        sidebar_prefix = "Gemini API: "
    else:
        provider = "ollama"
        display_name = "Ollama Active" if online else "Deterministic"
        short_label = chosen or "Deterministic"
        toggle_label = "Ollama Synthesis"
        source_label = "Local Model Grounded on RAG"
        sidebar_prefix = "Local LLM: "

    return {
        "deploy_mode": "cloud" if cloud else "local",
        "provider": provider,
        "online": online,
        "model": chosen,
        "display_name": display_name,
        "short_label": short_label,
        "status_text": status_text,
        "toggle_label": toggle_label,
        "source_label": source_label,
        "sidebar_label": f"{sidebar_prefix}{chosen}" if (online and chosen) else "Deterministic + RAG",
    }


def _extract_gemini_text(payload: dict[str, Any]) -> str | None:
    for candidate in payload.get("candidates", []):
        parts = candidate.get("content", {}).get("parts", [])
        chunks = [
            str(part.get("text", ""))
            for part in parts
            if part.get("text") and not part.get("thought")
        ]
        joined = "".join(chunks).strip()
        if joined:
            return joined
    return None


def _gemini_generate(prompt: str, system: str = "", model: str | None = None, timeout: int = 25) -> str | None:
    """Generate a grounded response using Google AI Studio Gemini Free Tier REST API."""
    api_key = _gemini_api_key()
    if not api_key:
        return None
    discovered = list_models()
    candidates: list[str] = []
    for item in ([model] if model else []) + discovered:
        clean = str(item or "").removeprefix("models/").strip()
        if clean and clean not in candidates:
            candidates.append(clean)
    if not candidates:
        candidates = list(GEMINI_PREFERRED_MODELS)

    body: dict[str, Any] = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 900},
    }
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    raw_body = json.dumps(body).encode("utf-8")

    for candidate in candidates[:3]:
        encoded_model = urllib.parse.quote(candidate, safe="-._")
        req = urllib.request.Request(
            f"{GEMINI_API_BASE}/models/{encoded_model}:generateContent",
            data=raw_body,
            headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                text = _extract_gemini_text(json.load(resp))
                if text:
                    _GEMINI_MODEL_CACHE["active_model"] = candidate
                    return text
        except urllib.error.HTTPError as exc:
            if exc.code in (400, 401, 403):
                _GEMINI_MODEL_CACHE["auth_error"] = f"HTTP {exc.code}"
                return None
            if exc.code in (404, 429, 500, 503):
                continue
            return None
        except Exception:
            continue
    return None


def _ollama_generate(prompt: str, system: str = "", model: str | None = None, timeout: int = 25) -> str | None:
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
            f"{OLLAMA_BASE_URL}/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.load(resp).get("response", "").strip() or None
    except Exception:
        return None


def generate(prompt: str, system: str = "", model: str | None = None, timeout: int = 25) -> str | None:
    """Generate a grounded LLM response using Gemini on deployment sites or Ollama locally."""
    if is_deployment_site():
        return _gemini_generate(prompt, system=system, model=model, timeout=timeout)
    return _ollama_generate(prompt, system=system, model=model, timeout=timeout)
