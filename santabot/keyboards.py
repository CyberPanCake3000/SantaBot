"""Inline keyboards and callback data.

Telegram limits callback data to 64 bytes, so game ids (24 chars) plus a user id fit,
but nothing much bigger.
"""
from __future__ import annotations

from urllib.parse import quote

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from .dates import TIMEZONE_CHOICES, timezone_label
from .parsing import CURRENCY_CHOICES
from .repo import Doc, Status, display_name
from .texts import t


class MenuCb(CallbackData, prefix="m"):
    action: str  # main | new | join | lang | help


class LangCb(CallbackData, prefix="l"):
    code: str


class WizCb(CallbackData, prefix="w"):
    action: str  # cancel | skip_exchange | part_yes | part_no | create


class CurCb(CallbackData, prefix="c"):
    code: str  # index in CURRENCY_CHOICES or "other"


class TzCb(CallbackData, prefix="t"):
    idx: int  # index in TIMEZONE_CHOICES, -1 = type manually


class GameCb(CallbackData, prefix="g"):
    action: str
    gid: str


class EditCb(CallbackData, prefix="e"):
    field: str
    gid: str


class UserCb(CallbackData, prefix="u"):
    action: str  # kick | kick_ok | ex1 | ex2
    gid: str
    uid: int


class ExclDelCb(CallbackData, prefix="x"):
    gid: str
    idx: int


class ProfileCb(CallbackData, prefix="p"):
    action: str  # show | fill | name | wishes | dislikes | usetg | skip
    gid: str


class AnonCb(CallbackData, prefix="a"):
    target: str  # recipient | santa
    gid: str


def _gid(game: Doc) -> str:
    return str(game["_id"])


def _btn(text: str, cb: CallbackData) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=cb.pack())


def back_to_menu(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[_btn(t(lang, "btn_menu"), MenuCb(action="main"))]])


def back_to_game(lang: str, game: Doc) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[_btn(t(lang, "btn_back"), GameCb(action="view", gid=_gid(game)))]]
    )


def back_to_admin(lang: str, game: Doc) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[_btn(t(lang, "btn_back"), GameCb(action="admin", gid=_gid(game)))]]
    )


def after_farewell(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn(t(lang, "btn_new_game"), MenuCb(action="new"))],
            [_btn(t(lang, "btn_menu"), MenuCb(action="main"))],
        ]
    )


def wizard_cancel(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[_btn(t(lang, "btn_cancel"), WizCb(action="cancel"))]])


_STATUS_ICONS = {
    Status.REGISTRATION: "📝",
    Status.DRAWING: "⏳",
    Status.DRAWN: "🎲",
    Status.FINISHED: "✅",
}


def main_menu(lang: str, games: list[Doc], user_id: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for game in games:
        crown = "👑 " if game["owner_id"] == user_id else ""
        icon = _STATUS_ICONS.get(game["status"], "🎄")
        b.row(_btn(f"{icon} {crown}{game['name']}", GameCb(action="view", gid=_gid(game))))
    b.row(_btn(t(lang, "btn_new_game"), MenuCb(action="new")))
    b.row(_btn(t(lang, "btn_join"), MenuCb(action="join")))
    b.row(
        _btn(t(lang, "btn_language"), MenuCb(action="lang")),
        _btn(t(lang, "btn_help"), MenuCb(action="help")),
    )
    return b.as_markup()


def languages() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn("🇷🇺 Русский", LangCb(code="ru")),
                _btn("🇬🇧 English", LangCb(code="en")),
            ]
        ]
    )


# ------------------------------------------------------------------ creation


def currencies(lang: str) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for idx, symbol in enumerate(CURRENCY_CHOICES):
        b.button(text=symbol, callback_data=CurCb(code=str(idx)))
    b.button(text=t(lang, "btn_currency_other"), callback_data=CurCb(code="other"))
    b.adjust(4)
    b.row(_btn(t(lang, "btn_cancel"), WizCb(action="cancel")))
    return b.as_markup()


def timezones(lang: str, cancel: CallbackData) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for idx, name in enumerate(TIMEZONE_CHOICES):
        b.button(text=timezone_label(name, lang), callback_data=TzCb(idx=idx))
    b.button(text=t(lang, "btn_tz_other"), callback_data=TzCb(idx=-1))
    b.adjust(2)
    b.row(_btn(t(lang, "btn_cancel"), cancel))
    return b.as_markup()


def skip_exchange(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn(t(lang, "btn_skip"), WizCb(action="skip_exchange"))],
            [_btn(t(lang, "btn_cancel"), WizCb(action="cancel"))],
        ]
    )


def participate(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn(t(lang, "btn_participate_yes"), WizCb(action="part_yes"))],
            [_btn(t(lang, "btn_participate_no"), WizCb(action="part_no"))],
            [_btn(t(lang, "btn_cancel"), WizCb(action="cancel"))],
        ]
    )


def confirm_create(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn(t(lang, "btn_create"), WizCb(action="create"))],
            [_btn(t(lang, "btn_cancel"), WizCb(action="cancel"))],
        ]
    )


def invite(lang: str, game: Doc, link: str) -> InlineKeyboardMarkup:
    share_url = (
        f"https://t.me/share/url?url={quote(link, safe='')}"
        f"&text={quote(t(lang, 'share_text', name=game['name']), safe='')}"
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=t(lang, "btn_join_game"), url=link)],
            [InlineKeyboardButton(text=t(lang, "btn_share"), url=share_url)],
        ]
    )


# ---------------------------------------------------------------------- game


def game_card(
    lang: str, game: Doc, *, is_owner: bool, me: Doc | None, has_recipient: bool, has_santa: bool
) -> InlineKeyboardMarkup:
    gid = _gid(game)
    status = game["status"]
    b = InlineKeyboardBuilder()
    if me:
        if status == Status.DRAWN:
            if has_recipient:
                b.row(_btn(t(lang, "btn_my_recipient"), GameCb(action="recipient", gid=gid)))
            if game.get("anonymous_chat", True):
                row = []
                if has_recipient:
                    row.append(_btn(t(lang, "btn_write_recipient"), AnonCb(target="recipient", gid=gid)))
                if has_santa:
                    row.append(_btn(t(lang, "btn_write_santa"), AnonCb(target="santa", gid=gid)))
                if row:
                    b.row(*row)
        if status in (Status.REGISTRATION, Status.DRAWN):
            b.row(_btn(t(lang, "btn_profile"), ProfileCb(action="show", gid=gid)))
        if status == Status.REGISTRATION:
            b.row(_btn(t(lang, "btn_leave"), GameCb(action="leave", gid=gid)))
    elif is_owner and status == Status.REGISTRATION:
        b.row(_btn(t(lang, "btn_participate"), GameCb(action="join", gid=gid)))
    if is_owner:
        row = [_btn(t(lang, "btn_manage"), GameCb(action="admin", gid=gid))]
        if status == Status.REGISTRATION:
            row.append(_btn(t(lang, "btn_invite"), GameCb(action="invite", gid=gid)))
        b.row(*row)
    b.row(_btn(t(lang, "btn_menu"), MenuCb(action="main")))
    return b.as_markup()


def open_game(lang: str, game: Doc, *, write_recipient: bool = False) -> InlineKeyboardMarkup:
    gid = _gid(game)
    rows = []
    if write_recipient and game.get("anonymous_chat", True):
        rows.append([_btn(t(lang, "btn_write_recipient"), AnonCb(target="recipient", gid=gid))])
    rows.append([_btn(t(lang, "btn_open_game"), GameCb(action="view", gid=gid))])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def invitation(lang: str, game: Doc) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn(t(lang, "btn_join_confirm"), GameCb(action="join", gid=_gid(game)))],
            [_btn(t(lang, "btn_decline"), MenuCb(action="main"))],
        ]
    )


def confirm(lang: str, yes_text_key: str, yes: CallbackData, no: CallbackData) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn(t(lang, yes_text_key), yes)],
            [_btn(t(lang, "btn_cancel"), no)],
        ]
    )


def reply_anon(lang: str, game: Doc, target: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[_btn(t(lang, "btn_reply"), AnonCb(target=target, gid=_gid(game)))]]
    )


def anon_cancel(lang: str, game: Doc) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[_btn(t(lang, "btn_cancel"), GameCb(action="view", gid=_gid(game)))]]
    )


# ------------------------------------------------------------------- profile


def profile_view(lang: str, game: Doc) -> InlineKeyboardMarkup:
    gid = _gid(game)
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn(t(lang, "btn_edit_name"), ProfileCb(action="name", gid=gid)),
                _btn(t(lang, "btn_edit_wishes"), ProfileCb(action="wishes", gid=gid)),
            ],
            [_btn(t(lang, "btn_edit_dislikes"), ProfileCb(action="dislikes", gid=gid))],
            [_btn(t(lang, "btn_back"), GameCb(action="view", gid=gid))],
        ]
    )


def profile_question(
    lang: str, game: Doc, field: str, *, tg_name: str | None = None, single: bool = False
) -> InlineKeyboardMarkup | None:
    gid = _gid(game)
    rows = []
    if field == "name" and tg_name:
        label = tg_name if len(tg_name) <= 30 else tg_name[:29] + "…"
        rows.append([_btn(t(lang, "btn_use_tg_name", name=label), ProfileCb(action="usetg", gid=gid))])
    if field == "dislikes":
        rows.append([_btn(t(lang, "btn_skip"), ProfileCb(action="skip", gid=gid))])
    if single:
        rows.append([_btn(t(lang, "btn_cancel"), ProfileCb(action="show", gid=gid))])
    return InlineKeyboardMarkup(inline_keyboard=rows) if rows else None


def fill_profile(lang: str, game: Doc) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[_btn(t(lang, "btn_fill_profile"), ProfileCb(action="fill", gid=_gid(game)))]]
    )


# --------------------------------------------------------------------- admin


def admin(lang: str, game: Doc) -> InlineKeyboardMarkup:
    gid = _gid(game)
    status = game["status"]
    registration = status == Status.REGISTRATION
    active = status in (Status.REGISTRATION, Status.DRAWN)
    b = InlineKeyboardBuilder()
    if active:
        b.row(
            _btn(t(lang, "btn_edit_game_name"), EditCb(field="name", gid=gid)),
            _btn(t(lang, "btn_edit_budget"), EditCb(field="budget", gid=gid)),
        )
        if registration:
            b.row(
                _btn(t(lang, "btn_edit_draw"), EditCb(field="draw", gid=gid)),
                _btn(t(lang, "btn_edit_exchange"), EditCb(field="exchange", gid=gid)),
            )
        else:
            b.row(_btn(t(lang, "btn_edit_exchange"), EditCb(field="exchange", gid=gid)))
        tz_row = [_btn(t(lang, "btn_edit_tz"), EditCb(field="tz", gid=gid))]
        if registration:
            tz_row.append(_btn(t(lang, "btn_edit_max"), EditCb(field="max", gid=gid)))
        b.row(*tz_row)
        anon_key = "btn_anon_on" if game.get("anonymous_chat", True) else "btn_anon_off"
        b.row(
            _btn(t(lang, anon_key), EditCb(field="anon", gid=gid)),
            _btn(t(lang, "btn_edit_rules"), EditCb(field="rules", gid=gid)),
        )
    people_row = [_btn(t(lang, "btn_people"), GameCb(action="people", gid=gid))]
    if registration:
        people_row.append(_btn(t(lang, "btn_exclusions"), GameCb(action="excl", gid=gid)))
    b.row(*people_row)
    if registration:
        b.row(_btn(t(lang, "btn_draw_now"), GameCb(action="draw", gid=gid)))
    b.row(_btn(t(lang, "btn_delete"), GameCb(action="delete", gid=gid)))
    b.row(_btn(t(lang, "btn_back"), GameCb(action="view", gid=gid)))
    return b.as_markup()


def edit_prompt(lang: str, game: Doc, field: str) -> InlineKeyboardMarkup:
    gid = _gid(game)
    rows = []
    if field == "exchange" and game.get("exchange_date"):
        rows.append([_btn(t(lang, "btn_clear_exchange"), EditCb(field="exchange_clear", gid=gid))])
    if field == "rules" and game.get("rules"):
        rows.append([_btn(t(lang, "btn_clear_rules"), EditCb(field="rules_clear", gid=gid))])
    rows.append([_btn(t(lang, "btn_cancel"), GameCb(action="admin", gid=gid))])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def draw_failed(lang: str, game: Doc) -> InlineKeyboardMarkup:
    gid = _gid(game)
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn(t(lang, "btn_draw_now"), GameCb(action="draw", gid=gid))],
            [_btn(t(lang, "btn_edit_draw"), EditCb(field="draw", gid=gid))],
            [_btn(t(lang, "btn_manage"), GameCb(action="admin", gid=gid))],
        ]
    )


def people(lang: str, game: Doc, participants: list[Doc], can_kick: bool) -> InlineKeyboardMarkup:
    gid = _gid(game)
    b = InlineKeyboardBuilder()
    if can_kick:
        for p in participants:
            if p["user_id"] == game["owner_id"]:
                continue
            b.button(text=f"❌ {display_name(p)}", callback_data=UserCb(action="kick", gid=gid, uid=p["user_id"]))
        b.adjust(2)
    b.row(_btn(t(lang, "btn_back"), GameCb(action="admin", gid=gid)))
    return b.as_markup()


def exclusions(lang: str, game: Doc, names: dict[int, str]) -> InlineKeyboardMarkup:
    gid = _gid(game)
    b = InlineKeyboardBuilder()
    for idx, (a, c) in enumerate(game.get("exclusions", [])):
        b.row(_btn(f"❌ {names.get(a, '?')} ↔ {names.get(c, '?')}", ExclDelCb(gid=gid, idx=idx)))
    b.row(_btn(t(lang, "btn_excl_add"), GameCb(action="excl_add", gid=gid)))
    b.row(_btn(t(lang, "btn_back"), GameCb(action="admin", gid=gid)))
    return b.as_markup()


def pick_participant(
    lang: str, game: Doc, participants: list[Doc], action: str, skip_uid: int | None = None
) -> InlineKeyboardMarkup:
    gid = _gid(game)
    b = InlineKeyboardBuilder()
    for p in participants:
        if p["user_id"] == skip_uid:
            continue
        b.button(text=display_name(p), callback_data=UserCb(action=action, gid=gid, uid=p["user_id"]))
    b.adjust(2)
    b.row(_btn(t(lang, "btn_cancel"), GameCb(action="excl", gid=gid)))
    return b.as_markup()
