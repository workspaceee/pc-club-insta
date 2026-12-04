"""Staff decision flow WITHOUT the AI model and without a real Telegram bot:
pending booking in a dialog -> Telegram button webhook (Confirm / Cancel) -> what the client receives.
Checks: confirm -> client gets ONLY the receipt picture (no text); second press -> "already confirmed";
cancel -> client gets ONLY a text message; pending seats are held (conflict).
Usage: cd /app/backend && python tests/scenario_staff_decision.py"""
import asyncio
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
from motor.motor_asyncio import AsyncIOMotorClient  # noqa: E402

B = "http://localhost:8001/api"
SECRET = "scenario-secret"
CHAT = "-100777"
db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ok_all = True


def check(name, cond, extra=""):
    global ok_all
    ok_all &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name + (f" — {extra}" if extra else ""))


def post(path, body, headers=None):
    r = urllib.request.Request(B + path, data=json.dumps(body).encode(), method="POST",
                               headers={"Content-Type": "application/json", **(headers or {})})
    try:
        return urllib.request.urlopen(r).status
    except urllib.error.HTTPError as e:
        return e.code


async def make(conv_id: str, start: str, qty: int = 1) -> dict:
    from services.bookings import service as bk
    from services import settings_store
    cat = await db.resource_categories.find_one({"active": True, "kind": "console"}, {"_id": 0}) or \
        await db.resource_categories.find_one({"active": True}, {"_id": 0})
    rules = await settings_store.get("booking_rules")
    end = (datetime.strptime(start, bk.FMT) + timedelta(hours=2)).strftime(bk.FMT)
    return await bk.create_reservation(category=cat, quantity=qty, start=start, end=end, rules=rules, status="pending",
                                       customer={"name": "Staff flow test", "username": "staff_flow_test", "channel": "simulator"},
                                       conversation_id=conv_id, source="ai", tariffs=[])


def press(rid: str, action: str, n: int) -> int:
    upd = {"update_id": n, "callback_query": {"id": f"cb{n}", "from": {"id": 5, "username": "karolis"}, "data": f"bk:{action}:{rid}",
                                              "message": {"message_id": 10, "chat": {"id": int(CHAT)}}}}
    return post("/telegram/webhook", upd, {"X-Telegram-Bot-Api-Secret-Token": SECRET})


async def outbound(conv_id: str) -> list[dict]:
    for _ in range(20):
        msgs = await db.messages.find({"conversation_id": conv_id, "direction": "out"}, {"_id": 0}).sort("created_at", 1).to_list(50)
        if msgs and all(m.get("state") in ("sent", "failed", "cancelled") for m in msgs):
            return msgs
        await asyncio.sleep(0.5)
    return msgs


async def main():
    from core.utils import new_id, now_utc
    old_tg = await db.settings.find_one({"_id": "telegram"}) or {}
    await db.settings.update_one({"_id": "telegram"}, {"$set": {"webhook_secret": SECRET, "chat_id": CHAT}}, upsert=True)
    day = (datetime.utcnow() + timedelta(days=5)).strftime("%Y-%m-%d")
    try:
        conv_id = new_id()
        await db.conversations.insert_one({"id": conv_id, "customer_id": new_id(), "channel": "simulator", "status": "AUTO",
                                           "customer": {"name": "Staff flow test", "username": "staff_flow_test", "external_id": "x"},
                                           "client_lang": "ru", "booking_draft": {}, "created_at": now_utc(), "last_message_at": now_utc(),
                                           "last_inbound_at": now_utc()})
        b1 = await make(conv_id, f"{day}T18:00")
        b2 = await make(conv_id, f"{day}T18:00")
        check("two pending bookings hold both PS5", b1["status"] == b2["status"] == "pending")
        try:
            await make(conv_id, f"{day}T19:00")
            check("third booking over capacity is refused (pending seats count)", False)
        except Exception as e:  # BookingError
            check("third booking over capacity is refused (pending seats count)", getattr(e, "code", "") == "unavailable", str(e))

        check("webhook without secret -> 403", post("/telegram/webhook", {"update_id": 1}) == 403)
        check("press Confirm -> 200", press(b1["id"], "ok", 2) == 200)
        r1 = await db.reservations.find_one({"id": b1["id"]}, {"_id": 0})
        check("booking confirmed via telegram", r1["status"] == "confirmed" and r1.get("decided_via") == "telegram", r1["status"])
        check("press Confirm again -> state unchanged", press(b1["id"], "ok", 3) == 200 and
              (await db.reservations.find_one({"id": b1["id"]}))["status"] == "confirmed")
        check("press Cancel after Confirm -> still confirmed", press(b1["id"], "no", 4) == 200 and
              (await db.reservations.find_one({"id": b1["id"]}))["status"] == "confirmed")
        msgs = await outbound(conv_id)
        receipts = [m for m in msgs if m.get("kind") == "receipt"]
        check("exactly one receipt message", len(receipts) == 1, str(len(receipts)))
        if receipts:
            m = receipts[0]
            check("receipt message has NO text (picture only)", not (m.get("text") or "").strip(), repr(m.get("text")))
            att = (m.get("attachments") or [{}])[0]
            check("receipt attachment is an image of kind receipt", att.get("type") == "image" and att.get("kind") == "receipt")
            url = att.get("url", "")
            local = B + url[url.index("/api/") + 4:] if "/api/" in url else url
            png = urllib.request.urlopen(local).read()
            check("receipt PNG is served", png[:4] == b"\x89PNG", f"{len(png)} bytes")
        r1 = await db.reservations.find_one({"id": b1["id"]}, {"_id": 0})
        check("receipt is in English even for a Russian-speaking client", r1.get("receipt_lang") == "en", r1.get("receipt_lang"))
        # client changes the booking -> back to pending -> staff confirm again: NO second receipt, same picture link
        await db.reservations.update_one({"id": b1["id"]}, {"$set": {"status": "pending"}})
        try:
            urllib.request.urlopen(local)
            check("no CONFIRMED picture while the booking is pending again", False)
        except urllib.error.HTTPError as e:
            check("no CONFIRMED picture while the booking is pending again", e.code == 404)
        check("re-confirm after a change -> 200", press(b1["id"], "ok", 7) == 200)
        r1b = await db.reservations.find_one({"id": b1["id"]}, {"_id": 0})
        check("re-confirm keeps the same receipt link", r1b.get("receipt_token") == r1.get("receipt_token"))
        msgs = await outbound(conv_id)
        check("still exactly one receipt after re-confirm", len([m for m in msgs if m.get("kind") == "receipt"]) == 1)
        check("picture served again once confirmed", urllib.request.urlopen(local).status == 200)
        conv = await db.conversations.find_one({"id": conv_id}, {"_id": 0})
        check("dialog list shows «🧾 Чек брони», not [вложение]", conv.get("last_text") == "🧾 Чек брони", conv.get("last_text"))

        check("press Cancel on the second booking -> 200", press(b2["id"], "no", 5) == 200)
        r2 = await db.reservations.find_one({"id": b2["id"]}, {"_id": 0})
        check("second booking cancelled by staff", r2["status"] == "cancelled" and r2.get("cancel_reason") == "staff")
        check("press Confirm after Cancel -> still cancelled", press(b2["id"], "ok", 6) == 200 and
              (await db.reservations.find_one({"id": b2["id"]}))["status"] == "cancelled")
        msgs = await outbound(conv_id)
        cancels = [m for m in msgs if m.get("kind") == "booking_update"]
        check("exactly one cancellation message", len(cancels) == 1, str(len(cancels)))
        if cancels:
            check("cancellation is text only (no picture)", (cancels[0].get("text") or "").strip() and not cancels[0].get("attachments"),
                  cancels[0].get("text"))
        print("client messages:", [(m["kind"], (m.get("text") or "")[:60], len(m.get("attachments") or [])) for m in msgs])
    finally:
        await db.reservations.update_many({"customer.name": "Staff flow test", "status": {"$in": ["pending", "confirmed"]}},
                                          {"$set": {"status": "cancelled", "cancel_reason": "test_cleanup"}})
        restore = {k: old_tg.get(k) for k in ("webhook_secret", "chat_id")}
        await db.settings.update_one({"_id": "telegram"}, {"$set": restore})
    print("\nALL PASS" if ok_all else "\nSOME CHECKS FAILED")


asyncio.run(main())
