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


async def send(token: str, chat_id: str, text_html: str, buttons: list[list[dict]] | None = None) -> dict:
    if not chat_id:
        raise TelegramError("Chat ID не задан")
    payload = {"chat_id": chat_id, "text": text_html, "parse_mode": "HTML", "disable_web_page_preview": True}
    if buttons:
        payload["reply_markup"] = {"inline_keyboard": buttons}
    return await _call(token, "sendMessage", payload)


async def edit(token: str, chat_id: str, message_id: int, text_html: str, buttons: list[list[dict]] | None = None) -> dict:
    payload = {"chat_id": chat_id, "message_id": message_id, "text": text_html, "parse_mode": "HTML",
               "disable_web_page_preview": True, "reply_markup": {"inline_keyboard": buttons or []}}
    try:
        return await _call(token, "editMessageText", payload)
    except TelegramError as exc:
        if "message is not modified" in str(exc):
            return {}
        raise


async def answer_callback(token: str, callback_id: str, text: str = "", alert: bool = False) -> None:
    try:
        await _call(token, "answerCallbackQuery", {"callback_query_id": callback_id, "text": text[:190], "show_alert": alert})
    except TelegramError:
        pass  # the button spinner just times out


async def set_webhook(token: str, url: str, secret: str) -> dict:
    return await _call(token, "setWebhook", {"url": url, "secret_token": secret, "drop_pending_updates": False,
                                             "allowed_updates": ["callback_query", "message", "my_chat_member"]})


async def delete_webhook(token: str) -> dict:
    return await _call(token, "deleteWebhook", {"drop_pending_updates": False})


async def webhook_info(token: str) -> dict:
    return await _call(token, "getWebhookInfo")


from services.telegram.cards import handoff_text  # noqa: E402,F401  (re-exported)
