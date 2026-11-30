"""Parsing of free-form user input (pure functions, no I/O)."""
from __future__ import annotations

import re
from typing import NamedTuple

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
# "50-100", "50 – 100", "50...100", "50 до 100", "50 to 100" (and "от 50 …" / "from 50 …").
_RANGE_SEP_RE = re.compile(r"\s*(?:-|–|—|\.{2,3}|…|\bдо\b|\bto\b)\s*", re.IGNORECASE)
_FROM_RE = re.compile(r"^(?:от|from)\b\s*", re.IGNORECASE)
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


class Budget(NamedTuple):
    amount: int  # the average amount, or the lower bound of a range
    amount_max: int | None  # the upper bound of a range; None for a single amount
    currency: str | None  # None when the user didn't type a currency


def parse_budget(text: str) -> Budget | None:
    """Parse an average amount or a range.

    Amounts: ``"3000 ₽"``, ``"$50"``, ``"3 000 руб"``, ``"1.500"``.
    Ranges: ``"50-100 €"``, ``"50 – 100 EUR"``, ``"$50 - $100"``, ``"от 3000 до 5000 руб"``,
    ``"50 to 100 usd"``. Reversed bounds are swapped; equal bounds mean a single amount.
    Returns ``None`` if the input can't be understood (e.g. two different currencies).
    """
    parts = _RANGE_SEP_RE.split(_FROM_RE.sub("", text.strip()))
    if len(parts) == 1:
        single = _parse_amount(parts[0])
        return Budget(single[0], None, single[1]) if single else None
    if len(parts) != 2:
        return None
    low, high = _parse_amount(parts[0]), _parse_amount(parts[1])
    if low is None or high is None:
        return None
    currencies = {c for c in (low[1], high[1]) if c}
    if len(currencies) > 1:
        return None
    a, b = sorted((low[0], high[0]))
    return Budget(a, b if b != a else None, currencies.pop() if currencies else None)


def _parse_amount(text: str) -> tuple[int, str | None] | None:
    """One amount with an optional currency. An unrecognisable currency rejects the input."""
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


def format_amount(amount: int, lang: str, amount_max: int | None = None) -> str:
    """``"3 000"`` or ``"50–100"`` (thousands separator depends on the language)."""
    sep = " " if lang == "ru" else ","

    def num(value: int) -> str:
        return f"{value:,}".replace(",", sep)

    return f"{num(amount)}–{num(amount_max)}" if amount_max else num(amount)


def format_budget(amount: int, currency: str, lang: str, amount_max: int | None = None) -> str:
    """``"~3 000 ₽"`` for an average amount, ``"50–100 €"`` for a range."""
    if amount_max:
        return f"{format_amount(amount, lang, amount_max)} {currency}"
    return f"~{format_amount(amount, lang)} {currency}"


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
