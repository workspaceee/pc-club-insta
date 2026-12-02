"""Initial sample data (clearly marked) so the panel and the test chat work on a
fresh install. Everything is editable from the panel."""
from core.db import db
from core.utils import new_id, now_utc
from services import settings_store
from services.knowledge import rag

CATEGORIES = [
    ("Стандартные компьютеры", 20, "pc", "RTX 4060, 144 Гц, общий зал"),
    ("VIP-компьютеры", 8, "pc", "RTX 4080, 240 Гц, кресла DXRacer, отдельная зона"),
    ("Standard Room", 2, "room", "Закрытая комната на 5 ПК"),
    ("VIP Room", 1, "room", "Комната на 5 VIP-ПК с диваном"),
    ("PlayStation 5", 2, "console", "PS5 + телевизор 65\", до 4 игроков"),
]


async def seed() -> None:
    if await db.settings.find_one({"_id": "seeded"}):
        return
    ids = {}
    for i, (name, cap, kind, desc) in enumerate(CATEGORIES):
        cid = new_id()
        ids[name] = cid
        await db.resource_categories.insert_one({"id": cid, "name": name, "capacity": cap, "kind": kind, "description": desc,
                                                 "active": True, "sort": i, "created_at": now_utc(), "updated_at": now_utc()})
    tariffs = [
        ("Стандарт — час", "Стандартные компьютеры", 150, "hour", None, ""),
        ("VIP — час", "VIP-компьютеры", 250, "hour", None, ""),
        ("Standard Room — час", "Standard Room", 600, "hour", None, "Цена за всю комнату"),
        ("VIP Room — час", "VIP Room", 1100, "hour", None, "Цена за всю комнату"),
        ("PS5 — час", "PlayStation 5", 400, "hour", None, ""),
        ("Ночной пакет (стандарт)", "Стандартные компьютеры", 600, "package", 480, "С 22:00 до 06:00, при оплате до 23:00"),
    ]
    for i, (name, cat, price, unit, dur, cond) in enumerate(tariffs):
        await db.tariffs.insert_one({"id": new_id(), "name": name, "kind": "package" if unit == "package" else "tariff",
                                     "category_id": ids[cat], "category_name": cat, "price": price, "unit": unit,
                                     "duration_minutes": dur, "conditions": cond, "active": True, "sort": i,
                                     "created_at": now_utc(), "updated_at": now_utc()})
    knowledge = [
        ("faq", "С какого возраста можно прийти?", "С 14 лет. После 22:00 — только с 18 лет, нужен документ."),
        ("faq", "Можно ли прийти со своей едой?", "Свои напитки в закрытой таре можно. Еду — только в зоне отдыха, не за компьютерами."),
        ("faq", "Как можно оплатить?", "Оплата на ресепшене: банковские карты, СБП и наличные. Предоплата за бронь не требуется."),
        ("rules", "Правила бронирования и отмены", "Бронь держится 15 минут от времени начала, затем место может быть отдано другому гостю.\n\nОтменить бронь можно бесплатно, написав нам в Direct."),
        ("info", "Парковка и как добраться", "Вход со двора, вывеска «Киберклуб». Бесплатная парковка у здания на 10 машин."),
    ]
    for kind, title, content in knowledge:
        doc = {"id": new_id(), "title": title, "content": content, "kind": kind, "tags": ["пример"], "active": True,
               "source": "sample", "created_at": now_utc(), "updated_at": now_utc()}
        await db.knowledge_items.insert_one(doc)
        await rag.reindex_item(doc)
    await settings_store.put("business", {
        "business_name": "ООО «Пример»", "club_name": "CyberHub (пример)",
        "description": "Компьютерный клуб: общий зал, VIP-зона, закрытые комнаты и PlayStation 5. ПРИМЕР — замените своими данными.",
        "address": "г. Москва, ул. Примерная, 1", "phone": "+7 (900) 000-00-00", "instagram_handle": "@cyberhub_example",
        "services": "Почасовая игра, ночные пакеты, закрытые комнаты для команд, PlayStation 5, напитки и снеки на ресепшене.",
        "currency": "₽", "is_sample": True})
    await db.settings.update_one({"_id": "seeded"}, {"$set": {"at": now_utc()}}, upsert=True)
