"""English panel: when the panel sends `X-Lang: en`, system texts in API responses (errors, check
results, handoff reasons, journal lines, health notices) are translated with core/i18n_en.json.
Club content (settings, templates, knowledge, names, chat messages) is never touched, so nothing
English can be saved back by accident."""
import json
import re
from pathlib import Path

from starlette.types import ASGIApp, Message, Receive, Scope, Send

_DICT: dict[str, str] = {}
_PATTERNS: list[tuple[re.Pattern, str, list[int], int]] = []
_path = Path(__file__).with_name("i18n_en.json")
if _path.exists():
    _DICT = json.loads(_path.read_text())
    for k, v in _DICT.items():
        if re.search(r"\{\d+\}", k):
            order = [int(x) for x in re.findall(r"\{(\d+)\}", k)]
            rx = re.compile("^" + re.sub(r"\\\{(\d+)\\\}", r"([\\s\\S]*?)", re.escape(k)) + "$")
            _PATTERNS.append((rx, v, order, len(re.sub(r"\{\d+\}", "", k))))
    _PATTERNS.sort(key=lambda p: -p[3])  # most literal text first = most specific

CYR = re.compile(r"[\u0400-\u04FF]")
# routes whose payload is system text; everything else only gets its error `detail` translated
SYSTEM_PREFIXES = ("/api/dashboard", "/api/audit", "/api/conversations", "/api/bookings", "/api/integrations",
                   "/api/settings/ai/health", "/api/settings/ai/test", "/api/simulator", "/api/users", "/api/me")
# static catalogues: every text field is system text (rule descriptions, currency names) — except data symbols
FULL_PREFIXES = ("/api/settings/brain/rulebook", "/api/settings/currencies")
DATA_KEYS = {"symbol", "code", "id", "key", "pattern", "regex"}
# fields that hold club / client content
CONTENT_KEYS = {"text", "content", "title", "name", "answer", "question", "body", "raw", "description", "notes", "note",
                "customer", "username", "templates", "value", "keywords", "last_text", "last_message", "category_name",
                "club_name", "manager_name", "business_name", "messages_preview", "reply", "draft", "sources", "trace", "prompt"}


def translate(s: str) -> str:
    if not s or not CYR.search(s):
        return s
    hit = _DICT.get(s) or _DICT.get(s.strip())
    if hit:
        return hit
    for rx, en, order, _ in _PATTERNS:
        m = rx.match(s)
        if m:
            groups = [translate(g) for g in m.groups()]
            return re.sub(r"\{(\d+)\}", lambda x: groups[order.index(int(x.group(1)))] if int(x.group(1)) in order else "", en)
    # glued texts ("Диалог → Автоматический: менеджер вернул диалог AI"): translate the pieces
    for sep in (": ", " — ", " · ", "; ", " ("):
        if sep in s:
            parts = s.split(sep)
            done = [translate(x) for x in parts]
            if done != parts:
                return sep.join(done)
    if s.endswith(")") and translate(s[:-1]) != s[:-1]:
        return translate(s[:-1]) + ")"
    return s


def _walk(v, depth=0, skip=CONTENT_KEYS):
    if depth > 12:
        return v
    if isinstance(v, str):
        return translate(v)
    if isinstance(v, list):
        return [_walk(x, depth + 1, skip) for x in v]
    if isinstance(v, dict):
        return {k: (x if k in skip else _walk(x, depth + 1, skip)) for k, x in v.items()}
    return v


class EnglishMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http" or not _DICT:
            return await self.app(scope, receive, send)
        headers = dict(scope.get("headers") or [])
        if headers.get(b"x-lang", b"").decode().lower() != "en":
            return await self.app(scope, receive, send)
        path = scope.get("path", "")
        start: dict = {}
        chunks: list[bytes] = []

        async def wrapped(msg: Message):
            if msg["type"] == "http.response.start":
                start.update(msg)
                return
            if msg["type"] == "http.response.body":
                chunks.append(msg.get("body", b""))
                if msg.get("more_body"):
                    return
                body = b"".join(chunks)
                hdrs = [(k, v) for k, v in start.get("headers", [])]
                ctype = next((v for k, v in hdrs if k.lower() == b"content-type"), b"")
                status = start.get("status", 200)
                if b"application/json" in ctype and body:
                    try:
                        data = json.loads(body)
                        if status >= 400 and isinstance(data, dict):
                            data = {**data, "detail": _walk(data.get("detail"))}
                        elif path.startswith(FULL_PREFIXES):
                            data = _walk(data, skip=DATA_KEYS)
                        elif path.startswith(SYSTEM_PREFIXES):
                            data = _walk(data)
                        body = json.dumps(data, ensure_ascii=False).encode()
                        hdrs = [(k, v) for k, v in hdrs if k.lower() != b"content-length"] + [(b"content-length", str(len(body)).encode())]
                    except (ValueError, TypeError):
                        pass
                await send({**start, "headers": hdrs})
                await send({"type": "http.response.body", "body": body})
                return
            await send(msg)

        await self.app(scope, receive, wrapped)
