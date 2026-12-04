"""Job handlers (Celery tasks in the VPS version)."""
import logging
from datetime import timedelta

from core.audit import audit
from core.db import db
from core.security import decrypt, encrypt
from core.utils import now_utc
from services import settings_store
from services.conversations import pipeline
from services.conversations import service as cs
from services.instagram import client as ig
from services.telegram import client as tg
from tasks.queue import Permanent, periodic, task

log = logging.getLogger("tasks")


@task("process_conversation")
async def process_conversation(payload: dict):
    await pipeline.process_conversation(payload["conversation_id"])


async def _delivery_failed(payload: dict):
    msg = await db.messages.find_one({"id": payload["message_id"]}, {"_id": 0})
    if not msg:
        return
    await db.messages.update_one({"id": msg["id"]}, {"$set": {"state": "failed", "error": payload.get("_error", "")[:400]}})
    conv = await db.conversations.find_one({"id": msg["conversation_id"]}, {"_id": 0})
    if conv and conv["status"] == cs.AUTO:
        risk = await settings_store.get("risk")
        if risk["handoff_on"].get("api_error", True):
            await cs.handoff(conv, reason=f"Не удалось отправить ответ: {payload.get('_error', '')[:140]}", code="send_error",
                             last_message=conv.get("last_text") or "", collected=conv.get("booking_draft") or {}, notify_client=False)


@task("deliver_message", on_fail=_delivery_failed)
async def deliver_message(payload: dict):
    msg = await db.messages.find_one({"id": payload["message_id"]}, {"_id": 0})
    if not msg or msg.get("state") in ("sent", "cancelled"):
        return
    conv = await db.conversations.find_one({"id": msg["conversation_id"]}, {"_id": 0})
    if not conv:
        return
    if msg["sender"] == "ai" and msg.get("kind") != "handoff" and conv["status"] != cs.AUTO:
        await db.messages.update_one({"id": msg["id"]}, {"$set": {"state": "cancelled", "error": "Диалог в ручном режиме"}})
        return
    if conv["channel"] != "instagram":  # simulator / test chat: delivered inside the panel
        await db.messages.update_one({"id": msg["id"]}, {"$set": {"state": "sent", "sent_at": now_utc()}})
        return
    s = await settings_store.get("instagram")
    token = decrypt(s.get("access_token_enc"))
    if not token or not s.get("ig_user_id"):
        raise Permanent("Instagram не подключён")
    if not cs.in_window(conv):
        await db.messages.update_one({"id": msg["id"]}, {"$set": {"state": "failed", "error": "Вне 24-часового окна Instagram"}})
        raise Permanent("Вне 24-часового окна переписки Instagram")
    await db.messages.update_one({"id": msg["id"]}, {"$set": {"state": "sending", "sending_at": now_utc()}})
    ext_ids = list(msg.get("external_ids") or [])
    parts = ig.split_text(msg["text"]) if (msg.get("text") or "").strip() else []  # a receipt may be a picture only
    for i, part in enumerate(parts):
        if i < len(ext_ids):
            continue  # part already sent on a previous attempt
        res = await ig.send_text(s["ig_user_id"], token, conv["customer"]["external_id"], part, s.get("api_host"))
        ext_ids.append(res.get("message_id") or "")
        await db.messages.update_one({"id": msg["id"]}, {"$set": {"external_ids": ext_ids}})
    for att in msg.get("attachments") or []:
        if att.get("type") == "image" and att.get("url") and not att.get("sent"):
            await ig.send_image(s["ig_user_id"], token, conv["customer"]["external_id"], att["url"], s.get("api_host"))
            att["sent"] = True
            await db.messages.update_one({"id": msg["id"]}, {"$set": {"attachments": msg["attachments"]}})
    await db.messages.update_one({"id": msg["id"]}, {"$set": {"state": "sent", "sent_at": now_utc(), "external_id": ext_ids[0] if ext_ids else None}})
    await settings_store.set_fields("instagram", {"last_send_at": now_utc(), "last_error": ""})


@task("telegram_notify")
async def telegram_notify(payload: dict):
    conv = await db.conversations.find_one({"id": payload["conversation_id"]}, {"_id": 0})
    if not conv or not conv.get("handoff"):
        return
    s = await settings_store.get("telegram")
    token = decrypt(s.get("bot_token_enc"))
    if not token or not s.get("chat_id") or not s.get("enabled", True):
        await db.conversations.update_one({"id": conv["id"]}, {"$set": {"handoff.telegram": "not_configured"}})
        return
    business = await settings_store.get("business")
    h = conv["handoff"]
    base = s.get("public_base") or ""
    text = tg.handoff_text(club=business.get("club_name") or business.get("business_name"), customer=conv.get("customer") or {},
                           conversation_id=conv["id"], channel=CHANNEL.get(conv["channel"], conv["channel"]),
                           last_message=h.get("last_message") or "", reason=h.get("reason") or "", collected=h.get("collected") or {},
                           status=cs.STATUS_RU.get(conv["status"], conv["status"]), lang=s.get("language") or "en",
                           code=h.get("code") or "", panel_url=f"{base}/conversations/{conv['id']}" if base else "")
    try:
        await tg.send(token, s["chat_id"], text)
    except tg.TelegramError as exc:
        await db.conversations.update_one({"id": conv["id"]}, {"$set": {"handoff.telegram": "error"}})
        await settings_store.set_fields("telegram", {"last_error": str(exc)[:300]})
        raise
    await db.conversations.update_one({"id": conv["id"]}, {"$set": {"handoff.telegram": "sent", "handoff.telegram_at": now_utc()}})


CHANNEL = {"instagram": "Instagram", "simulator": "Test chat"}


@task("telegram_booking")
async def telegram_booking(payload: dict):
    """Booking card for staff: new/changed → new message with Confirm/Cancel; update → edit the existing card."""
    from services.bookings import service as bk
    from core.money import fmt_money
    from services.telegram import cards
    b = await db.reservations.find_one({"id": payload["reservation_id"]}, {"_id": 0})
    if not b:
        return
    s = await settings_store.get("telegram")
    token = decrypt(s.get("bot_token_enc"))
    if not token or not s.get("chat_id") or not s.get("enabled", True):
        await db.reservations.update_one({"id": b["id"]}, {"$set": {"tg_state": "not_configured"}})
        return
    kind = payload.get("kind") or "new"
    cat = await db.resource_categories.find_one({"id": b["category_id"]}, {"_id": 0}) or {}
    used = None
    if cat.get("capacity"):
        free = await bk.availability(cat, b["start_local"], b["end_local"])
        used = int(cat["capacity"]) - free
    conv = await db.conversations.find_one({"id": b.get("conversation_id")}, {"_id": 0}) if b.get("conversation_id") else None
    base = s.get("public_base") or ""
    text = cards.booking_card({**b, "capacity": cat.get("capacity")}, lang=s.get("language") or "en",
                              kind=b.get("tg_kind") or "new", channel=CHANNEL.get((conv or {}).get("channel"), "Panel"),
                              last_message=b.get("tg_last_message") or "", used=used, money=fmt_money(b["estimated_total"], await settings_store.get("business")) if b.get("estimated_total") else "",
                              panel_url=f"{base}/conversations/{b['conversation_id']}" if base and b.get("conversation_id") else "")
    buttons = cards.booking_buttons(b["id"]) if b["status"] == "pending" else None
    try:
        if kind == "update" and b.get("tg_message_id") and str(b.get("tg_chat_id")) == str(s["chat_id"]):
            await tg.edit(token, s["chat_id"], int(b["tg_message_id"]), text, buttons)
        else:
            res = await tg.send(token, s["chat_id"], text, buttons)
            await db.reservations.update_one({"id": b["id"]}, {"$set": {"tg_message_id": res.get("message_id"), "tg_chat_id": str(s["chat_id"])}})
    except tg.TelegramError as exc:
        await db.reservations.update_one({"id": b["id"]}, {"$set": {"tg_state": "error"}})
        await settings_store.set_fields("telegram", {"last_error": str(exc)[:300]})
        raise
    await db.reservations.update_one({"id": b["id"]}, {"$set": {"tg_state": "sent"}})


@periodic(6 * 3600)
async def refresh_instagram_token():
    s = await settings_store.get("instagram")
    token = decrypt(s.get("access_token_enc"))
    exp = s.get("token_expires_at")
    if not token or not exp or (s.get("api_host") or "instagram") != "instagram":
        return
    if exp.tzinfo is None:
        from datetime import timezone
        exp = exp.replace(tzinfo=timezone.utc)
    if exp - now_utc() > timedelta(days=10):
        return
    try:
        data = await ig.refresh_token(token)
        await settings_store.set_fields("instagram", {
            "access_token_enc": encrypt(data["access_token"]),
            "token_expires_at": now_utc() + timedelta(seconds=int(data.get("expires_in", 5184000)))})
        await audit("instagram.token_refreshed", "Токен Instagram обновлён автоматически")
    except Exception as exc:
        await settings_store.set_fields("instagram", {"last_error": f"Обновление токена: {str(exc)[:200]}"})
        await audit("instagram.token_refresh_failed", "Не удалось обновить токен Instagram", level="error")


@task("send_reminders")
async def send_reminders(payload: dict):
    from services.bookings.reminders import send_due
    await send_due()
