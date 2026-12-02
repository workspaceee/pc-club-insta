"""Telegram Bot API: manager notifications only."""
import html

import httpx

API = "https://api.telegram.org"


class TelegramError(Exception):
    pass


async def _call(token: str, method: str, payload: dict | None = None) -> dict:
    if not token:
        raise TelegramError("Токен бота не задан")
    try:
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.post(f"{API}/bot{token}/{method}", json=payload or {})
    except httpx.HTTPError as exc:
        raise TelegramError(f"Сеть: {type(exc).__name__}") from exc
    data = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if not data.get("ok"):
        raise TelegramError(data.get("description") or f"HTTP {r.status_code}")
    return data["result"]


async def get_me(token: str) -> dict:
    return await _call(token, "getMe")


async def recent_chats(token: str) -> list[dict]:
    updates = await _call(token, "getUpdates", {"limit": 50, "timeout": 0})
    seen, out = set(), []
    for u in reversed(updates):
        msg = u.get("message") or u.get("channel_post") or u.get("my_chat_member") or {}
        chat = msg.get("chat") or {}
        if chat.get("id") and chat["id"] not in seen:
            seen.add(chat["id"])
            out.append({"id": str(chat["id"]), "type": chat.get("type"),
                        "title": chat.get("title") or " ".join(filter(None, [chat.get("first_name"), chat.get("last_name")])) or chat.get("username")})
    return out


async def send(token: str, chat_id: str, text_html: str) -> dict:
    if not chat_id:
        raise TelegramError("Chat ID не задан")
    return await _call(token, "sendMessage", {"chat_id": chat_id, "text": text_html, "parse_mode": "HTML",
                                               "disable_web_page_preview": True})


FIELD_RU = {"category": "Категория", "quantity": "Количество", "date": "Дата",
            "start_time": "Время", "duration_minutes": "Длительность, мин"}


def handoff_text(*, club: str, customer: dict, conversation_id: str, channel: str, last_message: str,
                 reason: str, collected: dict, status: str, panel_url: str = "") -> str:
    e = html.escape
    who = customer.get("username") and f"@{customer['username']}" or customer.get("name") or customer.get("external_id") or "—"
    lines = [f"<b>🔔 {e(club or 'Клуб')}: нужен администратор</b>",
             f"<b>Клиент:</b> {e(who)} ({e(channel)})",
             f"<b>ID диалога:</b> <code>{e(conversation_id[:12])}</code>",
             f"<b>Причина:</b> {e(reason)}",
             f"<b>Последнее сообщение:</b>\n«{e(last_message[:600])}»"]
    got = [f"• {FIELD_RU.get(k, k)}: {e(str(v))}" for k, v in (collected or {}).items() if v not in (None, "")]
    if got:
        lines.append("<b>Уже выяснено:</b>\n" + "\n".join(got))
    lines.append(f"<b>Статус:</b> {e(status)} — автоответы приостановлены")
    if panel_url:
        lines.append(f"<a href=\"{e(panel_url)}\">Открыть в панели</a>")
    return "\n".join(lines)
