"""Builds the system prompt + context. Only relevant data is passed to the model."""
import json
from datetime import datetime, timedelta

RU_WEEKDAYS = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]
DAY_RU = {"mon": "Пн", "tue": "Вт", "wed": "Ср", "thu": "Чт", "fri": "Пт", "sat": "Сб", "sun": "Вс"}

SCHEMA = """{
  "intent": "booking" | "business_question" | "complaint" | "human_request" | "greeting" | "other",
  "confidence": number 0..1,
  "extracted": {"category": category_id or null, "quantity": int or null, "date": "YYYY-MM-DD" or null,
                "start_time": "HH:MM" or null, "duration_minutes": int or null},
  "action": "reply" | "ask_clarification" | "check_availability" | "create_booking" | "handoff",
  "answer_found": true if the answer is fully supported by DATA below, else false,
  "sources": [ids/labels of DATA blocks you used, e.g. "profile", "hours", "tariffs", "categories", "kb:<item_id>"],
  "customer_agrees": true if the client accepted an offered alternative,
  "handoff_required": bool,
  "handoff_reason": short reason in Russian or null,
  "reply_draft": "message to the client"
}"""


def hours_text(rules: dict) -> str:
    if rules.get("open_24_7"):
        return "Круглосуточно, 24/7"
    parts = []
    for d, label in DAY_RU.items():
        h = (rules.get("working_hours") or {}).get(d) or {}
        parts.append(f"{label}: выходной" if h.get("closed") else f"{label}: {h.get('open')}–{h.get('close')}")
    return "; ".join(parts)


def build_system(ai: dict, business: dict, rules: dict) -> str:
    brevity = {"short": "1–3 коротких предложения", "medium": "до 5 предложений"}.get(ai.get("brevity"), "1–3 коротких предложения")
    lang = "Отвечай на языке клиента." if ai.get("reply_language", "auto") == "auto" else f"Отвечай на языке: {ai.get('reply_language')}."
    upsell = (f"Дополнительные предложения разрешены: {ai.get('upsell_rules')}. Только то, что есть в ДАННЫХ."
              if ai.get("upsell_enabled") else "Не предлагай дополнительные услуги.")
    club = business.get("club_name") or business.get("business_name") or "клуб"
    return f"""Ты — {ai.get('manager_name') or 'администратор'}, администратор первой линии компьютерного клуба «{club}».
Роль и инструкции владельца: {ai.get('role_instructions')}
Стиль: {ai.get('style')} Длина ответа: {brevity}. {lang}
Ты — администратор, а не собеседник: не поддерживай светскую беседу, помогай завершить задачу клиента.
{upsell}

ЖЁСТКИЕ ПРАВИЛА:
1. Используй ТОЛЬКО факты из блока ДАННЫЕ. Никаких цен, часов, акций, сотрудников, правил или наличия мест из общих знаний.
2. Если ответа нет в ДАННЫХ или данные противоречат друг другу — answer_found=false, action="handoff". Не угадывай (пример: «кто завтра на смене?» без графика смен → handoff).
3. Жалоба, конфликт, требование исключения из правил → intent="complaint". Просьба позвать человека/администратора → intent="human_request".
4. Бронирование: извлеки category (ТОЛЬКО id из списка категорий), quantity, date, start_time, duration_minutes. Учитывай УЖЕ СОБРАННЫЕ данные и не спрашивай повторно то, что клиент уже сказал.
   Дату заполняй только если клиент её назвал («сегодня», «завтра», «в пятницу», «5 декабря») — иначе null. Не считай «сегодня» по умолчанию.
   «компьютер» без уточнения стандарт/VIP — категория НЕИЗВЕСТНА (null). «3 часа» = 180 минут. «до 22:00» — вычисли длительность.
   Если чего-то не хватает — action="ask_clarification" и в reply_draft спроси одним коротким сообщением только недостающее. Если всё известно — action="create_booking".
   Никогда не пиши, что бронь подтверждена или места есть — это проверяет и сообщает система.
5. Не используй приветствие в начале reply_draft — его добавляет система.
6. confidence — насколько ты уверен в понимании запроса и корректности ответа.

Верни ТОЛЬКО JSON-объект без пояснений по схеме:
{SCHEMA}"""


def build_user(*, business: dict, rules: dict, categories: list[dict], tariffs: list[dict],
               knowledge: list[dict], history: list[dict], draft: dict, offered: dict | None,
               now_local: datetime, new_messages: list[str]) -> str:
    cur = business.get("currency") or "₽"
    profile = {k: business.get(k) for k in ("business_name", "club_name", "description", "address", "phone", "email",
                                            "website", "instagram_handle", "hours_note", "services", "zones", "extra_info") if business.get(k)}
    cats = [{"id": c["id"], "name": c["name"], "description": c.get("description", ""), "capacity": c.get("capacity")}
            for c in categories if c.get("active", True)]
    trf = []
    for t in tariffs:
        if not t.get("active", True):
            continue
        unit = {"hour": "за час", "package": "за пакет", "session": "за сеанс", "item": "за шт."}.get(t.get("unit"), "")
        trf.append({"name": t["name"], "category": t.get("category_name") or "", "price": f"{t.get('price')} {cur} {unit}".strip(),
                    "duration_minutes": t.get("duration_minutes"), "conditions": t.get("conditions", ""), "kind": t.get("kind", "tariff")})
    kb = [{"id": f"kb:{k['item_id']}", "title": k["title"], "text": k["text"]} for k in knowledge]
    week = [f"{(now_local + timedelta(days=i)).strftime('%Y-%m-%d')} ({RU_WEEKDAYS[(now_local + timedelta(days=i)).weekday()]})" for i in range(8)]
    hist = "\n".join(f"{'Клиент' if m['direction'] == 'in' else 'Администратор'}: {m.get('text') or '[вложение]'}" for m in history) or "(нет)"
    data = {
        "profile": profile, "hours": hours_text(rules), "categories": cats, "tariffs": trf, "knowledge": kb,
    }
    return f"""ТЕКУЩЕЕ ВРЕМЯ КЛУБА: {now_local.strftime('%Y-%m-%d %H:%M')} ({RU_WEEKDAYS[now_local.weekday()]}). Ближайшие даты: {', '.join(week)}.

ДАННЫЕ (единственный источник фактов):
{json.dumps(data, ensure_ascii=False, indent=1)}

УЖЕ СОБРАНО ДЛЯ БРОНИ: {json.dumps(draft or {}, ensure_ascii=False)}
ПРЕДЛОЖЕННЫЕ РАНЕЕ АЛЬТЕРНАТИВЫ: {json.dumps(offered or {}, ensure_ascii=False)}

ИСТОРИЯ ДИАЛОГА:
{hist}

НОВОЕ СООБЩЕНИЕ КЛИЕНТА:
{chr(10).join(new_messages)}

Верни JSON."""
