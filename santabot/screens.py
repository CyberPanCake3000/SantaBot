"""Screens = (text, keyboard) pairs that need data from the database, plus ``respond``."""
from __future__ import annotations

from html import escape as h

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from . import keyboards as kb
from . import views
from .config import HARD_PARTICIPANT_LIMIT
from .draw import make_assignment
from .repo import ACTIVE_STATUSES, Doc, Status, display_name
from .services import Services
from .texts import t

Screen = tuple[str, InlineKeyboardMarkup | None]


async def respond(
    target: Message | CallbackQuery,
    text: str,
    markup: InlineKeyboardMarkup | None = None,
    *,
    edit: bool = True,
) -> None:
    """Edit the message with the pressed button, or send a new message."""
    if isinstance(target, CallbackQuery):
        msg = target.message
        if edit and isinstance(msg, Message) and msg.text is not None:
            try:
                await msg.edit_text(text, reply_markup=markup)
                return
            except TelegramBadRequest as exc:
                if "message is not modified" in str(exc):
                    return
        await target.bot.send_message(target.from_user.id, text, reply_markup=markup)
    else:
        await target.answer(text, reply_markup=markup)


async def main_menu(svc: Services, user_id: int, lang: str) -> Screen:
    games = await svc.repo.games_of_user(user_id)
    lines = [t(lang, "menu_title"), ""]
    if games:
        lines.append(t(lang, "menu_games"))
        for game in games:
            crown = " 👑" if game["owner_id"] == user_id else ""
            lines.append(f"• <b>{h(game['name'])}</b>{crown} — {t(lang, 'status_' + game['status'])}")
    else:
        lines.append(t(lang, "menu_no_games"))
    return "\n".join(lines), kb.main_menu(lang, games, user_id)


async def game_card(svc: Services, game: Doc, user_id: int, lang: str) -> Screen:
    repo = svc.repo
    gid = game["_id"]
    me = await repo.get_participant(gid, user_id)
    count = await repo.count_participants(gid)
    is_owner = game["owner_id"] == user_id
    owner_name = None if is_owner else await svc.owner_name(game)
    recipient = None
    has_santa = False
    if me and game["status"] in (Status.DRAWN, Status.FINISHED):
        if me.get("recipient_id"):
            recipient = await repo.get_participant(gid, me["recipient_id"])
        has_santa = await repo.find_santa(gid, user_id) is not None
    text = views.game_card(
        game, lang, is_owner=is_owner, me=me, count=count, owner_name=owner_name, recipient=recipient
    )
    markup = kb.game_card(
        lang, game, is_owner=is_owner, me=me, has_recipient=recipient is not None, has_santa=has_santa
    )
    return text, markup


async def invitation(svc: Services, game: Doc, user_id: int, lang: str) -> Screen:
    """What a person sees after opening an invite link or typing a code."""
    if game["owner_id"] == user_id or await svc.repo.get_participant(game["_id"], user_id):
        return await game_card(svc, game, user_id, lang)
    name = h(game["name"])
    if game["status"] != Status.REGISTRATION:
        return t(lang, "join_closed", name=name), kb.back_to_menu(lang)
    count = await svc.repo.count_participants(game["_id"])
    limit = min(game.get("max_participants") or HARD_PARTICIPANT_LIMIT, HARD_PARTICIPANT_LIMIT)
    if count >= limit:
        return t(lang, "join_full", name=name, max=limit), kb.back_to_menu(lang)
    info = views.game_info(game, lang, owner_name=await svc.owner_name(game), count=count)
    return t(lang, "invitation", name=name, info=info), kb.invitation(lang, game)


async def invite_message(svc: Services, game: Doc, lang: str) -> Screen:
    """A self-contained message the organizer can forward to a group chat."""
    info = views.game_info(game, lang, owner_name=await svc.owner_name(game))
    text = t(
        lang, "invite_text", name=h(game["name"]), info=info, bot=svc.bot_username, code=game["code"]
    )
    return text, kb.invite(lang, game, svc.invite_link(game["code"]))


async def admin(svc: Services, game: Doc, lang: str) -> Screen:
    count = await svc.repo.count_participants(game["_id"])
    info = views.game_info(game, lang, count=count, settings=True)
    text = t(lang, "admin_title", name=h(game["name"]), info=info)
    text += "\n" + t(lang, "info_status", status=t(lang, f"status_{game['status']}"))
    if game["status"] == Status.REGISTRATION and game.get("draw_error"):
        text += "\n\n" + t(
            lang, f"admin_draw_error_{game['draw_error']}", min=svc.config.min_participants
        )
    return text, kb.admin(lang, game)


async def people(svc: Services, game: Doc, lang: str) -> Screen:
    participants = await svc.repo.list_participants(game["_id"])
    users = await svc.repo.get_users(p["user_id"] for p in participants)
    can_kick = game["status"] in ACTIVE_STATUSES
    return (
        views.people(game, participants, users, lang, can_kick),
        kb.people(lang, game, participants, can_kick),
    )


async def exclusions(svc: Services, game: Doc, lang: str) -> Screen:
    participants = await svc.repo.list_participants(game["_id"])
    names = {p["user_id"]: display_name(p) for p in participants}
    text = views.exclusions(game, names, lang)
    pairs = game.get("exclusions", [])
    ids = list(names)
    if pairs and len(ids) >= 2 and make_assignment(ids, pairs) is None:
        text += "\n\n" + t(lang, "admin_draw_error_impossible")
    return text, kb.exclusions(lang, game, names)
