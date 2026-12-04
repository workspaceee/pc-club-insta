"""IMBA Cyber Club (Kaunas): real club profile, zones, prices and knowledge base.

Sources: the price list picture (KAINOS), the Instagram profile @imba_cyberclub and
real admin chats provided by the owner (facts only — no client names, phones or nicks).
Idempotent: re-running replaces only the records created by this script; the old
demo records are soft-deleted (deleted: true), nothing is erased.

Run:  cd /app/backend && python -m scripts.imba_setup
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

from core.db import db  # noqa: E402
from core.utils import new_id, now_utc  # noqa: E402
from services import settings_store  # noqa: E402
from services.knowledge import rag  # noqa: E402

SOURCE = "imba_setup"
DAY, EVENING = ("10:00", "15:00"), ("15:00", "06:00")

SPECS = "Ryzen 7 5800X, 32 ГБ RAM, RTX 4060 8 ГБ"
NAME_EN = {"pc": "PC General", "vip": "PC VIP", "ps5": "PlayStation 5"}  # zone names on the (English) receipt
CATEGORIES = [
    ("pc", "PC — общий зал", 20, "pc",
     f"20 компьютеров: мониторы 1440p 155 Гц, периферия HyperX (мышь, клавиатура, гарнитура), кресла DXRacer Formula. {SPECS}. Для обычной игры."),
    ("vip", "PC VIP", 10, "pc",
     f"VIP-зал на 10 компьютеров с закрывающейся дверью: Samsung Odyssey 240 Гц, клавиатуры и гарнитуры HyperX, беспроводные мыши Logitech Pro X Superlight, кресла DXRacer Formula. {SPECS}. Для соревновательных игр (CS2)."),
    ("ps5", "PlayStation 5", 2, "console",
     "2 приставки PS5 в открытой зоне с диванами (не отдельная комната). Цена — за приставку, а не за человека: до 4 игроков на одну PS5."),
]

# (category key, name, kind, unit, price, duration_minutes, (from, to) or None, conditions)
TARIFFS = [
    ("pc", "PC — дневной час", "tariff", "hour", 3, None, DAY, "Каждый день с 10:00 до 15:00"),
    ("pc", "PC — вечерний час", "tariff", "hour", 5, None, EVENING, "Каждый день с 15:00 до 06:00"),
    ("pc", "PC — пасс 3+1 ч", "package", "package", 14, 240, EVENING, "Платите за 3 часа — играете 4. С 15:00 до 06:00. Пасс действует полгода, часы можно использовать частями"),
    ("pc", "PC — пасс 5+2 ч", "package", "package", 24, 420, EVENING, "Платите за 5 часов — играете 7. С 15:00 до 06:00. Пасс действует полгода"),
    ("pc", "PC — «Вся ночь» 10+3 ч", "package", "package", 40, 780, EVENING, "Visa naktis: платите за 10 часов — играете 13. С 15:00 до 06:00"),
    ("vip", "PC VIP — дневной час", "tariff", "hour", 4, None, DAY, "Каждый день с 10:00 до 15:00"),
    ("vip", "PC VIP — вечерний час", "tariff", "hour", 6, None, EVENING, "Каждый день с 15:00 до 06:00"),
    ("vip", "PC VIP — пасс 3+1 ч", "package", "package", 17, 240, EVENING, "Платите за 3 часа — играете 4. С 15:00 до 06:00. Пасс действует полгода"),
    ("vip", "PC VIP — пасс 5+2 ч", "package", "package", 29, 420, EVENING, "Платите за 5 часов — играете 7. С 15:00 до 06:00. Пасс действует полгода"),
    ("vip", "PC VIP — «Вся ночь» 10+3 ч", "package", "package", 45, 780, EVENING, "Visa naktis: платите за 10 часов — играете 13. С 15:00 до 06:00"),
    ("ps5", "PS5 — час", "tariff", "hour", 8, None, None, "Любое время. Цена за приставку (до 4 игроков)"),
    ("ps5", "PS5 — пасс 3 ч", "package", "package", 20, 180, None, "С 10:00 до 06:00. Цена за приставку"),
    ("ps5", "PS5 — пасс 5 ч", "package", "package", 35, 300, None, "С 10:00 до 06:00. Цена за приставку"),
    (None, "Новым клиентам: PC 3+1 ч с промокодом IMBA2026", "promo", "package", 11, 240, None,
     "Только для новых клиентов и только для PC (общий зал). Вместо 14 € — 11 €. На PS5 промокод не действует"),
    (None, "Новым клиентам: PC VIP 3+1 ч с промокодом IMBA2026", "promo", "package", 14, 240, None,
     "Только для новых клиентов. Вместо 17 € — 14 €"),
]

KNOWLEDGE = [
    ("info", "Зоны клуба и железо",
     "У нас три зоны: PC (общий зал, 20 компьютеров), PC VIP (10 компьютеров, можно закрыть дверь) и PS5 (2 приставки).\n\n"
     "PC-зона: мониторы 1440p 155 Гц, периферия HyperX, кресла DXRacer Formula. VIP: Samsung Odyssey 240 Гц, мыши Logitech Pro X Superlight, "
     "клавиатуры и гарнитуры HyperX, кресла DXRacer. Во всех ПК: Ryzen 7 5800X, 32 ГБ RAM, RTX 4060 8 ГБ. Всё оборудование новое."),
    ("faq", "Чем VIP отличается от обычной зоны?",
     "Главное отличие — мониторы и мыши. VIP — для соревновательных игр вроде CS2: мониторы 240 Гц и беспроводные Logitech Pro X Superlight, "
     "всего 10 ПК и дверь, которую можно закрыть. Общий зал — для обычной игры: мониторы 1440p 155 Гц. Железо в ПК одинаковое."),
    ("faq", "Есть ли отдельная/приватная комната для команды?",
     "Отдельных комнат на 5 человек нет — есть общий зал и VIP-зал на 10 ПК. В VIP можно закрыть дверь, но если придут другие гости, "
     "их тоже посадят туда. Полностью закрыть VIP только для вашей компании можно по договорённости с менеджером — "
     "цену для такого варианта и для буткемпов называет только менеджер."),
    ("faq", "Сколько стоит PS5 и платить ли за каждого игрока?",
     "PS5 — 8 € в час в любое время, пасс на 3 часа — 20 €, на 5 часов — 35 €. Цена за приставку, а не за человека: на одной PS5 могут играть до 4 человек. "
     "Приставки стоят в открытой зоне с удобными диванами, отдельной комнаты нет. На одной PS5 — максимум 4 игрока."),
    ("faq", "Какие игры есть на PS5?",
     "На PS5 есть GTA 6, UFC, FIFA (EA FC) и другие популярные игры. Если нужна конкретная игра — уточните, проверим."),
    ("faq", "Что такое пасс (абонемент) 3+1, 5+2, «Вся ночь»?",
     "Пасс выгоднее почасовой оплаты: 3+1 — платите за 3 часа и получаете 4, 5+2 — платите за 5 и получаете 7, «Вся ночь» 10+3 — платите за 10 и получаете 13. "
     "Пассы на PC и VIP действуют с 15:00 до 06:00. Пасс действует полгода: можно сыграть часть времени и прийти доиграть в другой день."),
    ("promo", "Промокод IMBA2026 для новых клиентов",
     "Для новых клиентов действует промокод IMBA2026 — только на PC: пасс 3+1 часа в общем зале за 11 € вместо 14 €, в VIP — 14 € вместо 17 €. "
     "На PS5 промокод не действует. Другие скидки и акции согласует менеджер."),
    ("rules", "Бронирование",
     "Бронь бесплатная, предоплата не нужна. Бронь держим 15 минут от времени начала — если задерживаетесь, напишите нам. "
     "Если планы изменились, предупредите заранее; для больших компаний и праздников — минимум за 12 часов. "
     "Днём людей мало и можно прийти без брони, вечером и на выходных лучше бронировать заранее. Можно попросить места в одном ряду или конкретные компьютеры — постараемся посадить вместе."),
    ("faq", "Когда в клубе меньше всего людей?",
     "Меньше всего людей с воскресенья по пятницу и днём, во время пар и работы. Ближе к вечеру и в субботу людей больше — лучше бронировать заранее."),
    ("info", "Часы работы",
     "Работаем каждый день, включая праздники и Новый год, с 10:00. Ночью работаем до утра (до 06:00), если в клубе есть гости или брони; "
     "если гостей нет, можем закрыться раньше (около 03:00) — поэтому на ночь лучше заранее написать нам или забронировать."),
    ("info", "Адрес и парковка",
     "Адрес: Vytauto pr. 60, Kaunas. Возле клуба есть парковка: до 18:00 платная, после 18:00 — бесплатная."),
    ("faq", "Можно позвонить?",
     "Сейчас удобнее всего писать нам в Instagram Direct — так отвечаем быстрее всего, здесь же можно оформить бронь."),
    ("info", "Бар, диваны, курение",
     "В клубе есть бар и удобные диваны, которые раскладываются почти в лежачее положение. В помещении можно курить электронные сигареты, включая IQOS."),
    ("faq", "Есть ли аккаунты Steam / CS2 Prime?",
     "Для CS2 у нас есть несколько общих Prime-аккаунтов, но чаще всего они заняты — надёжнее играть со своего. В остальные игры заходите в свой Steam или другой аккаунт. "
     "Если нужной игры нет на ПК, её можно установить по вашей просьбе через ваш аккаунт: обычно это занимает несколько минут, большие игры — дольше."),
    ("faq", "Есть ли руль / гоночный симулятор?",
     "Нет, рулей и гоночных симуляторов (Assetto Corsa, BeamNG) у нас нет."),
    ("faq", "На каких языках можно общаться?",
     "Администраторы говорят на литовском, английском и русском. Экран с ценами в клубе — на литовском, полный прайс можем прислать в Direct."),
    ("info", "Аккаунт гостя в клубе",
     "У каждого гостя есть аккаунт (ник) в клубной системе: на него пополняется баланс и записываются пассы. Новые гости регистрируются у администратора на месте."),
    ("rules", "Что решает только менеджер",
     "Только менеджер (не AI) решает: игру в долг/в кредит, индивидуальные скидки и торг, аренду всего VIP-зала или всего этажа, "
     "буткемпы, турниры, дни рождения и мероприятия (в т.ч. возрастные ограничения игр для детских праздников), любую компанию от 5 человек, "
     "сотрудничество, рекламу, вакансии, призы конкурсов, забытые вещи (их оставляем на ресепшене) и жалобы."),
    ("info", "Турниры и события",
     "В клубе регулярно проходят турниры и акции (FIFA, UFC на PS5 и другие) — следите за Instagram @imba_cyberclub. Условия участия и призы уточняет менеджер."),
]

BUSINESS = {
    "business_name": "IMBA Cyber Club", "club_name": "IMBA Cyber Club",
    "description": "Киберклуб в Каунасе: общий PC-зал (20 ПК), VIP-зал (10 ПК, 240 Гц) и PS5-зона (2 приставки), бар и диваны. For gamers who play hard & chill harder.",
    "address": "Vytauto pr. 60, Kaunas, Lietuva", "phone": "+370 617 05811",
    "email": "", "website": "", "instagram_handle": "@imba_cyberclub",
    "hours_note": "Каждый день, включая праздники. С 10:00; ночью до утра (06:00), если есть гости или брони, иначе можем закрыться около 03:00.",
    "services": "Почасовая игра на PC и PC VIP (дневной и вечерний тариф), пассы 3+1 / 5+2 / «Вся ночь» 10+3, PS5 почасово и пассами, бар.",
    "zones": "PC — общий зал, 20 ПК (1440p 155 Гц). PC VIP — 10 ПК (240 Гц, Logitech Pro X Superlight, закрывающаяся дверь). PS5 — 2 приставки, до 4 игроков на одну. Во всех ПК Ryzen 7 5800X, 32 ГБ, RTX 4060.",
    "extra_info": "Бронь бесплатная, держим 15 минут. Промокод IMBA2026 для новых клиентов (только PC). Парковка у клуба: до 18:00 платная, после — бесплатная.",
    "currency_code": "EUR", "currency": "€", "currency_position": "after", "price_decimals": 0, "is_sample": False,
}

AI = {
    "manager_name": "администратор IMBA",
    "role_instructions": (
        "Ты — администратор киберклуба IMBA Cyber Club в Каунасе (Литва) в Instagram Direct. Клиенты пишут на литовском, английском, русском и украинском — "
        "отвечай на языке клиента. Помогаешь узнать цены, зоны, железо и игры и забронировать PC, PC VIP или PS5. "
        "Для брони уточняй: зона (PC или VIP), сколько мест, когда и на сколько часов. Вопрос о ценах — назови цену по времени суток "
        "и предложи выгодный пасс под нужную длительность. Компания от 5 человек (в любой зоне, в том числе на PS5), дни рождения, "
        "праздники и мероприятия — всегда action=\"handoff\": такие брони оформляет только администратор. "
        "На одной PS5 играют максимум 4 человека; quantity для PS5 — число приставок. "
        "Каждую бронь окончательно подтверждает администратор: не пиши клиенту, что бронь подтверждена, — система сама сообщит."),
    "style": ("Дружелюбно и по-простому, как живой админ клуба: коротко, тепло, без канцелярита. Подстраивайся под клиента: пишет на «ты» — отвечай на «ты», "
              "иначе на «вы». Иногда один смайлик в конце (😉, 🔥, 💪, 🤝), не больше. Заканчивай шагом к брони: «Забронировать?», «На какое время?»."),
    "brevity": "short", "reply_language": "auto", "upsell_enabled": True,
    "upsell_rules": ("Если клиент берёт 3 часа и больше — предложи пасс 3+1, 5+2 или «Вся ночь» 10+3, если он выгоднее почасовой оплаты. "
                     "Один раз мягко упомяни VIP для соревновательных игр (CS2). Не повторяй предложение."),
    "knowledge_top_k": 8,
}

TEMPLATES = {
    "booking_pending": "Места за вами ✅\n🎮 {category} × {quantity}\n📅 {date}, {start}–{end}{total_row}\n\nАдминистратор подтвердит бронь в ближайшее время — пришлём сюда чек 😉",
    "booking_staff_confirmed": "",  # only the receipt picture goes to the client
    "handoff_group": "Для компании от 5 человек бронь оформляет администратор — я уже передал ему ваш запрос, он скоро напишет сюда 🤝",
    "handoff_event": "Праздники и мероприятия мы организуем лично — я передал ваш запрос администратору, он скоро напишет сюда и всё обсудит 🎉",
    "booking_staff_cancelled": "К сожалению, не получилось подтвердить бронь ❌\n🎮 {category} × {quantity}\n📅 {date}, {start}\n\nНапишите, если хотите подобрать другое время — поможем 🤝",
    "greeting": "Привет! 🖖 Это IMBA Cyber Club.",
    "booking_confirmed": "Готово, бронь оформлена ✅\n🎮 {category} × {quantity}\n📅 {date}, {start}–{end}{total_row}\n\nДержим места 15 минут — если задерживаетесь, напишите. Ждём вас! 😉",
    "clarify_category": "Подскажите, какая зона интересует: {categories}? 😉",
}

DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
BOOKING_RULES = {
    "timezone": "Europe/Vilnius", "open_24_7": False,
    "working_hours": {d: {"open": "10:00", "close": "06:00", "closed": False} for d in DAYS},
    "late_hold_minutes": 15, "default_status": "pending", "max_duration_minutes": 780, "min_duration_minutes": 60, "slot_step_minutes": 30, "max_days_ahead": 60,
}

RISK = {"max_quantity": 4, "max_duration_minutes": 780, "max_total": 300}


async def run() -> None:
    now = now_utc()
    # 1. old demo records -> soft delete (data stays in the DB)
    for coll in ("resource_categories", "tariffs", "knowledge_items"):
        await db[coll].update_many({"source": {"$ne": SOURCE}, "deleted": {"$ne": True}},
                                   {"$set": {"deleted": True, "active": False, "updated_at": now}})
    for item in await db.knowledge_items.find({"source": {"$ne": SOURCE}, "deleted": True}, {"_id": 0}).to_list(1000):
        await rag.reindex_item(item)  # inactive item -> its search chunks are removed

    # 2. categories (stable ids per key, so re-runs keep bookings linked)
    ids = {}
    for i, (key, name, cap, kind, desc) in enumerate(CATEGORIES):
        existing = await db.resource_categories.find_one({"source": SOURCE, "key": key}, {"_id": 0, "id": 1})
        cid = existing["id"] if existing else new_id()
        ids[key] = (cid, name)
        await db.resource_categories.update_one({"id": cid}, {"$set": {
            "id": cid, "key": key, "name": name, "capacity": cap, "kind": kind, "description": desc, "active": True, "deleted": False,
            "name_en": NAME_EN.get(key, ""), "sort": i, "source": SOURCE, "updated_at": now}, "$setOnInsert": {"created_at": now}}, upsert=True)

    # 3. tariffs (upsert by name; ones no longer in the list are soft-deleted)
    names = []
    for i, (key, name, kind, unit, price, dur, win, cond) in enumerate(TARIFFS):
        cid, cname = ids[key] if key else (None, "")
        names.append(name)
        await db.tariffs.update_one({"source": SOURCE, "name": name}, {"$set": {
            "name": name, "kind": kind, "category_id": cid, "category_name": cname, "price": price, "unit": unit,
            "duration_minutes": dur, "time_from": win[0] if win else "", "time_to": win[1] if win else "", "conditions": cond,
            "active": True, "deleted": False, "sort": i, "source": SOURCE, "updated_at": now},
            "$setOnInsert": {"id": new_id(), "created_at": now}}, upsert=True)
    await db.tariffs.update_many({"source": SOURCE, "name": {"$nin": names}}, {"$set": {"deleted": True, "active": False, "updated_at": now}})

    # 4. knowledge base (upsert by title, then rebuild its search index)
    titles = []
    for kind, title, content in KNOWLEDGE:
        titles.append(title)
        await db.knowledge_items.update_one({"source": SOURCE, "title": title}, {"$set": {
            "title": title, "content": content, "kind": kind, "tags": ["IMBA"], "active": True, "deleted": False,
            "source": SOURCE, "updated_at": now}, "$setOnInsert": {"id": new_id(), "created_at": now}}, upsert=True)
        doc = await db.knowledge_items.find_one({"source": SOURCE, "title": title}, {"_id": 0})
        await rag.reindex_item(doc)  # replaces only this item's search chunks
    await db.knowledge_items.update_many({"source": SOURCE, "title": {"$nin": titles}}, {"$set": {"deleted": True, "active": False, "updated_at": now}})
    for item in await db.knowledge_items.find({"source": SOURCE, "deleted": True}, {"_id": 0}).to_list(1000):
        await rag.reindex_item(item)

    # 5. settings
    await settings_store.put("business", BUSINESS)
    await settings_store.put("ai", AI)
    await settings_store.put("templates", TEMPLATES)
    await settings_store.put("booking_rules", BOOKING_RULES)
    await settings_store.put("risk", RISK)
    await db.settings.update_one({"_id": "seeded"}, {"$set": {"at": now, "imba_setup": now}}, upsert=True)
    print(f"IMBA: {len(CATEGORIES)} categories, {len(TARIFFS)} tariffs, {len(KNOWLEDGE)} knowledge items")


if __name__ == "__main__":
    asyncio.run(run())
