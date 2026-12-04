"""Reservation receipt — a PNG "ticket" sent to the client in Direct after staff confirm the booking."""
import hashlib
import io
import re
import os
from datetime import datetime
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "assets", "fonts")
W, H = 1080, 1520
RECEIPT_LANG = "en"  # receipts are always in English (the club's decision), whatever language the chat is in
# Brand palette: red / white / black only (greys are tints of black for secondary text).
RED, RED_DARK = (225, 29, 42), (170, 14, 26)
BLACK, WHITE = (10, 10, 10), (255, 255, 255)
BG, CARD, INK, MUTED, FAINT = BLACK, WHITE, BLACK, (112, 112, 112), (205, 205, 205)
ON_BG, ON_BG_MUTED = WHITE, (165, 165, 165)
A1, A2, OK = RED_DARK, RED, RED

L = {
    "en": {"title": "RESERVATION RECEIPT", "ok": "CONFIRMED", "zone": "Zone", "qty": "Seats", "qty_console": "Consoles",
           "date": "Date", "time": "Time", "dur": "Duration", "price": "Estimated price", "guest": "Guest", "code": "Booking no.",
           "hold": "We hold your seats for {m} minutes after the start. Running late? Just text us.", "h": "h",
           "wd": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
           "mon": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]},
    "ru": {"title": "ЧЕК БРОНИРОВАНИЯ", "ok": "ПОДТВЕРЖДЕНО", "zone": "Зона", "qty": "Мест", "qty_console": "Приставок",
           "date": "Дата", "time": "Время", "dur": "Длительность", "price": "Ориентировочно", "guest": "Гость", "code": "Номер брони",
           "hold": "Держим места {m} минут после начала. Задерживаетесь — просто напишите нам.", "h": "ч",
           "wd": ["пн", "вт", "ср", "чт", "пт", "сб", "вс"],
           "mon": ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]},
    "uk": {"title": "ЧЕК БРОНЮВАННЯ", "ok": "ПІДТВЕРДЖЕНО", "zone": "Зона", "qty": "Місць", "qty_console": "Приставок",
           "date": "Дата", "time": "Час", "dur": "Тривалість", "price": "Орієнтовно", "guest": "Гість", "code": "Номер броні",
           "hold": "Тримаємо місця {m} хвилин після початку. Запізнюєтесь — просто напишіть нам.", "h": "год",
           "wd": ["пн", "вт", "ср", "чт", "пт", "сб", "нд"],
           "mon": ["січня", "лютого", "березня", "квітня", "травня", "червня", "липня", "серпня", "вересня", "жовтня", "листопада", "грудня"]},
    "lt": {"title": "REZERVACIJOS KVITAS", "ok": "PATVIRTINTA", "zone": "Zona", "qty": "Vietos", "qty_console": "Konsolės",
           "date": "Data", "time": "Laikas", "dur": "Trukmė", "price": "Preliminari kaina", "guest": "Svečias", "code": "Rezervacijos Nr.",
           "hold": "Vietas laikome {m} min. nuo pradžios. Vėluojate? Tiesiog parašykite mums.", "h": "val.",
           "wd": ["Pr", "An", "Tr", "Kt", "Pn", "Št", "Sk"],
           "mon": ["sausio", "vasario", "kovo", "balandžio", "gegužės", "birželio", "liepos", "rugpjūčio", "rugsėjo", "spalio", "lapkričio", "gruodžio"]},
}
LANG_BY_NAME = {"english": "en", "russian": "ru", "русский": "ru", "ukrainian": "uk", "украинский": "uk", "lithuanian": "lt",
                "lietuvių": "lt", "литовский": "lt", "ru": "ru", "uk": "uk", "lt": "lt", "en": "en"}


_CYR = re.compile(r"[а-яёіїєґ]", re.I)
_TR = dict(zip("абвгдезийклмнопрстуфхцыэ", "abvgdezijklmnoprstufhcye"))
_TR.update({"ё": "e", "ж": "zh", "ч": "ch", "ш": "sh", "щ": "shch", "ъ": "", "ь": "", "ю": "yu", "я": "ya", "і": "i", "ї": "yi", "є": "ye", "ґ": "g"})
_KIND_EN = {"pc": "PC", "console": "Console", "room": "Room"}


def latin(text: str) -> str:
    """Transliterate Cyrillic (guest names) so the English receipt has no Cyrillic letters."""
    out = []
    for ch in text or "":
        lo = ch.lower()
        if lo in _TR:
            t = _TR[lo]
            out.append(t.capitalize() if ch != lo and t else t)
        else:
            out.append(ch)
    return "".join(out)


def zone_name(category: dict | None, fallback: str = "") -> str:
    """English zone name for the receipt: the category's name_en, else its name without Cyrillic words."""
    c = category or {}
    if (c.get("name_en") or "").strip():
        return c["name_en"].strip()
    name = c.get("name") or fallback or ""
    if not _CYR.search(name):
        return name
    rest = re.sub(r"\s*[-—–·,:]\s*$", "", " ".join(w for w in name.split() if not _CYR.search(w))).strip(" -—–·,:")
    return rest or _KIND_EN.get(c.get("kind", ""), latin(name))


def lang_code(name: str | None) -> str:
    return LANG_BY_NAME.get((name or "").strip().lower(), "en")


@lru_cache(maxsize=16)
def _font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(os.path.join(FONT_DIR, f"Montserrat-{weight}.ttf"), size)
    except OSError:
        return ImageFont.load_default(size)


def _date(d: str, t: dict, lang: str) -> str:
    dt = datetime.strptime(d[:10], "%Y-%m-%d")
    if lang == "en":
        return f"{t['wd'][dt.weekday()]}, {t['mon'][dt.month - 1]} {dt.day}"
    if lang == "lt":
        return f"{t['wd'][dt.weekday()]}, {t['mon'][dt.month - 1]} {dt.day} d."
    return f"{t['wd'][dt.weekday()]}, {dt.day} {t['mon'][dt.month - 1]}"


def _gradient(w: int, h: int) -> Image.Image:
    g = Image.new("RGB", (w, h))
    px = g.load()
    for x in range(w):
        k = x / max(1, w - 1)
        c = tuple(int(A1[i] + (A2[i] - A1[i]) * k) for i in range(3))
        for y in range(h):
            px[x, y] = c
    return g


def _fit(draw: ImageDraw.ImageDraw, text: str, weight: str, size: int, max_w: int) -> ImageFont.FreeTypeFont:
    while size > 18:
        f = _font(weight, size)
        if draw.textlength(text, font=f) <= max_w:
            return f
        size -= 2
    return _font(weight, size)


def _wrap(draw, text: str, font, max_w: int) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        nxt = f"{cur} {w}".strip()
        if draw.textlength(nxt, font=font) <= max_w:
            cur = nxt
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def render(b: dict, *, club: str, address: str = "", instagram: str = "", money: str = "", lang: str = "en",
           hold_minutes: int = 15, is_console: bool = False) -> bytes:
    t = L.get(lang, L["en"])
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    # soft glow + header band
    band = _gradient(W, 10)
    img.paste(band, (0, 0))
    club = latin(club or "Club")
    d.text((80, 92), club.upper(), font=_fit(d, club.upper(), "ExtraBold", 64, W - 160), fill=ON_BG)
    d.text((80, 178), t["title"], font=_font("Bold", 28), fill=RED)

    # ticket card
    x0, y0, x1, y1 = 60, 260, W - 60, H - 170
    d.rounded_rectangle((x0, y0, x1, y1), radius=40, fill=CARD)
    # status pill
    pill = t["ok"]
    pf = _font("ExtraBold", 30)
    pw = d.textlength(pill, font=pf) + 110
    d.rounded_rectangle((x0 + 50, y0 + 50, x0 + 50 + pw, y0 + 112), radius=31, fill=RED)
    cx, cy = x0 + 92, y0 + 81  # check mark drawn as lines (fonts may lack the ✓ glyph)
    d.line((cx - 13, cy, cx - 4, cy + 10, cx + 14, cy - 11), fill=WHITE, width=6, joint="curve")
    d.text((x0 + 124, y0 + 63), pill, font=pf, fill=WHITE)

    # main line: zone × qty, big time
    zone = zone_name(None, b.get("category_name", "")) if not b.get("zone_en") else b["zone_en"]
    d.text((x0 + 50, y0 + 150), f"{zone}", font=_fit(d, zone, "ExtraBold", 58, x1 - x0 - 100), fill=INK)
    time_s = f"{b['start_local'][11:16]} – {b['end_local'][11:16]}"
    tf = _font("ExtraBold", 104)
    d.text((x0 + 46, y0 + 230), time_s, font=tf, fill=INK)
    # gradient underline under the time
    tw = int(d.textlength(time_s, font=tf))
    img.paste(_gradient(tw, 8), (x0 + 50, y0 + 362))

    # perforation
    py = y0 + 420
    for cx in (x0, x1):
        d.ellipse((cx - 30, py - 30, cx + 30, py + 30), fill=BG)
    for x in range(x0 + 50, x1 - 50, 28):
        d.line((x, py, x + 14, py), fill=FAINT, width=3)

    # rows
    dur = int(b.get("duration_minutes") or 0)
    rows = [
        (t["date"], _date(b["start_local"], t, lang) + ("" if b["end_local"][:10] == b["start_local"][:10] else "  (+1)")),
        (t["qty_console"] if is_console else t["qty"], str(b.get("quantity", 1))),
        (t["dur"], f"{dur / 60:g} {t['h']}" if dur else "—"),
    ]
    if money:
        rows.append((t["price"], money))
    cust = b.get("customer") or {}
    guest = cust.get("username") and f"@{cust['username']}" or latin(cust.get("name") or "")
    if guest:
        rows.append((t["guest"], guest))
    rows.append((t["code"], b.get("code") or b["id"][:8].upper()))
    lf = _font("Regular", 30)
    y = py + 50
    for label, value in rows:
        d.text((x0 + 50, y + 4), label, font=lf, fill=MUTED)
        vfont = _fit(d, value, "Bold", 36, (x1 - x0) // 2)
        d.text((x1 - 50 - d.textlength(value, font=vfont), y), value, font=vfont, fill=INK)
        y += 74

    # barcode-like strip from the booking id (decorative, unique per booking)
    digest = hashlib.sha256(b["id"].encode()).digest()
    bx, by = x0 + 50, y1 - 120
    for i, byte in enumerate(digest * 2):
        w = 2 + byte % 5
        if bx + w > x1 - 50:
            break
        if i % 2 == 0:
            d.rectangle((bx, by, bx + w, by + 70), fill=BLACK)
        bx += w + 3

    # footer
    note = t["hold"].format(m=hold_minutes)
    nf = _font("Regular", 27)
    fy = H - 150
    for line in _wrap(d, note, nf, W - 160)[:2]:
        d.text((80, fy), line, font=nf, fill=ON_BG_MUTED)
        fy += 38
    foot = latin("  ·  ".join(x for x in (address, instagram) if x))
    if foot:
        d.text((80, fy + 8), foot, font=_fit(d, foot, "Bold", 27, W - 160), fill=ON_BG)

    out = io.BytesIO()
    img.save(out, "PNG", optimize=True)
    return out.getvalue()
