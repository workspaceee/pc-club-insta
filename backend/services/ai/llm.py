"""LLM provider abstraction. The provider, model and API key are chosen in the
admin panel (AI-администратор → Модель). Supported now:
  * emergent   — Emergent universal key via emergentintegrations (Claude etc.)
  * openrouter — OpenRouter OpenAI-compatible Chat Completions (user key)
The model never gets tools that touch Instagram, the DB or bookings: it only
returns text that the backend parses and validates.
"""
import logging

import httpx

from core.config import emergent_llm_key
from core.security import decrypt
from core.utils import new_id

log = logging.getLogger("llm")


class LLMError(Exception):
    pass


def resolve_key(llm: dict) -> str:
    key = decrypt(llm.get("api_key_enc"))
    if not key and llm.get("provider", "emergent") == "emergent":
        key = emergent_llm_key()
    return key


async def complete(llm: dict, system: str, user: str) -> str:
    provider = llm.get("provider", "emergent")
    key = resolve_key(llm)
    if not key:
        raise LLMError("API-ключ модели не задан")
    model = llm.get("model") or "claude-sonnet-5-5"
    if provider == "openrouter":
        return await _openrouter(llm, key, model, system, user)
    return await _emergent(llm, key, model, system, user)


async def _emergent(llm: dict, key: str, model: str, system: str, user: str) -> str:
    from emergentintegrations.llm.chat import LlmChat, UserMessage

    chat = LlmChat(api_key=key, session_id=f"club-{new_id()}", system_message=system) \
        .with_model(llm.get("emergent_family") or "anthropic", model)
    # Newer Claude models accept only the default temperature, so only max_tokens is set here.
    try:
        chat = chat.with_params(max_tokens=int(llm.get("max_tokens") or 1200))
    except Exception:  # older library versions
        pass
    try:
        out = await chat.send_message(UserMessage(text=user))
    except Exception as exc:
        raise LLMError(f"{type(exc).__name__}: {str(exc)[:300]}") from exc
    return out if isinstance(out, str) else str(out)


async def _openrouter(llm: dict, key: str, model: str, system: str, user: str) -> str:
    base = (llm.get("base_url") or "https://openrouter.ai/api/v1").rstrip("/")
    body = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": float(llm.get("temperature", 0.2)),
        "max_tokens": int(llm.get("max_tokens") or 1200),
        "response_format": {"type": "json_object"},
    }
    headers = {"Authorization": f"Bearer {key}", "X-Title": "Club AI Admin"}
    try:
        async with httpx.AsyncClient(timeout=60) as c:
            r = await c.post(f"{base}/chat/completions", json=body, headers=headers)
            if r.status_code == 400 and "response_format" in r.text:
                body.pop("response_format")
                r = await c.post(f"{base}/chat/completions", json=body, headers=headers)
    except httpx.HTTPError as exc:
        raise LLMError(f"Сеть: {exc}") from exc
    if r.status_code >= 400:
        raise LLMError(f"OpenRouter {r.status_code}: {r.text[:300]}")
    data = r.json()
    try:
        return data["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError) as exc:
        raise LLMError("Пустой ответ модели") from exc
