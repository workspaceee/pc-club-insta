"""Club currency: one place that formats every amount shown to clients and staff."""

CURRENCIES: dict[str, dict] = {
    "RUB": {"symbol": "₽", "name": "Российский рубль", "position": "after"},
    "KZT": {"symbol": "₸", "name": "Казахстанский тенге", "position": "after"},
    "UAH": {"symbol": "₴", "name": "Украинская гривна", "position": "after"},
    "BYN": {"symbol": "Br", "name": "Белорусский рубль", "position": "after"},
    "UZS": {"symbol": "сум", "name": "Узбекский сум", "position": "after"},
    "KGS": {"symbol": "сом", "name": "Киргизский сом", "position": "after"},
    "AMD": {"symbol": "֏", "name": "Армянский драм", "position": "after"},
    "AZN": {"symbol": "₼", "name": "Азербайджанский манат", "position": "after"},
    "GEL": {"symbol": "₾", "name": "Грузинский лари", "position": "after"},
    "TJS": {"symbol": "смн", "name": "Таджикский сомони", "position": "after"},
    "MDL": {"symbol": "L", "name": "Молдавский лей", "position": "after"},
    "TRY": {"symbol": "₺", "name": "Турецкая лира", "position": "after"},
    "PLN": {"symbol": "zł", "name": "Польский злотый", "position": "after"},
    "USD": {"symbol": "$", "name": "Доллар США", "position": "before"},
    "EUR": {"symbol": "€", "name": "Евро", "position": "after"},
    "GBP": {"symbol": "£", "name": "Фунт стерлингов", "position": "before"},
    "AED": {"symbol": "AED", "name": "Дирхам ОАЭ", "position": "after"},
}


def symbol(business: dict) -> str:
    sym = (business.get("currency") or "").strip()
    if sym:
        return sym
    return CURRENCIES.get(business.get("currency_code") or "RUB", CURRENCIES["RUB"])["symbol"]


def fmt_money(amount: float | int | None, business: dict) -> str:
    if amount is None:
        return ""
    dec = 2 if int(business.get("price_decimals") or 0) >= 2 else 0
    num = f"{float(amount):,.{dec}f}".replace(",", " ")
    if dec:
        num = num[:-3] if num.endswith(".00") else num.replace(".", ",")
    sym = symbol(business)
    return f"{sym}{num}" if business.get("currency_position") == "before" else f"{num} {sym}"
