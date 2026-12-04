"""Instagram (Meta) and Telegram integration endpoints."""
import json
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Body, Depends, HTTPException, Request
from fastapi.responses import PlainTextResponse, RedirectResponse

from api.deps import actor_of, admin_only
from core.audit import audit
from core.config import GRAPH_VERSION, PUBLIC_BASE_URL
from core.db import db
from services.ai.llm import redact
from core.security import decrypt, encrypt, secret_view
from core.utils import clean, new_id, now_utc
from services import settings_store
from services.conversations import service as cs
from services.instagram import client as ig
from services.telegram import client as tg

router = APIRouter(prefix="/api")


def base_url(request: Request) -> str:
    if PUBLIC_BASE_URL:
        return PUBLIC_BASE_URL.rstrip("/")
    host = (request.headers.get("x-forwarded-host") or request.headers.get("host", "")).split(",")[0].strip()
    proto = (request.headers.get("x-forwarded-proto") or "https").split(",")[0].strip()
    return f"{'https' if 'localhost' not in host else proto}://{host}"


# ── Instagram ─────────────────────────────────────────────────────────────────────────

def _ig_view(s: dict, request: Request) -> dict:
    base = base_url(request)
    exp = s.get("token_expires_at")
    return {
        "app_id": s.get("app_id", ""), "config_id": s.get("config_id", ""), "api_host": s.get("api_host", ""),
        "app_secret": secret_view(s.get("app_secret_enc")),
        "verify_token": secret_view(s.get("verify_token_enc")), "access_token": secret_view(s.get("access_token_enc")),
        "ig_user_id": s.get("ig_user_id", ""), "username": s.get("username", ""), "connected": bool(s.get("connected")),
        "enabled": s.get("enabled", True), "subscribed": s.get("subscribed", False), "permissions": s.get("permissions", []),
        "token_expires_at": exp.isoformat() if isinstance(exp, datetime) else exp,
        "last_webhook_at": clean(s.get("last_webhook_at")), "last_send_at": clean(s.get("last_send_at")),
        "last_error": s.get("last_error", ""), "graph_version": GRAPH_VERSION,
        "webhook_url": f"{base}/api/instagram/webhook", "redirect_uri": f"{base}/api/instagram/oauth/callback",
        "scopes": (ig.UNIFIED_SCOPES if s.get("config_id") or s.get("api_host") == "facebook" else ig.SCOPES).split(","),
    }


@router.get("/integrations/instagram")
async def ig_get(request: Request, _=Depends(admin_only)):
    return _ig_view(await settings_store.get("instagram"), request)


@router.put("/integrations/instagram")
async def ig_put(request: Request, body: dict = Body(...), member=Depends(admin_only)):
    upd = {}
    for f in ("app_id", "config_id"):
        if f in body:
            upd[f] = str(body[f] or "").strip()
    for f in ("app_secret", "verify_token"):
        if isinstance(body.get(f), str) and body[f].strip():
            upd[f"{f}_enc"] = encrypt(body[f].strip())
        if body.get(f"clear_{f}"):
            upd[f"{f}_enc"] = ""
    if "enabled" in body:
        upd["enabled"] = bool(body["enabled"])
    await settings_store.set_fields("instagram", upd)
    await audit("integration.instagram", "Изменены настройки Instagram", actor=actor_of(member),
                details={"fields": sorted(k.replace("_enc", "") for k in upd)})
    return _ig_view(await settings_store.get("instagram"), request)


async def _store_token(token: str, expires_in: int | None, permissions, actor: str) -> dict:
    acc = await ig.resolve_account(token)
    token, host = acc["token"], acc["host"]
    # Instagram-login tokens live 60 days and are refreshed; unified/page tokens don't use that cycle
    exp = now_utc() + timedelta(seconds=int(expires_in or 5184000)) if host == "instagram" else None
    fields = {"access_token_enc": encrypt(token), "ig_user_id": acc["ig_user_id"], "api_host": host,
              "username": acc["username"], "connected": True, "last_error": "", "token_expires_at": exp}
    if permissions:
        fields["permissions"] = permissions if isinstance(permissions, list) else str(permissions).split(",")
    await settings_store.set_fields("instagram", fields)
    try:
        await ig.subscribe(fields["ig_user_id"], token, host)
        await settings_store.set_fields("instagram", {"subscribed": True})
    except ig.InstagramError as exc:
        await settings_store.set_fields("instagram", {"subscribed": False, "last_error": redact(str(exc))[:300]})
    await audit("integration.instagram.connected", f"Подключён Instagram @{fields['username']}", actor=actor)
    return fields


@router.post("/integrations/instagram/token")
async def ig_manual_token(request: Request, body: dict = Body(...), member=Depends(admin_only)):
    token = (body.get("access_token") or "").strip()
    if not token:
        raise HTTPException(422, "Вставьте токен")
    try:
        await _store_token(token, body.get("expires_in"), [], actor_of(member))
    except ig.InstagramError as exc:
        raise HTTPException(400, f"Meta отклонила токен: {exc}")
    return _ig_view(await settings_store.get("instagram"), request)


@router.get("/integrations/instagram/oauth/start")
async def ig_oauth_start(request: Request, member=Depends(admin_only)):
    s = await settings_store.get("instagram")
    if not s.get("app_id") or not decrypt(s.get("app_secret_enc")):
        raise HTTPException(422, "Сначала сохраните App ID и App Secret")
    state = secrets.token_urlsafe(24)
    await db.oauth_states.insert_one({"_id": state, "actor": actor_of(member), "expires_at": now_utc() + timedelta(minutes=10)})
    return {"url": ig.authorize_url(s["app_id"], _ig_view(s, request)["redirect_uri"], state, s.get("config_id", ""))}


@router.get("/instagram/oauth/callback")
async def ig_oauth_callback(request: Request, code: str = "", state: str = "", error: str = "", error_description: str = ""):
    front = f"{base_url(request)}/settings/instagram"
    if error:
        return RedirectResponse(f"{front}?oauth=error&message={error_description or error}")
    st = await db.oauth_states.find_one_and_delete({"_id": state}) if state else None
    if not st or not code:
        return RedirectResponse(f"{front}?oauth=error&message=invalid_state")
    s = await settings_store.get("instagram")
    try:
        tok = await ig.exchange_code(s["app_id"], decrypt(s["app_secret_enc"]), _ig_view(s, request)["redirect_uri"], code,
                                     unified=bool(s.get("config_id")))
        await _store_token(tok["access_token"], tok.get("expires_in"), tok.get("permissions"), st.get("actor", "oauth"))
    except Exception as exc:
        await settings_store.set_fields("instagram", {"last_error": redact(str(exc))[:300]})
        return RedirectResponse(f"{front}?oauth=error&message=exchange_failed")
    return RedirectResponse(f"{front}?oauth=ok")


@router.post("/integrations/instagram/check")
async def ig_check(request: Request, _=Depends(admin_only)):
    s = await settings_store.get("instagram")
    token = decrypt(s.get("access_token_enc"))
    checks = {"app_id": bool(s.get("app_id")), "app_secret": bool(decrypt(s.get("app_secret_enc"))),
              "verify_token": bool(decrypt(s.get("verify_token_enc"))), "token": False, "subscribed": False, "app_webhook": False}
    detail = ""
    if checks["app_id"] and checks["app_secret"] and checks["verify_token"]:
        try:
            res = await ig.ensure_app_webhook(s["app_id"], decrypt(s["app_secret_enc"]), _ig_view(s, request)["webhook_url"],
                                              decrypt(s["verify_token_enc"]))
            checks["app_webhook"] = res["ok"]
        except ig.InstagramError as exc:
            detail = redact(str(exc))[:300]
    if token:
        try:
            host = s.get("api_host") or "instagram"
            prof = await ig.me(token, host)
            checks["token"] = True
            await settings_store.set_fields("instagram", {"username": prof.get("username") or s.get("username"), "connected": True})
            await ig.subscribe(s["ig_user_id"], token, host)
            checks["subscribed"] = True
            await settings_store.set_fields("instagram", {"subscribed": True, "last_error": ""})
        except ig.InstagramError as exc:
            detail = redact(str(exc))[:300]
            await settings_store.set_fields("instagram", {"last_error": detail})
    events = await db.webhook_events.count_documents({"source": "instagram"})
    return {"checks": checks, "detail": detail, "webhook_events": events, "state": _ig_view(await settings_store.get("instagram"), request)}


@router.post("/integrations/instagram/disconnect")
async def ig_disconnect(request: Request, member=Depends(admin_only)):
    await settings_store.set_fields("instagram", {"access_token_enc": "", "connected": False, "subscribed": False,
                                                  "ig_user_id": "", "username": "", "token_expires_at": None, "api_host": ""})
    await audit("integration.instagram.disconnected", "Instagram отключён", actor=actor_of(member), level="warn")
    return _ig_view(await settings_store.get("instagram"), request)


@router.get("/integrations/instagram/events")
async def ig_events(_=Depends(admin_only)):
    return clean(await db.webhook_events.find({"source": "instagram"}, {"_id": 0, "raw": 0, "sig": 0}).sort("received_at", -1).to_list(25))


@router.get("/instagram/webhook")
async def ig_verify(request: Request):
    q = request.query_params
    s = await settings_store.get("instagram")
    expected = decrypt(s.get("verify_token_enc"))
    if q.get("hub.mode") == "subscribe" and expected and secrets.compare_digest(q.get("hub.verify_token", ""), expected):
        await audit("integration.instagram.webhook_verified", "Meta подтвердила webhook")
        return PlainTextResponse(q.get("hub.challenge", ""))
    raise HTTPException(403, "verification failed")


@router.post("/instagram/webhook")
async def ig_webhook(request: Request):
    raw = await request.body()
    s = await settings_store.get("instagram")
    if not ig.valid_signature(raw, request.headers.get("x-hub-signature-256"), decrypt(s.get("app_secret_enc"))):
        # kept for diagnosis (wrong App Secret is the usual cause); raw body is never returned by the API
        await db.webhook_events.insert_one({"id": new_id(), "source": "instagram", "received_at": now_utc(), "status": "bad_signature",
                                            "summary": {"rejected": "подпись не совпала — проверьте «Секрет приложения»"},
                                            "raw": raw[:4000].decode("utf-8", "replace"), "sig": (request.headers.get("x-hub-signature-256") or "")[:80]})
        raise HTTPException(403, "bad signature")
    try:
        payload = json.loads(raw)
    except ValueError:
        raise HTTPException(400, "bad json")
    summary = {"handled": 0, "duplicates": 0, "echo": 0, "ignored": 0}
    if payload.get("object") == "instagram":
        for entry in payload.get("entry", []):
            if s.get("ig_user_id") and str(entry.get("id")) != str(s["ig_user_id"]):
                summary["ignored"] += 1
                summary.setdefault("other_account_ids", []).append(str(entry.get("id")))
                continue
            for ev in entry.get("messaging", []):
                await _handle_event(ev, s, summary)
    await db.webhook_events.insert_one({"id": new_id(), "source": "instagram", "received_at": now_utc(), "summary": summary,
                                        "fields": [list(e.keys()) for e in payload.get("entry", [])][:5]})
    await settings_store.set_fields("instagram", {"last_webhook_at": now_utc()})
    return {"ok": True}


async def _handle_event(ev: dict, s: dict, summary: dict) -> None:
    msg = ev.get("message")
    if not msg or msg.get("is_deleted") or not msg.get("mid"):
        summary["ignored"] += 1
        return
    mid = msg["mid"]
    ts = ev.get("timestamp")
    sent_at = datetime.fromtimestamp(ts / 1000, tz=timezone.utc) if isinstance(ts, (int, float)) and ts > 1e11 else now_utc()
    if msg.get("is_echo"):
        summary["echo"] += 1
        await _handle_echo(ev, msg, s)
        return
    customer = await cs.get_or_create_customer("instagram", str(ev["sender"]["id"]))
    if not customer.get("username"):
        token = decrypt(s.get("access_token_enc"))
        if token:
            prof = await ig.user_profile(customer["external_id"], token, s.get("api_host"))
            if prof:
                await db.customers.update_one({"id": customer["id"]}, {"$set": {"username": prof.get("username", ""), "name": prof.get("name", "")}})
                customer.update({"username": prof.get("username", ""), "name": prof.get("name", "")})
    conv = await cs.get_or_create_conversation(customer)
    if customer.get("username") and not (conv.get("customer") or {}).get("username"):
        await db.conversations.update_one({"id": conv["id"]}, {"$set": {"customer.username": customer["username"], "customer.name": customer.get("name", "")}})
    atts = [{"type": a.get("type"), "url": (a.get("payload") or {}).get("url")} for a in msg.get("attachments", [])]
    stored = await cs.store_inbound(conv, text=msg.get("text"), external_id=mid, attachments=atts, sent_at=sent_at)
    summary["handled" if stored else "duplicates"] += 1


async def _handle_echo(ev: dict, msg: dict, s: dict) -> None:
    """Messages sent by the club account. Ours -> attach the id; a staff member's manual reply -> pause AI."""
    mid = msg["mid"]
    if await db.messages.find_one({"$or": [{"external_id": mid}, {"external_ids": mid}]}):
        return
    customer = await db.customers.find_one({"channel": "instagram", "external_id": str(ev["recipient"]["id"])}, {"_id": 0})
    if not customer:
        return
    conv = await db.conversations.find_one({"customer_id": customer["id"]}, {"_id": 0})
    if not conv:
        return
    recent = await db.messages.find_one({"conversation_id": conv["id"], "direction": "out", "text": msg.get("text"),
                                         "state": {"$in": ["queued", "sending", "sent"]},
                                         "created_at": {"$gt": now_utc() - timedelta(minutes=5)}})
    if recent:
        return
    from core.utils import new_id
    try:
        await db.messages.insert_one({"id": new_id(), "conversation_id": conv["id"], "direction": "out", "sender": "human",
                                      "kind": "manual", "text": msg.get("text"), "external_id": mid, "state": "sent",
                                      "processing": "n/a", "created_at": now_utc()})
    except Exception:
        return
    risk = await settings_store.get("risk")
    if conv["status"] == cs.AUTO and risk.get("pause_on_manual_reply", True):
        await cs.set_status(conv["id"], cs.HUMAN_ACTIVE, actor="instagram", reason="сотрудник ответил вручную в Instagram")


# ── Telegram ──────────────────────────────────────────────────────────────────────────

def _tg_view(s: dict) -> dict:
    return {"bot_token": secret_view(s.get("bot_token_enc")), "chat_id": s.get("chat_id", ""),
            "bot_username": s.get("bot_username", ""), "enabled": s.get("enabled", True),
            "last_test_at": clean(s.get("last_test_at")), "last_error": s.get("last_error", ""),
            "language": s.get("language") or "en", "buttons_ready": bool(s.get("webhook_url")),
            "webhook_url": s.get("webhook_url", ""), "webhook_error": s.get("webhook_error", "")}


@router.get("/integrations/telegram")
async def tg_get(_=Depends(admin_only)):
    return _tg_view(await settings_store.get("telegram"))


@router.put("/integrations/telegram")
async def tg_put(request: Request, body: dict = Body(...), member=Depends(admin_only)):
    upd = {}
    token = (body.get("bot_token") or "").strip()
    if token:
        try:
            info = await tg.get_me(token)
        except tg.TelegramError as exc:
            raise HTTPException(400, f"Telegram отклонил токен: {exc}")
        upd.update({"bot_token_enc": encrypt(token), "bot_username": info.get("username", ""), "last_error": ""})
    if "chat_id" in body:
        upd["chat_id"] = str(body["chat_id"]).strip()
    if "enabled" in body:
        upd["enabled"] = bool(body["enabled"])
    if body.get("language") in ("en", "ru"):
        upd["language"] = body["language"]
    await settings_store.set_fields("telegram", upd)
    from api.telegram_api import register_webhook
    if decrypt((await settings_store.get("telegram")).get("bot_token_enc")):
        await register_webhook(base_url(request))  # Confirm / Cancel buttons arrive at this server
    await audit("integration.telegram", "Изменены настройки Telegram", actor=actor_of(member),
                details={"fields": sorted(k.replace("_enc", "") for k in upd)})
    return _tg_view(await settings_store.get("telegram"))


@router.get("/integrations/telegram/chats")
async def tg_chats(_=Depends(admin_only)):
    s = await settings_store.get("telegram")
    seen = s.get("seen_chats") or []
    try:
        found = await tg.recent_chats(decrypt(s.get("bot_token_enc")))
    except tg.TelegramError as exc:
        if "webhook" in str(exc).lower() or "conflict" in str(exc).lower():
            return seen  # with the buttons webhook on, chats are collected from incoming updates
        raise HTTPException(400, redact(str(exc)))
    ids = {c["id"] for c in found}
    return found + [c for c in seen if c["id"] not in ids]


@router.post("/integrations/telegram/test")
async def tg_test(request: Request, member=Depends(admin_only)):
    from api.telegram_api import register_webhook
    from services.telegram import cards
    await register_webhook(base_url(request))
    s = await settings_store.get("telegram")
    business = await settings_store.get("business")
    lang = s.get("language") or "en"
    text = f"<b>{cards.T[lang]['test']}</b>\n\n" + tg.handoff_text(
        club=business.get("club_name") or "Club", customer={"username": "test_client"}, conversation_id="test-0000000000",
        channel="Test", last_message="This is a test notification from the AI admin panel." if lang == "en" else "Это тестовое уведомление из панели AI-администратора.",
        reason="Connection check" if lang == "en" else "Проверка связи", collected={"category": "PC VIP", "quantity": 2}, status="test", lang=lang, code="")
    try:
        await tg.send(decrypt(s.get("bot_token_enc")), s.get("chat_id", ""), text)
    except tg.TelegramError as exc:
        await settings_store.set_fields("telegram", {"last_error": redact(str(exc))[:300]})
        return {"ok": False, "error": redact(str(exc))}
    await settings_store.set_fields("telegram", {"last_test_at": now_utc(), "last_error": ""})
    await audit("integration.telegram.test", "Тестовое уведомление Telegram отправлено", actor=actor_of(member))
    return {"ok": True}


@router.post("/integrations/telegram/disconnect")
async def tg_disconnect(member=Depends(admin_only)):
    token = decrypt((await settings_store.get("telegram")).get("bot_token_enc"))
    if token:
        try:
            await tg.delete_webhook(token)
        except tg.TelegramError:
            pass
    await settings_store.set_fields("telegram", {"bot_token_enc": "", "bot_username": "", "chat_id": "", "webhook_url": "", "webhook_secret": ""})
    await audit("integration.telegram.disconnected", "Telegram отключён", actor=actor_of(member), level="warn")
    return _tg_view(await settings_store.get("telegram"))
