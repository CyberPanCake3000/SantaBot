"""Parsing of free-form user input (pure functions, no I/O)."""
from __future__ import annotations

import re

_CURRENCY_ALIASES: dict[str, tuple[str, ...]] = {
    "₽": ("₽", "р", "р.", "руб", "руб.", "рубль", "рубля", "рублей", "rub", "rur"),
    "$": ("$", "usd", "долл", "доллар", "доллара", "долларов", "dollar", "dollars"),
    "€": ("€", "eur", "euro", "евро"),
    "£": ("£", "gbp"),
    "₸": ("₸", "kzt", "тенге", "тг"),
    "₴": ("₴", "uah", "грн"),
    "Br": ("br", "byn"),
}
_ALIAS_TO_SYMBOL = {alias: symbol for symbol, aliases in _CURRENCY_ALIASES.items() for alias in aliases}

CURRENCY_CHOICES = ["₽", "$", "€", "£", "₸", "Br"]

_NUMBER_RE = re.compile(r"\d(?:[\d  ]*\d)?(?:[.,]\d+)?")
_THOUSANDS_RE = re.compile(r"\d{1,3}(?:[.,]\d{3})+")
_LINK_CODE_RE = re.compile(r"start=([A-Za-z0-9_-]+)")
_CODE_RE = re.compile(r"[A-Za-z0-9]{4,16}")

MAX_BUDGET = 10_000_000


def normalize_currency(raw: str) -> str | None:
    value = raw.strip()
    if not value:
        return None
    symbol = _ALIAS_TO_SYMBOL.get(value.lower())
    if symbol:
        return symbol
    if len(value) > 10 or any(ch.isdigit() for ch in value):
        return None
    return value


def parse_budget(text: str) -> tuple[int, str | None] | None:
    """Parse ``"3000 ₽"``, ``"$50"``, ``"3 000 руб"``, ``"1.500"`` …

    Returns ``(amount, currency_or_None)`` or ``None`` when no valid amount is found.
    If the currency part is present but unrecognisable, the whole input is rejected.
    """
    m = _NUMBER_RE.search(text)
    if not m:
        return None
    number = re.sub(r"[  ]", "", m.group(0))
    if _THOUSANDS_RE.fullmatch(number):
        number = re.sub(r"[.,]", "", number)
    try:
        amount = round(float(number.replace(",", ".")))
    except ValueError:
        return None
    if amount <= 0 or amount > MAX_BUDGET:
        return None
    rest = (text[: m.start()] + " " + text[m.end():]).strip()
    if not rest:
        return amount, None
    currency = normalize_currency(rest)
    if currency is None:
        return None
    return amount, currency


def format_budget(amount: int, currency: str, lang: str) -> str:
    sep = " " if lang == "ru" else ","
    return f"{amount:,}".replace(",", sep) + f" {currency}"


def extract_code(text: str) -> str | None:
    """Extract an invite code from a raw code or from a ``t.me/<bot>?start=CODE`` link."""
    text = text.strip()
    m = _LINK_CODE_RE.search(text)
    if m:
        return m.group(1).upper()
    compact = re.sub(r"\s", "", text)
    if _CODE_RE.fullmatch(compact):
        return compact.upper()
    return None
