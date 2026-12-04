"""Staff cards in Telegram (HTML): booking requests with Confirm / Cancel buttons and handoff alerts.
Language of the cards: settings telegram.language — "en" (default) or "ru". Buttons are always English."""
import html
from datetime import datetime

LINE = "━━━━━━━━━━━━━━"
WD = {"en": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], "ru": ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]}
MON = {"en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
       "ru": ["янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"]}

T = {
    "en": {
        "new": "🎮 NEW BOOKING · needs confirmation", "changed": "✏️ BOOKING CHANGED · needs confirmation",
        "seats_used": "Taken at that time: {used}/{cap} (incl. this one)", "price": "≈ {total}",
        "waiting": "⏳ Waiting for staff", "confirmed": "✅ Confirmed by {who} · {at}", "cancelled": "❌ Cancelled by {who} · {at}",
        "client_cancelled": "🚫 Cancelled by the client · {at}", "receipt": "🧾 Receipt sent to the client",
        "late": "⏱ Client is late, arrives ~{eta}", "handoff": "🔔 STAFF NEEDED", "reason": "Reason",
        "collected": "Already known", "paused": "⏸ Auto-replies paused — answer in Instagram or in the panel",
        "open": "Open in panel", "test": "🧪 Test message — the bot is connected", "h": "h",
        "fields": {"category": "Zone", "quantity": "Seats", "date": "Date", "start_time": "Time", "duration_minutes": "Duration, min"},
    },
    "ru": {
        "new": "🎮 НОВАЯ БРОНЬ · нужно подтверждение", "changed": "✏️ БРОНЬ ИЗМЕНЕНА · нужно подтверждение",
        "seats_used": "Занято в это время: {used}/{cap} (с этой бронью)", "price": "≈ {total}",
        "waiting": "⏳ Ждёт решения администратора", "confirmed": "✅ Подтвердил(а) {who} · {at}", "cancelled": "❌ Отменил(а) {who} · {at}",
        "client_cancelled": "🚫 Клиент отменил бронь · {at}", "receipt": "🧾 Чек отправлен клиенту",
        "late": "⏱ Клиент опаздывает, будет ~{eta}", "handoff": "🔔 НУЖЕН АДМИНИСТРАТОР", "reason": "Причина",
        "collected": "Уже выяснено", "paused": "⏸ Автоответы на паузе — ответьте в Instagram или в панели",
        "open": "Открыть в панели", "test": "🧪 Тестовое сообщение — бот подключён", "h": "ч",
        "fields": {"category": "Зона", "quantity": "Мест", "date": "Дата", "start_time": "Время", "duration_minutes": "Длительность, мин"},
    },
}

# handoff reason by code — English labels (the Russian reason text is shown as is for "ru")
REASON_EN = {
    "forced_topic": "Sensitive topic — a person must answer", "complaint": "Complaint or conflict", "human_request": "Client asks for a person",
    "unknown": "No confirmed answer in the knowledge base", "low_confidence": "AI is not sure about the answer",
    "ambiguous": "Request still unclear after clarifications", "limit_quantity": "Big group — staff decides",
    "limit_duration": "Very long session — staff decides", "limit_total": "Large amount — staff decides", "ai_error": "AI did not respond",
    "attachment": "Photo / file without text", "send_error": "Could not deliver the reply", "abuse": "Client is rude",
    "late_no_booking": "Client is late but has no booking", "late_over_hold": "Client is late longer than the hold time",
    "cancel_started": "Client wants to cancel a booking that already started", "cancel_late": "Late cancellation",
    "modify_started": "Client wants to move a booking that already started", "modify_late": "Late change of a booking",
    "modify_risk": "Booking change exceeds the limits", "repeat": "Client repeats the same message", "loop": "AI repeats itself",
    "guard_price": "AI wanted to name a price that is not in the tariffs", "guard_claim": "AI wanted to confirm without a booking",
    "guard_contact": "AI wanted to send an unknown contact",
}


def _l(lang: str) -> dict:
    return T.get(lang, T["en"])


def nice_date(d: str, lang: str = "en") -> str:
    try:
        dt = datetime.strptime(d[:10], "%Y-%m-%d")
    except ValueError:
        return d
    if lang == "ru":
        return f"{WD['ru'][dt.weekday()]}, {dt.day} {MON['ru'][dt.month - 1]}"
    return f"{WD['en'][dt.weekday()]}, {dt.day} {MON['en'][dt.month - 1]}"


def who_of(customer: dict) -> str:
    c = customer or {}
    return c.get("username") and f"@{c['username']}" or c.get("name") or c.get("contact") or c.get("external_id") or "—"


def _hours(minutes: int, lang: str) -> str:
    h = minutes / 60
    return f"{h:g} {_l(lang)['h']}"


def booking_buttons(rid: str) -> list[list[dict]]:
    return [[{"text": "✅ Confirm", "callback_data": f"bk:ok:{rid}"}, {"text": "❌ Cancel", "callback_data": f"bk:no:{rid}"}]]


def booking_card(b: dict, *, lang: str = "en", kind: str = "new", channel: str = "", last_message: str = "",
                 used: int | None = None, money: str = "", panel_url: str = "") -> str:
    """kind: new | changed. The status line follows b['status'] and the staff decision fields."""
    e, t = html.escape, _l(lang)
    dur = int(b.get("duration_minutes") or 0)
    end_day = b["end_local"][:10] != b["start_local"][:10]
    lines = [f"<b>{t['changed' if kind == 'changed' else 'new']}</b>", LINE,
             f"<b>{e(b['category_name'])} × {b['quantity']}</b>",
             f"📅 {e(nice_date(b['start_local'], lang))} · <b>{b['start_local'][11:16]}–{b['end_local'][11:16]}</b>"
             + (" (+1)" if end_day else "") + (f" · {_hours(dur, lang)}" if dur else "")]
    if money:
        lines.append("💶 " + t["price"].format(total=e(money)))
    cap = b.get("capacity")
    if used is not None and cap:
        lines.append("🪑 " + t["seats_used"].format(used=used, cap=cap))
    lines.append(LINE)
    lines.append(f"👤 {e(who_of(b.get('customer') or {}))}" + (f" · {e(channel)}" if channel else ""))
    if last_message:
        lines.append(f"💬 <i>«{e(last_message[:300])}»</i>")
    if b.get("code"):
        lines.append(f"🔖 <code>{e(b['code'])}</code>")
    lines.append("")
    lines.append(status_line(b, lang))
    if b.get("status") == "confirmed" and b.get("receipt_sent"):
        lines.append(t["receipt"])
    if panel_url:
        lines.append(f"<a href=\"{e(panel_url)}\">{t['open']}</a>")
    return "\n".join(lines)


def status_line(b: dict, lang: str = "en") -> str:
    t = _l(lang)
    at = (b.get("decided_at_local") or "")[11:16]
    if b.get("status") == "pending":
        return t["waiting"]
    if b.get("status") == "confirmed":
        return t["confirmed"].format(who=html.escape(b.get("decided_by") or "staff"), at=at).rstrip(" ·")
    if b.get("status") == "cancelled":
        if b.get("cancel_reason") in ("client", "replaced_by_client"):
            return t["client_cancelled"].format(at=at).rstrip(" ·")
        return t["cancelled"].format(who=html.escape(b.get("decided_by") or "staff"), at=at).rstrip(" ·")
    if b.get("status") == "completed":
        return "🏁 Completed" if lang == "en" else "🏁 Завершена"
    return f"• {html.escape(str(b.get('status')))}"


def handoff_text(*, club: str, customer: dict, conversation_id: str, channel: str, last_message: str,
                 reason: str, collected: dict, status: str, panel_url: str = "", lang: str = "ru", code: str = "") -> str:
    e, t = html.escape, _l(lang)
    reason_txt = (REASON_EN.get(code) or REASON_EN.get((code or "").split(":")[0]) or reason) if lang == "en" else reason
    lines = [f"<b>{t['handoff']} · {e(club or 'Club')}</b>", LINE,
             f"👤 {e(who_of(customer))} · {e(channel)}",
             f"❓ <b>{t['reason']}:</b> {e(reason_txt)}",
             f"💬 <i>«{e(last_message[:600])}»</i>"]
    got = [f"{t['fields'].get(k, k)}: <b>{e(str(v))}</b>" for k, v in (collected or {}).items() if v not in (None, "")
           and k in t["fields"]]
    if got:
        lines.append(f"📋 {t['collected']}: " + " · ".join(got))
    lines += [LINE, t["paused"], f"🆔 <code>{e(conversation_id[:12])}</code>"]
    if panel_url:
        lines.append(f"<a href=\"{e(panel_url)}\">{t['open']}</a>")
    return "\n".join(lines)
