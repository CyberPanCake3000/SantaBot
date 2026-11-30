"""Builders for message texts (no I/O)."""
from __future__ import annotations

from datetime import date
from html import escape as h

from .dates import format_date, format_datetime, timezone_label, utc_to_local
from .parsing import format_budget
from .repo import Doc, Status, display_name
from .texts import t


def budget(game: Doc, lang: str) -> str:
    return h(format_budget(game["budget"], game["currency"], lang, game.get("budget_max")))


def draw_when(game: Doc, lang: str) -> str:
    return format_datetime(utc_to_local(game["draw_at"], game["timezone"]), lang)


def draw_time(game: Doc) -> str:
    return f"{utc_to_local(game['draw_at'], game['timezone']):%H:%M}"


def exchange_when(game: Doc, lang: str) -> str | None:
    raw = game.get("exchange_date")
    return format_date(date.fromisoformat(raw), lang) if raw else None


def game_info(
    game: Doc,
    lang: str,
    *,
    owner_name: str | None = None,
    count: int | None = None,
    settings: bool = False,
) -> str:
    lines = []
    if owner_name:
        lines.append(t(lang, "info_owner", name=h(owner_name)))
    lines.append(t(lang, "info_budget", budget=budget(game, lang)))
    lines.append(t(lang, "info_draw", date=draw_when(game, lang)))
    exchange = exchange_when(game, lang)
    lines.append(t(lang, "info_exchange", date=exchange) if exchange else t(lang, "info_exchange_none"))
    if settings:
        lines.append(t(lang, "info_timezone", tz=h(timezone_label(game["timezone"], lang))))
    if count is not None:
        if game.get("max_participants"):
            lines.append(t(lang, "info_participants_max", count=count, max=game["max_participants"]))
        else:
            lines.append(t(lang, "info_participants", count=count))
    if settings:
        lines.append(t(lang, "info_anon_on" if game.get("anonymous_chat", True) else "info_anon_off"))
        if game["status"] == Status.REGISTRATION:
            lines.append(t(lang, "info_code", code=game["code"]))
    if game.get("rules"):
        lines.append(t(lang, "info_rules", rules=h(game["rules"])))
    return "\n".join(lines)


def game_card(
    game: Doc,
    lang: str,
    *,
    is_owner: bool,
    me: Doc | None,
    count: int,
    owner_name: str | None,
    recipient: Doc | None,
) -> str:
    parts = [
        t(lang, "game_title", name=h(game["name"])),
        "",
        game_info(game, lang, owner_name=None if is_owner else owner_name, count=count),
        t(lang, "info_status", status=t(lang, f"status_{game['status']}")),
    ]
    if me:
        if game["status"] in (Status.DRAWN, Status.FINISHED):
            parts.append("")
            if recipient:
                parts.append(t(lang, "card_recipient", name=h(display_name(recipient))))
            else:
                parts.append(t(lang, "card_no_recipient"))
        if game["status"] in (Status.REGISTRATION, Status.DRAWN):
            parts.append("")
            parts.append(t(lang, "card_profile_ok" if me.get("completed") else "card_profile_missing"))
    elif is_owner:
        parts.append("")
        parts.append(t(lang, "card_organizer_only"))
    return "\n".join(parts)


def recipient_card(game: Doc, recipient: Doc, lang: str) -> str:
    wishes = h(recipient["wishes"]) if recipient.get("wishes") else t(lang, "not_filled")
    if recipient.get("dislikes"):
        dislikes = h(recipient["dislikes"])
    elif recipient.get("dislikes") is None:
        dislikes = t(lang, "not_filled")
    else:
        dislikes = t(lang, "dash")
    text = t(
        lang,
        "recipient_card",
        name=h(display_name(recipient)),
        wishes=wishes,
        dislikes=dislikes,
        budget=budget(game, lang),
    )
    exchange = exchange_when(game, lang)
    if exchange:
        text += t(lang, "recipient_card_exchange", date=exchange)
    return text


def profile(game: Doc, p: Doc, lang: str) -> str:
    def value(field: str) -> str:
        if p.get(field):
            return h(p[field])
        if field == "dislikes" and p.get(field) == "":
            return t(lang, "dash")
        return t(lang, "not_filled")

    return t(
        lang,
        "profile_view",
        game=h(game["name"]),
        name=value("name"),
        wishes=value("wishes"),
        dislikes=value("dislikes"),
    )


def people(game: Doc, participants: list[Doc], users: dict[int, Doc], lang: str, can_kick: bool) -> str:
    if not participants:
        body = t(lang, "people_empty")
    else:
        lines = []
        for i, p in enumerate(participants, 1):
            mark = "✅" if p.get("completed") else "⏳"
            line = f"{i}. {mark} {h(display_name(p))}"
            username = (users.get(p["user_id"]) or {}).get("username")
            if username:
                line += f" (@{h(username)})"
            if p["user_id"] == game["owner_id"]:
                line += " 👑"
            lines.append(line)
        body = "\n".join(lines) + t(lang, "people_legend")
        if can_kick and any(p["user_id"] != game["owner_id"] for p in participants):
            body += t(lang, "people_kick_hint")
    return t(lang, "people_title", name=h(game["name"]), count=len(participants), list=body)


def exclusions(game: Doc, names: dict[int, str], lang: str) -> str:
    pairs = game.get("exclusions", [])
    if pairs:
        body = "\n".join(f"• {h(names.get(a, '?'))} ↔ {h(names.get(b, '?'))}" for a, b in pairs)
    else:
        body = t(lang, "excl_empty")
    return t(lang, "excl_title", list=body)
