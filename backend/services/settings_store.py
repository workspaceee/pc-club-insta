"""Singleton settings documents edited from the admin panel and loaded by the
backend on every processing run (no code changes / redeploys needed)."""
import copy

from core.db import db
from core.utils import now_utc

DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]

DEFAULTS: dict[str, dict] = {
    "business": {
        "business_name": "", "club_name": "", "description": "", "address": "", "phone": "",
        "email": "", "website": "", "instagram_handle": "", "hours_note": "",
        "services": "", "zones": "", "extra_info": "", "is_sample": False,
        # money: ISO code + symbol shown to clients, symbol position and decimals (see core/money.py)
        "currency_code": "RUB", "currency": "₽", "currency_position": "after", "price_decimals": 0,
    },
    "ai": {
        "manager_name": "Алина",
        "role_instructions": "Ты — администратор компьютерного клуба в Instagram Direct. Помогаешь клиентам узнать цены, правила и забронировать места.",
        "style": "Спокойно, вежливо, по-деловому. На «вы». Без шуток, без лишних вступлений и смайликов.",
        "brevity": "short",
        "reply_language": "auto",
        "upsell_enabled": True,
        "upsell_rules": "Мягко упомяни VIP-вариант один раз, когда клиент выбирает категорию. Не повторяй предложение.",
        "greet_first_message": True,
        "auto_reply_enabled": True,
        "history_messages": 14,
        "knowledge_top_k": 5,
        "llm": {
            "provider": "emergent",          # emergent | openrouter
            "model": "claude-sonnet-5-5",     # emergent: model id; openrouter: e.g. anthropic/claude-sonnet-4.5
            "emergent_family": "anthropic",
            "api_key_enc": "",
            "base_url": "https://openrouter.ai/api/v1",
            "temperature": 0.2,
            "max_tokens": 1200,
        },
    },
    "templates": {
        "greeting": "Здравствуйте! Меня зовут {manager_name}, я администратор {club_name}.",
        "handoff": "По этому вопросу мне нужно уточнить информацию у администратора. Я передам ему ваше сообщение, и сотрудник свяжется с вами.",
        "handoff_group": "Для компании от 5 человек бронь оформляет администратор — я уже передал ему ваш запрос, он скоро напишет сюда 🤝",
        "handoff_event": "Праздники и мероприятия мы организуем лично — я передал ваш запрос администратору, он скоро напишет сюда и всё обсудит 🎉",
        "reminder": "Напоминаем: {date} в {start} у вас бронь — {category} × {quantity} (до {end}). Если задерживаетесь или планы изменились — просто напишите сюда.",
        "booking_changed": "Мы обновили вашу бронь: {category} × {quantity}, {date} с {start} до {end}. Если что-то не так — напишите сюда.",
        "booking_cancelled": "Ваша бронь {category} × {quantity} на {date} в {start} отменена. Если это ошибка или хотите выбрать другое время — напишите сюда.",
        "late_ok": "Хорошо, ждём вас к {eta}! Место ({category} × {quantity}) держим до {hold_until}.",
        "late_shifted": "Без проблем: сдвинул начало брони на {start}, окончание прежнее — {end}. Ждём вас!",
        "late_ask": "Поняли вас! На сколько примерно задерживаетесь? Ваша бронь: {category} × {quantity} в {start}.",
        "clarify_category": "Уточните, пожалуйста, какая категория вас интересует: {categories}?",
        "clarify_quantity": "Сколько мест нужно забронировать?",
        "clarify_date": "На какую дату оформить бронь?",
        "clarify_time": "На какое время вас записать?",
        "clarify_duration": "На сколько часов планируете играть?",
        "booking_confirmed": "Готово, бронь оформлена ✅\n🎮 {category} × {quantity}\n📅 {date}, {start}–{end}{total_row}\n\nЖдём вас!",
        "booking_pending": "Заявка принята ✅ Места за вами:\n🎮 {category} × {quantity}\n📅 {date}, {start}–{end}{total_row}\n\nАдминистратор подтвердит бронь в ближайшее время — и мы пришлём сюда чек.",
        "booking_staff_confirmed": "",  # empty: the client gets only the receipt picture
        "booking_staff_cancelled": "К сожалению, не получилось подтвердить бронь ❌\n🎮 {category} × {quantity}\n📅 {date}, {start}\n\nНапишите, если хотите подобрать другое время — поможем.",
        "booking_unavailable": "На {date} с {start} до {end} в категории «{category}» свободно мест: {free}.{alternatives} Подойдёт ли вам один из вариантов?",
        "booking_invalid": "К сожалению, так забронировать не получится: {reason}. Давайте подберём другое время.",
        "attachment": "Спасибо! Я могу работать только с текстом — напишите, пожалуйста, ваш вопрос словами.",
        "thanks": "Пожалуйста! Если появятся вопросы — пишите.",
        "thanks_booking": "Пожалуйста! Ждём вас {date} в {start}.",
        "offtopic": "Я помогаю с бронированием и вопросами о нашем клубе. Подсказать цены или свободные места?",
        "abuse": "Давайте общаться уважительно — тогда я быстрее помогу. Что вас интересует: бронь или вопрос о клубе?",
        "booking_info": "Ваши брони: {bookings}. Если нужно что-то изменить или отменить — напишите.",
        "booking_none": "Активных броней на вас не вижу. Хотите забронировать?",
        "booking_which": "У вас несколько броней: {bookings}. Какую имеете в виду? Напишите номер.",
        "cancel_ok": "Готово, бронь {category} × {quantity} на {date} в {start} отменена. Будем рады видеть вас в другой раз!",
        "modify_ok": "Готово, бронь изменена: {category} × {quantity}, {date} с {start} до {end}.{total_line}",
        "modify_unavailable": "На это время свободно мест: {free}, поэтому изменить не получилось. Ваша бронь остаётся прежней: {category} × {quantity}, {date} с {start} до {end}.{alternatives}",
        "modify_nothing": "Что именно изменить в брони: время, длительность, количество мест или категорию?",
        "availability": "{when} свободно: {free}. Забронировать?",
        "availability_closed": "{when} клуб закрыт. Часы работы: {hours}.",
        "price_quote": "{category} × {quantity} на {hours} — ориентировочно {total}. Оформить бронь?",
    },
    "risk": {
        "confidence_threshold": 0.7,
        "auto_resume_hours": 12,  # handed-off chat returns to AI if staff were silent this long and the client writes again
        "handoff_on": {
            "complaint": True, "human_request": True, "unknown": True,
            "ambiguous": True, "attachment": False, "api_error": True,
        },
        "forced_topics": ["возврат денег", "конфликт", "травма", "полиция", "угроза"],
        "forced_keywords": ["жалоба", "позовите администратора", "живой человек", "верните деньги"],
        "max_quantity": 6,
        "max_duration_minutes": 480,
        "max_total": 15000,
        "max_clarifications": 3,
        "pause_on_manual_reply": True,
        "telegram_notify": True,
    },
    "booking_rules": {
        "timezone": "Europe/Moscow",
        "open_24_7": False,
        "working_hours": {d: {"open": "10:00", "close": "06:00", "closed": False} for d in DAYS},
        "late_hold_minutes": 15,          # booking is held this long after its start
        "late_policy": "shift",           # "shift" — move the start (end stays), "handoff" — manager decides
        "reminders_enabled": True,
        "reminder_minutes_before": 60,  # demo: night package 22:00–06:00 fits
        "slot_step_minutes": 30,
        "min_duration_minutes": 60,
        "max_duration_minutes": 720,
        "min_lead_minutes": 15,
        "max_days_ahead": 30,
        "default_status": "confirmed",
    },
    "brain": {
        # "Мозг администратора": which situations the AI handles by itself and with which limits
        "client_cancel": True,              # client may cancel his booking in the chat
        "cancel_min_minutes_before": 0,     # later than this before the start -> manager decides
        "client_modify": True,              # client may move / extend / change seats of his booking
        "modify_min_minutes_before": 0,
        "answer_booking_info": True,        # "во сколько у меня бронь?"
        "availability_answers": True,       # "есть свободные VIP сейчас?" — counted by the system
        "price_quotes": True,               # "сколько будет 3 часа VIP на двоих?" — calculated by tariffs
        "thanks_replies": True,             # "спасибо", "ок" -> short closing reply, no extra questions
        "offtopic_reply": True,             # questions not about the club -> polite redirect
        "abuse_handoff_after": 2,           # rude messages: first a polite boundary, then a manager
        "repeat_handoff_after": 3,          # the client repeats the same message N times -> manager
        "side_answers": True,               # answer an extra question asked together with a booking
        "guard_prices": True,               # never send a price that is not in the tariffs
        "guard_claims": True,               # never send "бронь подтверждена" unless the system created it
        "guard_contacts": True,             # never send phones / links that are not in the club profile
        "guard_loops": True,                # same AI answer twice in a row -> manager
        "honest_bot": True,                 # "ты бот?" -> honest answer that this is the club assistant
        "group_handoff": True,              # company of N+ people / birthday / event -> manager, no booking
        "group_handoff_from": 5,
    },
    "instagram": {
        "app_id": "", "app_secret_enc": "", "verify_token_enc": "", "access_token_enc": "",
        "ig_user_id": "", "username": "", "token_expires_at": None, "connected": False,
        "enabled": True, "last_webhook_at": None, "last_send_at": None, "last_error": "",
        "subscribed": False, "permissions": [],
    },
    "telegram": {
        "bot_token_enc": "", "chat_id": "", "bot_username": "", "enabled": True,
        "last_test_at": None, "last_error": "",
        "language": "en",            # language of the staff cards in Telegram: "en" | "ru"
        "webhook_secret": "", "webhook_url": "", "webhook_error": "", "seen_chats": [],
    },
}


def _merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


async def get(key: str) -> dict:
    doc = await db.settings.find_one({"_id": key}) or {}
    doc.pop("_id", None)
    doc.pop("updated_at", None)
    return _merge(DEFAULTS[key], doc)


async def put(key: str, values: dict) -> dict:
    current = await get(key)
    merged = _merge(current, values)
    await db.settings.update_one({"_id": key}, {"$set": {**merged, "updated_at": now_utc()}}, upsert=True)
    return merged


async def set_fields(key: str, fields: dict) -> None:
    await db.settings.update_one({"_id": key}, {"$set": {**fields, "updated_at": now_utc()}}, upsert=True)
