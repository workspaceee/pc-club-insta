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
        "services": "", "zones": "", "extra_info": "", "currency": "₽", "is_sample": False,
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
        "reminder": "Напоминаем: {date} в {start} у вас бронь — {category} × {quantity} (до {end}). Если задерживаетесь или планы изменились — просто напишите сюда.",
        "late_ok": "Хорошо, ждём вас к {eta}! Место ({category} × {quantity}) держим до {hold_until}.",
        "late_shifted": "Без проблем: сдвинул начало брони на {start}, окончание прежнее — {end}. Ждём вас!",
        "late_ask": "Поняли вас! На сколько примерно задерживаетесь? Ваша бронь: {category} × {quantity} в {start}.",
        "clarify_category": "Уточните, пожалуйста, какая категория вас интересует: {categories}?",
        "clarify_quantity": "Сколько мест нужно забронировать?",
        "clarify_date": "На какую дату оформить бронь?",
        "clarify_time": "На какое время вас записать?",
        "clarify_duration": "На сколько часов планируете играть?",
        "booking_confirmed": "Готово, бронь оформлена: {category} × {quantity}, {date} с {start} до {end}.{total_line} Ждём вас!",
        "booking_pending": "Заявка принята: {category} × {quantity}, {date} с {start} до {end}. Администратор подтвердит её в ближайшее время.",
        "booking_unavailable": "На {date} с {start} до {end} в категории «{category}» свободно мест: {free}.{alternatives} Подойдёт ли вам один из вариантов?",
        "booking_invalid": "К сожалению, так забронировать не получится: {reason}. Давайте подберём другое время.",
        "attachment": "Спасибо! Я могу работать только с текстом — напишите, пожалуйста, ваш вопрос словами.",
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
    "instagram": {
        "app_id": "", "app_secret_enc": "", "verify_token_enc": "", "access_token_enc": "",
        "ig_user_id": "", "username": "", "token_expires_at": None, "connected": False,
        "enabled": True, "last_webhook_at": None, "last_send_at": None, "last_error": "",
        "subscribed": False, "permissions": [],
    },
    "telegram": {
        "bot_token_enc": "", "chat_id": "", "bot_username": "", "enabled": True,
        "last_test_at": None, "last_error": "",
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
