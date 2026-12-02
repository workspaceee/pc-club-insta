"""Official Instagram API with Instagram Login (graph.instagram.com).
No unofficial libraries, browser automation or cookies."""
import hashlib
import hmac
from urllib.parse import urlencode

import httpx

from core.config import GRAPH_VERSION

IG = f"https://graph.instagram.com/{GRAPH_VERSION}"
SCOPES = "instagram_business_basic,instagram_business_manage_messages"
MAX_TEXT_BYTES = 1000


class InstagramError(Exception):
    def __init__(self, message: str, status: int | None = None, transient: bool = False):
        super().__init__(message)
        self.status = status
        self.transient = transient


def valid_signature(raw: bytes, header: str | None, app_secret: str) -> bool:
    """X-Hub-Signature-256 = HMAC-SHA256(raw body, Meta App Secret)."""
    if not app_secret or not header or not header.startswith("sha256="):
        return False
    supplied = header[7:]
    if len(supplied) != 64:
        return False
    expected = hmac.new(app_secret.encode(), raw, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, supplied)


def authorize_url(app_id: str, redirect_uri: str, state: str) -> str:
    return "https://www.instagram.com/oauth/authorize?" + urlencode({
        "client_id": app_id, "redirect_uri": redirect_uri, "response_type": "code",
        "scope": SCOPES, "state": state,
    })


def _raise(r: httpx.Response, what: str):
    if r.status_code >= 400:
        try:
            err = r.json().get("error", {})
            msg = err.get("message") or r.text[:300]
        except Exception:
            msg = r.text[:300]
        raise InstagramError(f"{what}: {msg}", r.status_code, transient=r.status_code in (429, 500, 502, 503, 504))


async def exchange_code(app_id: str, app_secret: str, redirect_uri: str, code: str) -> dict:
    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.post("https://api.instagram.com/oauth/access_token", data={
            "client_id": app_id, "client_secret": app_secret, "grant_type": "authorization_code",
            "redirect_uri": redirect_uri, "code": code.rstrip("#_")})
        _raise(r, "Обмен кода")
        data = r.json()
        short = data["data"][0] if "data" in data else data
        r = await c.get(f"{IG}/access_token", params={
            "grant_type": "ig_exchange_token", "client_secret": app_secret, "access_token": short["access_token"]})
        _raise(r, "Долгий токен")
        long = r.json()
        return {"access_token": long["access_token"], "expires_in": long.get("expires_in", 0),
                "permissions": short.get("permissions", "")}


async def refresh_token(token: str) -> dict:
    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.get(f"{IG}/refresh_access_token", params={"grant_type": "ig_refresh_token", "access_token": token})
        _raise(r, "Обновление токена")
        return r.json()


async def me(token: str) -> dict:
    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.get(f"{IG}/me", params={"fields": "user_id,username,name", "access_token": token})
        _raise(r, "Профиль")
        return r.json()


async def subscribe(ig_user_id: str, token: str) -> dict:
    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.post(f"{IG}/{ig_user_id}/subscribed_apps", params={"subscribed_fields": "messages", "access_token": token})
        _raise(r, "Подписка на вебхук")
        return r.json()


async def user_profile(igsid: str, token: str) -> dict:
    try:
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.get(f"{IG}/{igsid}", params={"fields": "name,username", "access_token": token})
            return r.json() if r.status_code < 400 else {}
    except httpx.HTTPError:
        return {}


async def send_text(ig_user_id: str, token: str, recipient_id: str, text: str) -> dict:
    if len(text.encode()) > MAX_TEXT_BYTES:
        raise InstagramError("Текст длиннее 1000 байт")
    try:
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.post(f"{IG}/{ig_user_id}/messages", headers={"Authorization": f"Bearer {token}"},
                             json={"recipient": {"id": recipient_id}, "message": {"text": text}})
    except httpx.HTTPError as exc:
        raise InstagramError(f"Сеть: {exc}", transient=True) from exc
    _raise(r, "Отправка")
    return r.json()


def split_text(text: str, limit: int = MAX_TEXT_BYTES) -> list[str]:
    """Split a long reply into <=1000-byte parts on sentence/space boundaries."""
    if len(text.encode()) <= limit:
        return [text]
    parts, cur = [], ""
    for word in text.split(" "):
        cand = f"{cur} {word}".strip()
        if len(cand.encode()) > limit and cur:
            parts.append(cur)
            cur = word
        else:
            cur = cand
    if cur:
        parts.append(cur)
    return parts
