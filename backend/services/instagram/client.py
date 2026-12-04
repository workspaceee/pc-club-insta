"""Official Instagram Messaging API. Two Meta setups are supported:
  * unified   — "API setup with Unified login" (Facebook Login for Business + config_id),
                calls go to graph.facebook.com. This is what Meta offers for new apps.
  * instagram — older "API setup with Instagram login", calls go to graph.instagram.com.
The host is stored with the token, so every call uses the API that issued it.
No unofficial libraries, browser automation or cookies."""
import hashlib
import hmac
from urllib.parse import urlencode

import httpx

from core.config import GRAPH_VERSION

IG = f"https://graph.instagram.com/{GRAPH_VERSION}"
FB = f"https://graph.facebook.com/{GRAPH_VERSION}"
HOSTS = {"instagram": IG, "facebook": FB}
SCOPES = "instagram_business_basic,instagram_business_manage_messages"
UNIFIED_SCOPES = "instagram_basic,instagram_manage_messages"
MAX_TEXT_BYTES = 1000


class InstagramError(Exception):
    def __init__(self, message: str, status: int | None = None, transient: bool = False):
        super().__init__(message)
        self.status = status
        self.transient = transient


def base(host: str | None) -> str:
    return HOSTS.get(host or "instagram", IG)


def valid_signature(raw: bytes, header: str | None, app_secret: str) -> bool:
    """X-Hub-Signature-256 = HMAC-SHA256(raw body, App Secret)."""
    if not app_secret or not header or not header.startswith("sha256="):
        return False
    supplied = header[7:]
    if len(supplied) != 64:
        return False
    expected = hmac.new(app_secret.encode(), raw, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, supplied)


def authorize_url(app_id: str, redirect_uri: str, state: str, config_id: str = "") -> str:
    if config_id:  # Unified login (Facebook Login for Business dialog: Instagram or Facebook account)
        return "https://www.facebook.com/dialog/oauth?" + urlencode({
            "client_id": app_id, "config_id": config_id, "redirect_uri": redirect_uri,
            "response_type": "code", "state": state, "prompt": "login",
        })
    return "https://www.instagram.com/oauth/authorize?" + urlencode({
        "client_id": app_id, "redirect_uri": redirect_uri, "response_type": "code",
        "scope": SCOPES, "state": state,
    })


def _raise(r: httpx.Response, what: str):
    if r.status_code >= 400:
        try:
            err = r.json().get("error", {})
            msg = (err.get("message") if isinstance(err, dict) else str(err)) or r.text[:300]
        except Exception:
            msg = r.text[:300]
        raise InstagramError(f"{what}: {msg}", r.status_code, transient=r.status_code in (429, 500, 502, 503, 504))


async def exchange_code(app_id: str, app_secret: str, redirect_uri: str, code: str, unified: bool = False) -> dict:
    async with httpx.AsyncClient(timeout=20) as c:
        if unified:
            r = await c.get(f"{FB}/oauth/access_token", params={
                "client_id": app_id, "client_secret": app_secret, "redirect_uri": redirect_uri, "code": code.rstrip("#_")})
            _raise(r, "Обмен кода")
            data = r.json()
            # Business Integration System User token: does not expire on a 60-day cycle
            return {"access_token": data["access_token"], "expires_in": data.get("expires_in") or 0, "permissions": ""}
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


async def resolve_account(token: str) -> dict:
    """Find which API the token belongs to and the club's Instagram account.
    Returns {host, ig_user_id, username, token} (token may be swapped for a Page token)."""
    errors = []
    async with httpx.AsyncClient(timeout=20) as c:
        # 1) Instagram-login token (graph.instagram.com)
        r = await c.get(f"{IG}/me", params={"fields": "user_id,username,name", "access_token": token})
        if r.status_code < 400:
            d = r.json()
            return {"host": "instagram", "ig_user_id": str(d.get("user_id") or d.get("id")), "username": d.get("username", ""), "token": token}
        errors.append(r)
        # 2) Unified login token (Business Integration System User)
        r = await c.get(f"{FB}/me/assigned_instagram_accounts", params={"fields": "id,username", "access_token": token})
        if r.status_code < 400 and (r.json().get("data") or []):
            d = r.json()["data"][0]
            return {"host": "facebook", "ig_user_id": str(d["id"]), "username": d.get("username", ""), "token": token}
        errors.append(r)
        # 3) Facebook-login user token: Instagram account linked to a Facebook Page
        r = await c.get(f"{FB}/me/accounts", params={"fields": "access_token,instagram_business_account{id,username}", "access_token": token})
        if r.status_code < 400:
            for page in r.json().get("data") or []:
                acc = page.get("instagram_business_account")
                if acc:
                    return {"host": "facebook", "ig_user_id": str(acc["id"]), "username": acc.get("username", ""),
                            "token": page.get("access_token") or token}
        errors.append(r)
    first = errors[0]
    _raise(first, "Профиль")
    raise InstagramError("Профиль: к токену не привязан ни один Instagram-аккаунт")


async def me(token: str, host: str | None = None) -> dict:
    async with httpx.AsyncClient(timeout=20) as c:
        if host == "facebook":
            r = await c.get(f"{FB}/me", params={"fields": "id,name", "access_token": token})
        else:
            r = await c.get(f"{IG}/me", params={"fields": "user_id,username,name", "access_token": token})
        _raise(r, "Профиль")
        return r.json()


async def subscribe(ig_user_id: str, token: str, host: str | None = None) -> dict:
    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.post(f"{base(host)}/{ig_user_id}/subscribed_apps", params={"subscribed_fields": "messages", "access_token": token})
        _raise(r, "Подписка на вебхук")
        return r.json()


async def user_profile(igsid: str, token: str, host: str | None = None) -> dict:
    try:
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.get(f"{base(host)}/{igsid}", params={"fields": "name,username", "access_token": token})
            return r.json() if r.status_code < 400 else {}
    except httpx.HTTPError:
        return {}


async def send_text(ig_user_id: str, token: str, recipient_id: str, text: str, host: str | None = None) -> dict:
    if len(text.encode()) > MAX_TEXT_BYTES:
        raise InstagramError("Текст длиннее 1000 байт")
    try:
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.post(f"{base(host)}/{ig_user_id}/messages", headers={"Authorization": f"Bearer {token}"},
                             json={"recipient": {"id": recipient_id}, "message": {"text": text}})
    except httpx.HTTPError as exc:
        raise InstagramError(f"Сеть: {exc}", transient=True) from exc
    _raise(r, "Отправка")
    return r.json()


async def send_image(ig_user_id: str, token: str, recipient_id: str, url: str, host: str | None = None) -> dict:
    """Image by public URL (Instagram downloads it): the booking receipt."""
    try:
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.post(f"{base(host)}/{ig_user_id}/messages", headers={"Authorization": f"Bearer {token}"},
                             json={"recipient": {"id": recipient_id},
                                   "message": {"attachment": {"type": "image", "payload": {"url": url}}}})
    except httpx.HTTPError as exc:
        raise InstagramError(f"Сеть: {exc}", transient=True) from exc
    _raise(r, "Отправка картинки")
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


async def ensure_app_webhook(app_id: str, app_secret: str, callback_url: str, verify_token: str) -> dict:
    """App-level webhook: object=instagram with the `messages` field. Meta delivers nothing without it,
    even when the account itself is subscribed. Creates/repairs it with the app token."""
    app_token = f"{app_id}|{app_secret}"
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.get(f"{FB}/{app_id}/subscriptions", params={"access_token": app_token})
        _raise(r, "Вебхуки приложения")
        for sub in r.json().get("data") or []:
            fields = {f.get("name") for f in sub.get("fields") or []}
            if sub.get("object") == "instagram" and sub.get("active") and "messages" in fields and sub.get("callback_url") == callback_url:
                return {"ok": True, "fixed": False}
        r = await c.post(f"{FB}/{app_id}/subscriptions", data={
            "object": "instagram", "callback_url": callback_url, "fields": "messages",
            "verify_token": verify_token, "include_values": "true", "access_token": app_token})
        _raise(r, "Подписка приложения на messages")
        return {"ok": True, "fixed": True}
