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
# letters of other scripts: Japanese/Chinese/Korean, Arabic, Hebrew, Greek, Georgian, Armenian, Thai, Devanagari...
OTHER = re.compile(r"[\u0370-\u03ff\u0530-\u058f\u0590-\u05ff\u0600-\u06ff\u0900-\u097f\u0e00-\u0e7f\u10a0-\u10ff"
                   r"\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af]")
CYR_LANGS = {"russian", "ukrainian", "kazakh", "belarusian", "bulgarian", "serbian", "macedonian", "kyrgyz", "tajik", "mongolian",
             "русский", "украинский", "казахский"}
LATIN_LANGS = {"english", "lithuanian", "latvian", "estonian", "polish", "german", "french", "spanish", "italian", "portuguese",
               "dutch", "czech", "slovak", "turkish", "finnish", "swedish", "norwegian", "danish", "romanian", "hungarian",
               "croatian", "slovenian", "albanian", "vietnamese", "indonesian", "uzbek", "azerbaijani", "latin"}


def script_of(name: str) -> str:
    n = (name or "").strip().lower()
    return "cyr" if n in CYR_LANGS else "latin" if n in LATIN_LANGS else "other"
NAMES = {"ru": "русский", "uk": "украинский", "kk": "казахский"}


def detect(text: str) -> str | None:
    """'ru' | 'uk' | 'kk' | 'latin' | 'other' | None (no letters to judge by)."""
    text = text or ""
    if len(OTHER.findall(text)) >= 2 and len(OTHER.findall(text)) >= len(LAT.findall(text)) / 2:
        return "other"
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
    if lang == "other":
        await db.conversations.update_one({"id": conv["id"]}, {"$set": {"client_lang": lang, "client_lang_sample": (text or "")[:300]}})
        return
    # Cyrillic is never accidental, so it always switches. A short Latin message inside a
    # Cyrillic dialogue ("ok", "PS5 vip") is usually a product name, not a new language.
    if lang == "latin" and current and len(WORD.findall(text or "")) < 3:
        return  # "ok", "PS5 vip", "ačiū" — keep the known language and its sample
    upd = {"client_lang": lang}
    if lang != "ru":
        upd["client_lang_sample"] = (text or "")[:300]
    await db.conversations.update_one({"id": conv["id"]}, {"$set": upd})


async def remember_model_language(conv: dict, reply_language: str | None, language_request: str | None) -> None:
    """The model names the language of its reply (it tells Lithuanian from English, which a regex cannot)
    and an explicit «answer in Japanese» request, which then sticks until the client asks for another one."""
    upd = {}
    if reply_language:
        upd["reply_lang"] = reply_language
    if language_request:
        upd["lang_pref"] = language_request
        upd["reply_lang"] = language_request
    if upd:
        conv.update(upd)
        await db.conversations.update_one({"id": conv["id"]}, {"$set": upd})


def _consistent(name: str, client_lang: str | None) -> bool:
    """Does the model-named language fit the script the client wrote the last message in?"""
    if not client_lang:
        return True
    sc = script_of(name)
    return (sc == "cyr" and client_lang in ("ru", "uk", "kk")) or (sc == client_lang == "latin") or (sc == client_lang == "other")


def _named(name: str) -> tuple[str, str]:
    if name.strip().lower() in ("russian", "русский"):
        return "ru", "русский"
    return "named:" + script_of(name), name


def _target(ai: dict, conv: dict) -> tuple[str, str]:
    """(code, human description) of the language replies must be in:
    owner's fixed language > language the client asked for > language the model detected for the last message
    (if it fits the script of that message) > script-based guess from the last message."""
    setting = (ai.get("reply_language") or "auto").strip()
    if setting.lower() in ("русский", "russian", "ru"):
        return "ru", "русский"
    if setting != "auto":
        return "fixed", setting
    if conv.get("lang_pref"):
        return _named(conv["lang_pref"])
    if conv.get("reply_lang") and _consistent(conv["reply_lang"], conv.get("client_lang")):
        return _named(conv["reply_lang"])
    lang = conv.get("client_lang") or "ru"
    if lang in ("latin", "other"):
        sample = conv.get("client_lang_sample") or ""
        return "latin", f"язык, на котором написано это сообщение клиента: «{sample}»"
    return lang, NAMES.get(lang, "русский")


def _needs_translation(code: str, text: str) -> bool:
    if code == "ru":
        # templates are Russian; translate only if the model drifted into another language
        return not CYR.search(text) and len(WORD.findall(text)) >= 2
    if code in ("latin", "named:latin"):
        return bool(CYR.search(text))  # templates are Russian; a Latin text is the model's own reply in the client's language
    if code == "named:cyr":
        return True  # Ukrainian/Kazakh look like Russian to a regex — let the translator check
    if code in ("other", "named:other"):
        return len(OTHER.findall(text)) < 2  # Japanese etc.: translate unless the text is already in that script
    return True  # uk / kk / fixed language: let the model check and translate


async def localize(conv: dict, text: str) -> str:
    """Return `text` fully in the client's language; on any failure the original text."""
    if not text or not text.strip():
        return text
    ai = await settings_store.get("ai")
    fresh = await db.conversations.find_one({"id": conv["id"]}, {"_id": 0, "client_lang": 1, "client_lang_sample": 1,
                                                                 "reply_lang": 1, "lang_pref": 1}) or conv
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


async def client_language_name(conv: dict) -> str:
    """Human/English name of the client's language (for the receipt picture)."""
    ai = await settings_store.get("ai")
    fresh = await db.conversations.find_one({"id": conv["id"]}, {"_id": 0}) or conv
    code, target = _target(ai, fresh)
    if code == "ru":
        return "Russian"
    if code == "uk":
        return "Ukrainian"
    return target if code.startswith("named") or code == "fixed" else "English"
