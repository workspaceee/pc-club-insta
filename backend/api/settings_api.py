"""Бизнес, AI-администратор, Ответы и сценарии, Риски и передача, Правила бронирования."""
import time

from fastapi import APIRouter, Body, Depends, HTTPException

from api.deps import actor_of, admin_only, staff
from core.audit import audit
from core.security import encrypt, secret_view
from services import settings_store
from services.ai import llm

router = APIRouter(prefix="/api/settings")
PLAIN = {"business": "Бизнес", "templates": "Ответы и сценарии", "risk": "Риски и передача", "booking_rules": "Правила бронирования", "brain": "Мозг администратора"}
ALIASES = {"booking-rules": "booking_rules"}
EMERGENT_MODELS = ["claude-sonnet-5-5", "claude-sonnet-5", "claude-opus-5-5", "claude-haiku-5-5", "claude-sonnet-4-6", "claude-haiku-4-5-20251001"]
OPENROUTER_SUGGESTED = ["anthropic/claude-sonnet-4.5", "anthropic/claude-haiku-4.5", "anthropic/claude-opus-4.1", "openai/gpt-5", "google/gemini-2.5-pro"]


def _ai_view(ai: dict) -> dict:
    out = {**ai, "llm": {k: v for k, v in ai["llm"].items() if k != "api_key_enc"}}
    out["llm"]["api_key"] = secret_view(ai["llm"].get("api_key_enc"))
    out["llm"]["uses_platform_key"] = ai["llm"].get("provider") == "emergent" and not out["llm"]["api_key"]["set"] and bool(llm.resolve_key(ai["llm"]))
    out["suggested_models"] = {"emergent": EMERGENT_MODELS, "openrouter": OPENROUTER_SUGGESTED}
    return out


@router.get("/ai")
async def get_ai(_=Depends(staff)):
    return _ai_view(await settings_store.get("ai"))


@router.put("/ai")
async def put_ai(body: dict = Body(...), member=Depends(admin_only)):
    body = dict(body)
    body.pop("suggested_models", None)
    llm_in = dict(body.pop("llm", {}) or {})
    llm_in.pop("uses_platform_key", None)
    llm_in.pop("api_key_enc", None)
    new_key = llm_in.pop("api_key", None)
    clear = llm_in.pop("clear_api_key", False)
    current = await settings_store.get("ai")
    merged_llm = {**current["llm"], **{k: v for k, v in llm_in.items() if k in current["llm"]}}
    if isinstance(new_key, str) and new_key.strip():
        merged_llm["api_key_enc"] = encrypt(new_key.strip())
    if clear:
        merged_llm["api_key_enc"] = ""
    allowed = {k: v for k, v in body.items() if k in current}
    saved = await settings_store.put("ai", {**allowed, "llm": merged_llm})
    await audit("settings.ai", "Изменены настройки AI-администратора", actor=actor_of(member),
                details={"fields": sorted(list(allowed.keys()) + [f"llm.{k}" for k in llm_in] + (["llm.api_key"] if new_key or clear else []))})
    return _ai_view(saved)


@router.post("/ai/test")
async def test_ai(_=Depends(admin_only)):
    ai = await settings_store.get("ai")
    t0 = time.time()
    try:
        raw = await llm.complete(ai["llm"], "Отвечай только JSON.", 'Верни ровно {"ok": true}')
    except llm.LLMError as exc:
        from services.ai import health
        await health.record_error(exc.kind, str(exc))
        return {"ok": False, "error": str(exc), "kind": exc.kind, "latency_ms": int((time.time() - t0) * 1000)}
    from services.ai import health
    await health.record_ok()
    return {"ok": "true" in raw.lower(), "sample": raw[:200], "latency_ms": int((time.time() - t0) * 1000),
            "provider": ai["llm"]["provider"], "model": ai["llm"]["model"]}


@router.get("/ai/health")
async def ai_health(_=Depends(staff)):
    from services.ai import health
    return await health.get()


@router.get("/brain/rulebook")
async def rulebook(_=Depends(staff)):
    from services.ai.brain import RULEBOOK
    return RULEBOOK


@router.get("/currencies")
async def currencies(_=Depends(staff)):
    from core.money import CURRENCIES
    return [{"code": k, **v} for k, v in CURRENCIES.items()]


@router.get("/{key}")
async def get_plain(key: str, _=Depends(staff)):
    key = ALIASES.get(key, key)
    if key not in PLAIN:
        raise HTTPException(404, "Unknown settings section")
    return await settings_store.get(key)


@router.put("/{key}")
async def put_plain(key: str, body: dict = Body(...), member=Depends(admin_only)):
    key = ALIASES.get(key, key)
    if key not in PLAIN:
        raise HTTPException(404, "Unknown settings section")
    current = await settings_store.get(key)
    allowed = {k: v for k, v in body.items() if k in current}
    if key == "risk" and "confidence_threshold" in allowed:
        allowed["confidence_threshold"] = min(1.0, max(0.0, float(allowed["confidence_threshold"])))
    if key == "booking_rules" and "timezone" in allowed:
        from zoneinfo import ZoneInfo
        try:
            ZoneInfo(allowed["timezone"])
        except Exception:
            raise HTTPException(422, "Неизвестный часовой пояс")
    if key == "business":
        allowed["is_sample"] = False
        if "currency_code" in allowed:
            from core.money import CURRENCIES
            code = str(allowed["currency_code"]).upper()
            if code not in CURRENCIES and code != "CUSTOM":
                raise HTTPException(422, "Неизвестная валюта")
            allowed["currency_code"] = code
            if code != "CUSTOM" and not str(allowed.get("currency") or "").strip():
                allowed["currency"] = CURRENCIES[code]["symbol"]
        if "currency_position" in allowed and allowed["currency_position"] not in ("before", "after"):
            allowed["currency_position"] = "after"
        if "price_decimals" in allowed:
            allowed["price_decimals"] = 2 if int(allowed["price_decimals"] or 0) >= 2 else 0
    saved = await settings_store.put(key, allowed)
    await audit(f"settings.{key}", f"Изменён раздел «{PLAIN[key]}»", actor=actor_of(member),
                details={"fields": sorted(allowed.keys())})
    return saved
