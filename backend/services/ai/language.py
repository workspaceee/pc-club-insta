"""Keeps every automatic message in one language: the client's.

Templates (greeting, booking confirmations, handoff, reminders...) are written in
Russian, while the model answers in the client's language. Before an automatic
message is queued, the whole text is translated into the client's language, so a
client who writes "hello" never gets a half-Russian, half-English reply.
"""
import json
import logging
import re

from core.db import db
from services import settings_store

log = logging.getLogger("language")

CYR = re.compile(r"[а-яёіїєґәғқңөұүһ]", re.I)
LAT = re.compile(r"[a-z]", re.I)
UK = re.compile(r"[іїєґ]", re.I)
KK = re.compile(r"[әғқңөұүһ]", re.I)
WORD = re.compile(r"[^\W\d_]{2,}", re.U)
NAMES = {"ru": "русский", "uk": "украинский", "kk": "казахский"}


def detect(text: str) -> str | None:
    """'ru' | 'uk' | 'kk' | 'latin' | None (no letters to judge by)."""
    text = text or ""
    if CYR.search(text):
        if KK.search(text):
            return "kk"
        if UK.search(text):
            return "uk"
        return "ru"
    if len(LAT.findall(text)) >= 2:
        return "latin"
    return None


async def remember_client_language(conv: dict, text: str | None) -> None:
    """Called for every incoming message. Short/ambiguous messages ("ok", "PS5")
    don't flip an already known language."""
    lang = detect(text or "")
    if not lang:
        return
    current = conv.get("client_lang")
    # Cyrillic is never accidental, so it always switches. A short Latin message inside a
    # Cyrillic dialogue ("ok", "PS5 vip") is usually a product name, not a new language.
    if current and current != lang and lang == "latin" and current != "latin" and len(WORD.findall(text or "")) < 3:
        return
    upd = {"client_lang": lang}
    if lang != "ru":
        upd["client_lang_sample"] = (text or "")[:300]
    await db.conversations.update_one({"id": conv["id"]}, {"$set": upd})


def _target(ai: dict, conv: dict) -> tuple[str, str]:
    """(code, human description) of the language replies must be in."""
    setting = (ai.get("reply_language") or "auto").strip()
    if setting.lower() in ("русский", "russian", "ru"):
        return "ru", "русский"
    if setting != "auto":
        return "fixed", setting
    lang = conv.get("client_lang") or "ru"
    if lang == "latin":
        sample = conv.get("client_lang_sample") or ""
        return "latin", f"язык, на котором написано это сообщение клиента: «{sample}»"
    return lang, NAMES.get(lang, "русский")


def _needs_translation(code: str, text: str) -> bool:
    if code == "ru":
        # templates are Russian; translate only if the model drifted into another language
        return not CYR.search(text) and len(WORD.findall(text)) >= 2
    if code == "latin":
        return bool(CYR.search(text))
    return True  # uk / kk / fixed language: let the model check and translate


async def localize(conv: dict, text: str) -> str:
    """Return `text` fully in the client's language; on any failure the original text."""
    if not text or not text.strip():
        return text
    ai = await settings_store.get("ai")
    fresh = await db.conversations.find_one({"id": conv["id"]}, {"_id": 0, "client_lang": 1, "client_lang_sample": 1}) or conv
    code, target = _target(ai, fresh)
    if not _needs_translation(code, text):
        return text
    from services.ai import llm

    system = ("Ты переводчик сообщений компьютерного клуба для клиента. Переведи ВСЁ сообщение целиком на целевой язык, "
              "чтобы в нём не осталось ни слова на другом языке. Сохрани смысл, тон, эмодзи, переносы строк. "
              "Числа, даты, время, цены, валюту, номера броней, названия клуба, зон и тарифов не меняй по смыслу. "
              "Если в сообщении два приветствия подряд — оставь одно. Если сообщение уже целиком на целевом языке — верни его без изменений. "
              'Ответь строго JSON: {"text": "<перевод>"}')
    user = f"Целевой язык: {target}\n\nСообщение:\n{text}"
    try:
        raw = await llm.complete(ai["llm"], system, user)
        m = re.search(r"\{.*\}", raw or "", re.S)
        out = (json.loads(m.group(0)).get("text") if m else "") or ""
        out = out.strip()
        return out or text
    except Exception as exc:  # never block delivery because of translation
        log.warning("translation failed: %s", getattr(exc, "detail", "") or exc)
        return text
