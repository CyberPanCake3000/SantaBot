"""Date, time and timezone helpers (pure functions, no I/O)."""
from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

_DMY_RE = re.compile(r"^(\d{1,2})[./\-](\d{1,2})(?:[./\-](\d{4}|\d{2}))?$")
_ISO_RE = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")
_TIME_RE = re.compile(r"^(\d{1,2})[:.](\d{2})$")
_OFFSET_RE = re.compile(r"^(?:UTC|GMT)?\s*([+-])\s*(\d{1,2})$", re.IGNORECASE)

MONTHS = {
    "ru": [
        "января", "февраля", "марта", "апреля", "мая", "июня",
        "июля", "августа", "сентября", "октября", "ноября", "декабря",
    ],
    "en": [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December",
    ],
}

TIMEZONE_CHOICES = [
    "Europe/Kaliningrad",
    "Europe/Moscow",
    "Europe/Samara",
    "Asia/Yekaterinburg",
    "Asia/Omsk",
    "Asia/Novosibirsk",
    "Asia/Irkutsk",
    "Asia/Vladivostok",
    "Asia/Almaty",
    "Europe/Minsk",
    "Europe/Berlin",
    "Europe/London",
    "America/New_York",
    "UTC",
]

_CITY_NAMES_RU = {
    "Europe/Kaliningrad": "Калининград",
    "Europe/Moscow": "Москва",
    "Europe/Samara": "Самара",
    "Asia/Yekaterinburg": "Екатеринбург",
    "Asia/Omsk": "Омск",
    "Asia/Novosibirsk": "Новосибирск",
    "Asia/Irkutsk": "Иркутск",
    "Asia/Vladivostok": "Владивосток",
    "Asia/Almaty": "Алматы",
    "Europe/Minsk": "Минск",
    "Europe/Berlin": "Берлин",
    "Europe/London": "Лондон",
    "America/New_York": "Нью-Йорк",
}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _safe_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def parse_date(text: str, today: date) -> date | None:
    """Parse ``DD.MM.YYYY``, ``DD.MM.YY``, ``DD.MM`` (nearest future) or ``YYYY-MM-DD``."""
    text = text.strip()
    m = _ISO_RE.match(text)
    if m:
        year, month, day = map(int, m.groups())
        return _safe_date(year, month, day)
    m = _DMY_RE.match(text)
    if not m:
        return None
    day, month = int(m.group(1)), int(m.group(2))
    year_raw = m.group(3)
    if year_raw is None:
        candidate = _safe_date(today.year, month, day)
        if candidate is not None and candidate >= today:
            return candidate
        return _safe_date(today.year + 1, month, day)
    year = int(year_raw)
    if year < 100:
        year += 2000
    return _safe_date(year, month, day)


def parse_datetime(text: str, today: date, default_time: time) -> datetime | None:
    """Parse a date with an optional ``HH:MM`` time. Returns a naive (local) datetime."""
    parts = text.replace(",", " ").split()
    if not parts or len(parts) > 2:
        return None
    day = parse_date(parts[0], today)
    if day is None:
        return None
    at = default_time
    if len(parts) == 2:
        m = _TIME_RE.match(parts[1])
        if not m:
            return None
        hours, minutes = int(m.group(1)), int(m.group(2))
        if not (0 <= hours <= 23 and 0 <= minutes <= 59):
            return None
        at = time(hours, minutes)
    return datetime.combine(day, at)


@lru_cache(maxsize=1)
def _timezones_by_lower() -> dict[str, str]:
    return {name.lower(): name for name in available_timezones()}


def normalize_timezone(text: str) -> str | None:
    """Turn user input into a valid IANA timezone name (or ``None``).

    Accepts IANA names in any letter case and UTC offsets like ``UTC+3``, ``GMT-5``, ``+4``.
    """
    raw = text.strip()
    if not raw:
        return None
    m = _OFFSET_RE.match(raw)
    if m:
        sign, hours = m.group(1), int(m.group(2))
        if hours == 0:
            return "UTC"
        if hours > 14 or (sign == "-" and hours > 12):
            return None
        # POSIX-style Etc zones have the sign inverted: UTC+3 == Etc/GMT-3.
        return f"Etc/GMT{'-' if sign == '+' else '+'}{hours}"
    if raw.upper() in ("UTC", "GMT", "Z"):
        return "UTC"
    name = _timezones_by_lower().get(raw.lower().replace(" ", "_"))
    if name is None:
        return None
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return None
    return name


def offset_label(tz_name: str, at: datetime | None = None) -> str:
    at = at or utcnow()
    offset = at.astimezone(ZoneInfo(tz_name)).utcoffset() or timedelta(0)
    total_minutes = int(offset.total_seconds() // 60)
    sign = "+" if total_minutes >= 0 else "-"
    hours, minutes = divmod(abs(total_minutes), 60)
    return f"UTC{sign}{hours}" + (f":{minutes:02d}" if minutes else "")


def timezone_label(tz_name: str, lang: str) -> str:
    offset = offset_label(tz_name)
    if tz_name == "UTC" or tz_name.startswith("Etc/"):
        return offset
    if lang == "ru" and tz_name in _CITY_NAMES_RU:
        city = _CITY_NAMES_RU[tz_name]
    else:
        city = tz_name.rsplit("/", 1)[-1].replace("_", " ")
    return f"{city} ({offset})"


def local_to_utc(naive_local: datetime, tz_name: str) -> datetime:
    return naive_local.replace(tzinfo=ZoneInfo(tz_name)).astimezone(timezone.utc)


def utc_to_local(moment: datetime, tz_name: str) -> datetime:
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(ZoneInfo(tz_name))


def format_date(day: date, lang: str) -> str:
    months = MONTHS.get(lang, MONTHS["en"])
    if lang == "ru":
        return f"{day.day} {months[day.month - 1]} {day.year}"
    return f"{months[day.month - 1]} {day.day}, {day.year}"


def format_datetime(moment: datetime, lang: str) -> str:
    sep = ", " if lang == "ru" else " at "
    return f"{format_date(moment.date(), lang)}{sep}{moment:%H:%M}"
