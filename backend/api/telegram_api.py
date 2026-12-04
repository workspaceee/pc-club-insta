"""Telegram webhook (Confirm / Cancel buttons on booking cards) and the public receipt picture."""
import hmac
import logging

from fastapi import APIRouter, Request, Response

from core.db import db
from core.security import decrypt
from services import settings_store
from services.bookings import confirm
from services.telegram import client as tg

log = logging.getLogger("telegram")
router = APIRouter(prefix="/api")


@router.post("/telegram/webhook")
async def telegram_webhook(request: Request):
    s = await settings_store.get("telegram")
    secret = s.get("webhook_secret") or ""
    got = request.headers.get("x-telegram-bot-api-secret-token") or ""
    if not secret or not hmac.compare_digest(secret, got):
        return Response(status_code=403)
    try:
        upd = await request.json()
    except Exception:
        return {"ok": True}
    msg = upd.get("message") or upd.get("my_chat_member") or {}
    chat = msg.get("chat") or {}
    if chat.get("id"):
        await _remember_chat(s, chat)
    cq = upd.get("callback_query")
    if cq:
        await _on_button(s, cq, request)
    return {"ok": True}


async def _remember_chat(s: dict, chat: dict) -> None:
    title = chat.get("title") or " ".join(filter(None, [chat.get("first_name"), chat.get("last_name")])) or chat.get("username") or ""
    seen = [c for c in (s.get("seen_chats") or []) if c.get("id") != str(chat["id"])]
    seen.insert(0, {"id": str(chat["id"]), "type": chat.get("type"), "title": title})
    await settings_store.set_fields("telegram", {"seen_chats": seen[:10]})


async def _on_button(s: dict, cq: dict, request: Request) -> None:
    from api.integrations_api import base_url
    token = decrypt(s.get("bot_token_enc"))
    data = cq.get("data") or ""
    chat_id = str(((cq.get("message") or {}).get("chat") or {}).get("id") or "")
    if chat_id != str(s.get("chat_id") or ""):
        await tg.answer_callback(token, cq["id"], "This chat is not the club's staff chat", alert=True)
        return
    parts = data.split(":")
    if len(parts) != 3 or parts[0] != "bk" or parts[1] not in ("ok", "no"):
        await tg.answer_callback(token, cq["id"])
        return
    user = cq.get("from") or {}
    who = user.get("username") and f"@{user['username']}" or " ".join(filter(None, [user.get("first_name"), user.get("last_name")])) or "staff"
    decision = "confirm" if parts[1] == "ok" else "cancel"
    changed, b = await confirm.decide(parts[2], decision, who=who, base=base_url(request), via="telegram")
    if not b:
        await tg.answer_callback(token, cq["id"], "Booking not found", alert=True)
        return
    if changed:
        await tg.answer_callback(token, cq["id"], "✅ Confirmed — receipt sent to the client" if decision == "confirm" else "❌ Cancelled — the client is notified")
        return
    state = {"confirmed": "already confirmed", "cancelled": "already cancelled", "completed": "already completed"}.get(b["status"], b["status"])
    by = f" by {b['decided_by']}" if b.get("decided_by") else ""
    await tg.answer_callback(token, cq["id"], f"This booking is {state}{by}", alert=True)
    await confirm.notify_staff(b, "update")  # make the card show the real state, without buttons


@router.get("/receipts/{name}")
async def receipt_picture(name: str):
    """Public (unguessable token) — Instagram downloads the picture from here."""
    token = name[:-4] if name.endswith(".png") else name
    png = await confirm.receipt_png(token)
    if png is None:
        return Response(status_code=404)
    return Response(content=png, media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})


async def register_webhook(base: str) -> dict:
    """Point the bot's webhook to this server (called when Telegram settings are saved in the panel)."""
    import secrets
    s = await settings_store.get("telegram")
    token = decrypt(s.get("bot_token_enc"))
    if not token:
        return {"ok": False, "error": "no token"}
    secret = s.get("webhook_secret") or secrets.token_urlsafe(24)
    url = f"{base.rstrip('/')}/api/telegram/webhook"
    try:
        await tg.set_webhook(token, url, secret)
    except tg.TelegramError as exc:
        await settings_store.set_fields("telegram", {"webhook_error": str(exc)[:300]})
        return {"ok": False, "error": str(exc)}
    await settings_store.set_fields("telegram", {"webhook_secret": secret, "webhook_url": url, "public_base": base.rstrip("/"),
                                                 "webhook_error": ""})
    await db.settings.update_one({"_id": "telegram"}, {"$unset": {"webhook_pending": ""}})
    return {"ok": True, "url": url}
