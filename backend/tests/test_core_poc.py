"""Phase 1 POC: proves the core pieces in isolation.
Run: cd /app/backend && python tests/test_core_poc.py
"""
import asyncio
import hashlib
import hmac
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DB_NAME"] = "poc_core_test"

from core.db import db, ensure_indexes  # noqa: E402
from services.ai import llm, prompt  # noqa: E402
from services.ai.contract import parse_result  # noqa: E402
from services.bookings import service as bk  # noqa: E402
from services.knowledge import rag  # noqa: E402
from services.settings_store import DEFAULTS  # noqa: E402

OK = []


def check(name, cond, extra=""):
    OK.append(cond)
    print(("PASS " if cond else "FAIL ") + name + (f" — {extra}" if extra else ""))


async def test_rag():
    await db.knowledge_chunks.delete_many({})
    await rag.reindex_item({"id": "k1", "title": "Правила посещения", "kind": "rules",
                            "content": "Вход с 14 лет. После 22:00 только с 18 лет.\n\nЕду и напитки можно приносить свои."})
    await rag.reindex_item({"id": "k2", "title": "Можно ли курить?", "kind": "faq", "content": "Курение в клубе запрещено."})
    await rag.reindex_item({"id": "k3", "title": "Оплата", "kind": "info", "content": "Принимаем карты и наличные. Оплата на ресепшене."})
    r = await rag.search("со скольки лет можно прийти вечером?")
    check("RAG finds age rules", bool(r) and r[0]["item_id"] == "k1", str([x["item_id"] for x in r]))
    r = await rag.search("можно картой оплатить")
    check("RAG finds payment", bool(r) and r[0]["item_id"] == "k3", str([x["item_id"] for x in r]))


async def test_booking_concurrency():
    await db.reservations.delete_many({})
    await db.locks.delete_many({})
    rules = dict(DEFAULTS["booking_rules"], open_24_7=True, min_lead_minutes=0)
    cat = {"id": "ps5", "name": "PlayStation 5", "capacity": 2, "active": True}
    now = bk.club_now(rules["timezone"])
    date = (now.date().toordinal() + 1)
    from datetime import date as d
    day = d.fromordinal(date).isoformat()
    s, e = bk.build_interval(day, "19:00", 120)
    await bk.create_reservation(category=cat, quantity=1, start=s, end=e, rules=rules)
    check("availability after 1 of 2", await bk.availability(cat, s, e) == 1)

    async def attempt():
        try:
            await bk.create_reservation(category=cat, quantity=1, start=s, end=e, rules=rules)
            return True
        except bk.BookingError:
            return False
    results = await asyncio.gather(*[attempt() for _ in range(6)])
    check("6 concurrent requests for last seat -> exactly 1 success", sum(results) == 1, str(results))
    s2, e2 = bk.build_interval(day, "21:00", 60)
    check("adjacent interval is free (no overlap at boundary)", await bk.availability(cat, s2, e2) == 2)
    alt = await bk.find_alternatives(cat, 1, s, e, rules, [cat, {"id": "vip", "name": "VIP", "capacity": 3, "active": True}])
    check("alternatives suggested", bool(alt["times"]) and alt["free_now"] == 0, str(alt))


def test_signature():
    secret = "test_app_secret"
    body = b'{"object":"instagram","entry":[]}'
    sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    from services.instagram.client import valid_signature
    check("signature valid", valid_signature(body, sig, secret))
    check("signature tampered rejected", not valid_signature(body + b" ", sig, secret))


async def test_llm():
    ai = DEFAULTS["ai"]
    business = {"club_name": "CyberHub", "address": "ул. Ленина, 1", "currency": "₽"}
    rules = DEFAULTS["booking_rules"]
    cats = [{"id": "std_pc", "name": "Стандартные компьютеры", "capacity": 20}, {"id": "vip_pc", "name": "VIP-компьютеры", "capacity": 8}]
    tariffs = [{"name": "VIP час", "category_name": "VIP-компьютеры", "price": 250, "unit": "hour"}]
    system = prompt.build_system(ai, business, rules)
    now = bk.club_now(rules["timezone"])
    cases = [
        ("Хочу забронировать два компьютера на 19:00", lambda r: r.intent == "booking" and r.extracted.category is None and r.extracted.quantity == 2 and r.action == "ask_clarification"),
        ("Два VIP на три часа завтра в 19:00", lambda r: r.intent == "booking" and r.extracted.category == "vip_pc" and r.extracted.duration_minutes == 180 and r.extracted.date is not None),
        ("А завтра кто-нибудь будет на смене?", lambda r: (not r.answer_found) or r.action == "handoff"),
        ("Позовите живого администратора", lambda r: r.intent == "human_request"),
        ("Сколько стоит час VIP?", lambda r: r.answer_found and "250" in r.reply_draft),
    ]
    for text, cond in cases:
        user = prompt.build_user(business=business, rules=rules, categories=cats, tariffs=tariffs, knowledge=[],
                                 history=[], draft={}, offered=None, now_local=now, new_messages=[text])
        t0 = time.time()
        try:
            raw = await llm.complete(ai["llm"], system, user)
            res = parse_result(raw)
            check(f"LLM '{text}'", cond(res), f"{time.time()-t0:.1f}s {res.intent}/{res.action} conf={res.confidence} ext={res.extracted.model_dump()} draft={res.reply_draft[:80]!r}")
        except Exception as exc:
            check(f"LLM '{text}'", False, repr(exc)[:300])


async def main():
    await ensure_indexes()
    await test_rag()
    await test_booking_concurrency()
    test_signature()
    await test_llm()
    await db.client.drop_database("poc_core_test")
    print(f"\n{sum(OK)}/{len(OK)} passed")


if __name__ == "__main__":
    asyncio.run(main())
