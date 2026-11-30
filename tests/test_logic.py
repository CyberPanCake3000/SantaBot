import random
import re
import string
from datetime import date, datetime, time
from pathlib import Path

import pytest

from santabot.dates import normalize_timezone, parse_date, parse_datetime
from santabot.draw import is_valid_assignment, make_assignment
from santabot.parsing import extract_code, format_budget, parse_budget
from santabot.texts import EN, RU

TODAY = date(2026, 11, 30)


# ---------------------------------------------------------------------- draw


@pytest.mark.parametrize("n", [2, 3, 4, 7, 30, 300])
def test_assignment_is_valid_permutation(n):
    ids = list(range(1, n + 1))
    for seed in range(20):
        mapping = make_assignment(ids, rng=random.Random(seed))
        assert mapping is not None
        assert is_valid_assignment(mapping, ids)


def test_assignment_is_single_cycle_without_exclusions():
    ids = list(range(10))
    mapping = make_assignment(ids, rng=random.Random(1))
    seen, cur = set(), ids[0]
    while cur not in seen:
        seen.add(cur)
        cur = mapping[cur]
    assert seen == set(ids)


def test_assignment_respects_exclusions():
    ids = [1, 2, 3, 4, 5, 6]
    exclusions = [[1, 2], [3, 4], [5, 6], [1, 3]]
    for seed in range(50):
        mapping = make_assignment(ids, exclusions, rng=random.Random(seed))
        assert mapping is not None
        assert is_valid_assignment(mapping, ids, exclusions)


def test_assignment_matching_fallback_finds_solution():
    # Force the matching fallback by disabling cycle attempts.
    ids = [1, 2, 3, 4]
    exclusions = [[1, 2], [3, 4]]
    mapping = make_assignment(ids, exclusions, rng=random.Random(0), cycle_attempts=0)
    assert mapping is not None and is_valid_assignment(mapping, ids, exclusions)


def test_assignment_impossible():
    assert make_assignment([1]) is None
    assert make_assignment([1, 2], [[1, 2]]) is None
    # Person 1 is excluded with everybody.
    assert make_assignment([1, 2, 3, 4], [[1, 2], [1, 3], [1, 4]]) is None


# --------------------------------------------------------------------- dates


@pytest.mark.parametrize(
    "text, expected",
    [
        ("25.12.2026", date(2026, 12, 25)),
        ("25/12/26", date(2026, 12, 25)),
        ("2026-12-25", date(2026, 12, 25)),
        ("25.12", date(2026, 12, 25)),
        ("15.01", date(2027, 1, 15)),  # already passed this year -> next year
        ("30.11", date(2026, 11, 30)),  # today counts
        ("31.02.2026", None),
        ("hello", None),
        ("", None),
    ],
)
def test_parse_date(text, expected):
    assert parse_date(text, TODAY) == expected


def test_parse_datetime():
    default = time(12, 0)
    assert parse_datetime("25.12.2026 18:30", TODAY, default) == datetime(2026, 12, 25, 18, 30)
    assert parse_datetime("25.12.2026, 9.05", TODAY, default) == datetime(2026, 12, 25, 9, 5)
    assert parse_datetime("25.12.2026", TODAY, default) == datetime(2026, 12, 25, 12, 0)
    assert parse_datetime("25.12.2026 25:00", TODAY, default) is None
    assert parse_datetime("25.12.2026 18:00 extra", TODAY, default) is None


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Europe/Moscow", "Europe/Moscow"),
        ("europe/moscow", "Europe/Moscow"),
        ("America/New York", "America/New_York"),
        ("UTC+3", "Etc/GMT-3"),
        ("gmt-5", "Etc/GMT+5"),
        ("+4", "Etc/GMT-4"),
        ("UTC", "UTC"),
        ("UTC+0", "UTC"),
        ("Mars/Olympus", None),
        ("UTC+20", None),
    ],
)
def test_normalize_timezone(text, expected):
    assert normalize_timezone(text) == expected


# ------------------------------------------------------------------- parsing


@pytest.mark.parametrize(
    "text, expected",
    [
        # average amount: (amount, None, currency)
        ("3000", (3000, None, None)),
        ("3000 ₽", (3000, None, "₽")),
        ("3 000 руб", (3000, None, "₽")),
        ("$50", (50, None, "$")),
        ("50 usd", (50, None, "$")),
        ("1.500 €", (1500, None, "€")),
        ("99,99 EUR", (100, None, "€")),
        ("2000 BYN", (2000, None, "Br")),
        ("100 yen", (100, None, "yen")),
        # range: (min, max, currency)
        ("50-100 €", (50, 100, "€")),
        ("50 – 100 EUR", (50, 100, "€")),
        ("$50 - $100", (50, 100, "$")),
        ("от 3000 до 5000 руб", (3000, 5000, "₽")),
        ("From 20 to 30 $", (20, 30, "$")),
        ("3 000 - 5 000 руб", (3000, 5000, "₽")),
        ("1.500-2.000 €", (1500, 2000, "€")),
        ("50...100", (50, 100, None)),
        ("100-50 $", (50, 100, "$")),  # reversed bounds are swapped
        ("50-50 €", (50, None, "€")),  # equal bounds = one amount
        # invalid
        ("50 $ - 100 €", None),  # two different currencies
        ("1-2-3", None),
        ("-50", None),
        ("50-", None),
        ("0", None),
        ("abc", None),
        ("500 something-really-long", None),
    ],
)
def test_parse_budget(text, expected):
    assert parse_budget(text) == expected


def test_format_budget():
    nbsp = "\u00a0"
    assert format_budget(3000, "₽", "ru") == f"~3{nbsp}000 ₽"
    assert format_budget(3000, "₽", "ru", 5000) == f"3{nbsp}000–5{nbsp}000 ₽"
    assert format_budget(50, "€", "en", 100) == "50–100 €"
    assert format_budget(1500, "$", "en") == "~1,500 $"


def test_extract_code():
    assert extract_code("abcd2345") == "ABCD2345"
    assert extract_code("  ABCD 2345 ") == "ABCD2345"
    assert extract_code("https://t.me/santa_bot?start=XYZW7788") == "XYZW7788"
    assert extract_code("привет") is None


# --------------------------------------------------------------------- texts


def _placeholders(template: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(template) if name}


def test_languages_have_same_keys_and_placeholders():
    assert set(RU) == set(EN)
    for key in RU:
        assert _placeholders(RU[key]) == _placeholders(EN[key]), key


def test_all_text_keys_used_in_code_exist():
    source = "\n".join(p.read_text() for p in Path("santabot").rglob("*.py") if p.name != "texts.py")
    keys = set(re.findall(r"""\bt\(\s*\w+,\s*["']([a-z_]+)["']\s*[,)]""", source))
    keys |= set(re.findall(r"""["'](btn_[a-z_]+)["']""", source))
    missing = sorted(k for k in keys if k not in EN)
    assert not missing, missing
