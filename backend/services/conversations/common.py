"""Small primitives shared by the processing pipeline and the rules brain."""
RU_MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]


class _SafeDict(dict):
    def __missing__(self, key):
        return ""


def render(tpl: str, **kw) -> str:
    return (tpl or "").format_map(_SafeDict(**kw)).strip()


def ru_date(d: str) -> str:
    try:
        y, m, dd = d.split("-")
        return f"{int(dd)} {RU_MONTHS[int(m) - 1]}"
    except Exception:
        return d


class Outcome:
    def __init__(self, kind: str, text: str = "", reason: str = "", code: str = "", booking: dict | None = None):
        self.kind, self.text, self.reason, self.code, self.booking = kind, text, reason, code, booking

    def dict(self):
        return {"kind": self.kind, "text": self.text, "reason": self.reason, "code": self.code,
                "booking_id": (self.booking or {}).get("id")}
