"""Regression tests (no network, no model): language switching and big-group detection.
Run: cd /app/backend && python -m pytest tests/test_language_group_unit.py -q"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")
os.environ.setdefault("DB_NAME", "club_ai_admin_unit")

import pytest  # noqa: E402

from services.ai import brain, language as L  # noqa: E402

AUTO = {"reply_language": "auto"}


def apply(conv: dict, text: str) -> dict:
    upd, unset = L.switch_updates(conv, text)
    conv = {**conv, **upd}
    for k in unset:
        conv.pop(k, None)
    return conv


# ------------------------------------------------------------------ detection
@pytest.mark.parametrize("text,code", [
    ("Привет, сколько стоит VIP?", "ru"), ("а на ночь?", "ru"), ("Привіт, скільки коштує?", "uk"),
    ("Hello there", "latin"), ("こんにちは", "other"), ("5", None), ("👍", None),
])
def test_detect(text, code):
    assert L.detect(text) == code


@pytest.mark.parametrize("text", ["ok", "ок", "+", "PS5", "vip?", "20:00", "👍", "да", "PS5 vip"])
def test_neutral(text):
    assert L.is_neutral(text)


@pytest.mark.parametrize("text", ["а на ночь?", "привет", "how much", "o VIP kaina?"])
def test_not_neutral(text):
    assert not L.is_neutral(text)


# ------------------------------------------------------------------ the reported bug: RU -> «answer in English» -> RU
def test_lang_switch_back_to_russian_resets_english_request():
    conv = apply({}, "Привет, сколько стоит VIP вечером?")
    assert conv["client_lang"] == "ru"
    conv = apply(conv, "can you answer in English?")
    assert conv["client_lang"] == "latin"
    # the model answered in English and recorded the explicit request
    conv.update({"reply_lang": "English", "lang_pref": "English", "lang_pref_from": "latin"})
    assert L._target(AUTO, conv)[1] == "English"
    conv = apply(conv, "а на ночь?")
    assert conv["client_lang"] == "ru"
    assert "lang_pref" not in conv and "reply_lang" not in conv
    assert L._target(AUTO, conv) == ("ru", "русский")
    assert "русский" in L.prompt_hint(AUTO, conv)


def test_request_in_russian_for_english_sticks_while_writing_russian():
    conv = apply({}, "можно по-английски?")
    conv.update({"reply_lang": "English", "lang_pref": "English", "lang_pref_from": "ru"})
    conv = apply(conv, "сколько стоит ночь?")
    assert conv.get("lang_pref") == "English"
    assert L._target(AUTO, conv)[1] == "English"


def test_japanese_request_sticks_while_writing_english():
    conv = apply({}, "Hi, how much is PS5 per hour?")
    conv = apply(conv, "Please answer in Japanese from now on")
    conv.update({"reply_lang": "Japanese", "lang_pref": "Japanese", "lang_pref_from": "latin"})
    conv = apply(conv, "and for 3 hours?")
    assert conv.get("lang_pref") == "Japanese"
    assert L._target(AUTO, conv)[1] == "Japanese"


def test_japanese_request_dropped_when_client_writes_russian():
    conv = {"client_lang": "latin", "reply_lang": "Japanese", "lang_pref": "Japanese", "lang_pref_from": "latin"}
    conv = apply(conv, "а сколько стоит ночь?")
    assert "lang_pref" not in conv
    assert L._target(AUTO, conv)[0] == "ru"


def test_short_messages_do_not_flip_language():
    conv = {"client_lang": "latin", "client_lang_sample": "Sveiki, kiek kainuoja PC?", "reply_lang": "Lithuanian"}
    for t in ("ok", "ок", "+", "PS5", "👍", "20:00"):
        assert apply(conv, t) == conv, t
    conv_ru = {"client_lang": "ru"}
    assert apply(conv_ru, "PS5 vip") == conv_ru
    assert apply(conv_ru, "ok") == conv_ru


def test_english_to_russian_without_request():
    conv = {"client_lang": "latin", "reply_lang": "English", "client_lang_sample": "hello how much"}
    conv = apply(conv, "привет")
    assert conv["client_lang"] == "ru" and "reply_lang" not in conv
    assert L._target(AUTO, conv)[0] == "ru"


def test_fixed_owner_language_wins():
    conv = {"client_lang": "latin", "lang_pref": "Japanese"}
    assert L._target({"reply_language": "Lithuanian"}, conv) == ("fixed", "Lithuanian")


# ------------------------------------------------------------------ groups of 5+ and celebrations
BRAIN = {"group_handoff": True, "group_handoff_from": 5}


@pytest.mark.parametrize("text,n", [
    ("хотим прийти впятером сегодня в 21:00 в обычный зал на 3 часа", 5),
    ("5 человек хотят поиграть", 5), ("нас 6", 6), ("нас будет 7", 7), ("пять человек на плойку", 5),
    ("we are 5 friends, ps5 tonight", 5), ("for 6 people", 6), ("Ar turite privatų kambarį 5 žmonėms?", 5),
    ("на 5 человек VIP", 5), ("нас четверо", 4), ("вдвоём на пс5", 2),
])
def test_group_size(text, n):
    assert brain.group_size(text) == n


@pytest.mark.parametrize("text", ["сколько будет 5 часов VIP?", "давайте в 5 вечера", "PS5 на 3 часа", "пасс 5+2 сколько?",
                                  "нас двое, на 5 часов", "забронируйте сегодня в 22:00 обычный зал 2 места на 3 часа"])
def test_no_false_group(text):
    assert brain.group_rule([text], BRAIN) is None


@pytest.mark.parametrize("text,code", [
    ("хотим прийти впятером сегодня в 21:00", "group"), ("5 человек хотят поиграть", "group"),
    ("Хотим отметить день рождения у вас", "event"), ("birthday party for my son", "event"),
    ("Norime švęsti gimtadienį", "event"), ("можно турнир провести?", "event"),
])
def test_group_rule_handoff(text, code):
    out = brain.group_rule([text], BRAIN)
    assert out is not None and out.kind == "handoff" and out.code == code


def test_group_rule_can_be_switched_off():
    assert brain.group_rule(["нас 6 человек"], {"group_handoff": False}) is None
    assert brain.group_rule(["нас 6 человек"], {"group_handoff_from": 8}) is None


# ------------------------------------------------------------------ English-only receipt
from services.bookings import receipt as R  # noqa: E402


@pytest.mark.parametrize("cat,expected", [
    ({"name": "PC — общий зал", "name_en": "PC General"}, "PC General"),
    ({"name": "PC — общий зал", "kind": "pc"}, "PC"),
    ({"name": "Комната", "kind": "room"}, "Room"),
    ({"name": "PlayStation 5", "kind": "console"}, "PlayStation 5"),
])
def test_receipt_zone_is_latin(cat, expected):
    assert R.zone_name(cat) == expected


def test_receipt_texts_have_no_cyrillic():
    assert R.latin("Иван Петров") == "Ivan Petrov"
    assert R.RECEIPT_LANG == "en"
    assert not any(L.CYR.search(str(v)) for v in R.L["en"].values())
