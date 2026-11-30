"""Game card, leaving, recipient info and the anonymous chat."""
from __future__ import annotations

from html import escape as h

from aiogram import F
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import keyboards as kb
from .. import screens, views
from ..filters import private_router
from ..keyboards import AnonCb, GameCb
from ..repo import Doc, Status, display_name
from ..screens import respond
from ..services import Services
from ..states import AnonChat
from ..texts import t

router = private_router("game")


async def _load_game(callback: CallbackQuery, svc: Services, gid: str, lang: str) -> Doc | None:
    game = await svc.repo.get_game(gid)
    if game is None:
        await callback.answer(t(lang, "game_not_found"), show_alert=True)
        await respond(callback, *await screens.main_menu(svc, callback.from_user.id, lang))
    return game


@router.callback_query(GameCb.filter(F.action == "view"))
async def view_game(
    callback: CallbackQuery, callback_data: GameCb, state: FSMContext, svc: Services, lang: str
) -> None:
    await state.clear()
    game = await _load_game(callback, svc, callback_data.gid, lang)
    if game is None:
        return
    uid = callback.from_user.id
    if game["owner_id"] != uid and not await svc.repo.get_participant(game["_id"], uid):
        await callback.answer(t(lang, "not_member"), show_alert=True)
        await respond(callback, *await screens.main_menu(svc, uid, lang))
        return
    await callback.answer()
    await respond(callback, *await screens.game_card(svc, game, uid, lang))


@router.callback_query(GameCb.filter(F.action == "invite"))
async def invite(callback: CallbackQuery, callback_data: GameCb, svc: Services, lang: str) -> None:
    game = await _load_game(callback, svc, callback_data.gid, lang)
    if game is None:
        return
    if game["owner_id"] != callback.from_user.id:
        await callback.answer(t(lang, "not_owner"), show_alert=True)
        return
    await callback.answer()
    # A fresh message, so it can be forwarded as is.
    await respond(callback, *await screens.invite_message(svc, game, lang), edit=False)


@router.callback_query(GameCb.filter(F.action == "leave"))
async def leave(callback: CallbackQuery, callback_data: GameCb, svc: Services, lang: str) -> None:
    game = await _load_game(callback, svc, callback_data.gid, lang)
    if game is None:
        return
    if game["status"] != Status.REGISTRATION:
        await callback.answer(t(lang, "leave_after_draw"), show_alert=True)
        return
    await callback.answer()
    gid = callback_data.gid
    await respond(
        callback,
        t(lang, "leave_confirm", name=h(game["name"])),
        kb.confirm(lang, "btn_leave_confirm", GameCb(action="leave_ok", gid=gid), GameCb(action="view", gid=gid)),
    )


@router.callback_query(GameCb.filter(F.action == "leave_ok"))
async def leave_confirmed(callback: CallbackQuery, callback_data: GameCb, svc: Services, lang: str) -> None:
    game = await _load_game(callback, svc, callback_data.gid, lang)
    if game is None:
        return
    if game["status"] != Status.REGISTRATION:
        await callback.answer(t(lang, "leave_after_draw"), show_alert=True)
        return
    await svc.remove_participant(game, callback.from_user.id, reason="left")
    await callback.answer()
    text, markup = await screens.main_menu(svc, callback.from_user.id, lang)
    await respond(callback, f"{t(lang, 'left_game', name=h(game['name']))}\n\n{text}", markup)


@router.callback_query(GameCb.filter(F.action == "recipient"))
async def my_recipient(callback: CallbackQuery, callback_data: GameCb, svc: Services, lang: str) -> None:
    game = await _load_game(callback, svc, callback_data.gid, lang)
    if game is None:
        return
    me = await svc.repo.get_participant(game["_id"], callback.from_user.id)
    recipient = None
    if me and me.get("recipient_id"):
        recipient = await svc.repo.get_participant(game["_id"], me["recipient_id"])
    if recipient is None:
        await callback.answer(t(lang, "no_recipient"), show_alert=True)
        return
    await callback.answer()
    await respond(
        callback,
        views.recipient_card(game, recipient, lang),
        kb.open_game(lang, game, write_recipient=game["status"] == Status.DRAWN),
    )


# ------------------------------------------------------------ anonymous chat


async def _resolve_target(svc: Services, game: Doc, me: Doc, target: str) -> int | None:
    if target == "recipient":
        return me.get("recipient_id")
    santa = await svc.repo.find_santa(game["_id"], me["user_id"])
    return santa["user_id"] if santa else None


@router.callback_query(AnonCb.filter())
async def anon_start(
    callback: CallbackQuery, callback_data: AnonCb, state: FSMContext, svc: Services, lang: str
) -> None:
    game = await svc.repo.get_game(callback_data.gid)
    me = await svc.repo.get_participant(game["_id"], callback.from_user.id) if game else None
    if game is None or me is None or game["status"] != Status.DRAWN:
        await callback.answer(t(lang, "anon_unavailable"), show_alert=True)
        return
    if not game.get("anonymous_chat", True):
        await callback.answer(t(lang, "anon_disabled"), show_alert=True)
        return
    if await _resolve_target(svc, game, me, callback_data.target) is None:
        await callback.answer(t(lang, "anon_unavailable"), show_alert=True)
        return
    await state.set_state(AnonChat.message)
    await state.update_data(gid=callback_data.gid, target=callback_data.target)
    await callback.answer()
    await respond(
        callback, t(lang, f"anon_prompt_{callback_data.target}"), kb.anon_cancel(lang, game), edit=False
    )


@router.message(AnonChat.message)
async def anon_send(message: Message, state: FSMContext, svc: Services, lang: str) -> None:
    data = await state.get_data()
    await state.clear()
    game = await svc.repo.get_game(data.get("gid"))
    me = await svc.repo.get_participant(game["_id"], message.from_user.id) if game else None
    if game is None or me is None or game["status"] != Status.DRAWN or not game.get("anonymous_chat", True):
        await message.answer(t(lang, "anon_unavailable"), reply_markup=kb.back_to_menu(lang))
        return
    target = data.get("target")
    target_id = await _resolve_target(svc, game, me, target)
    if target_id is None:
        await message.answer(t(lang, "anon_unavailable"), reply_markup=kb.open_game(lang, game))
        return

    target_lang = await svc.repo.get_lang(target_id)
    if target == "recipient":
        # I am their Santa: they must not learn who I am.
        header = t(target_lang, "anon_from_santa", game=h(game["name"]))
        reply_target = "santa"
    else:
        # I am their recipient: my Santa already knows my name.
        header = t(target_lang, "anon_from_recipient", name=h(display_name(me)), game=h(game["name"]))
        reply_target = "recipient"

    if await svc.send(target_id, header) is None:
        await message.answer(t(lang, "anon_failed"), reply_markup=kb.open_game(lang, game))
        return
    try:
        # copy_message (unlike forward) does not reveal the original sender.
        await svc.bot.copy_message(
            chat_id=target_id,
            from_chat_id=message.chat.id,
            message_id=message.message_id,
            reply_markup=kb.reply_anon(target_lang, game, reply_target),
        )
    except TelegramForbiddenError:
        await svc.handle_user_blocked(target_id)
        await message.answer(t(lang, "anon_failed"), reply_markup=kb.open_game(lang, game))
        return
    except TelegramBadRequest:
        await message.answer(t(lang, "anon_failed"), reply_markup=kb.open_game(lang, game))
        return
    await message.answer(t(lang, "anon_sent"), reply_markup=kb.open_game(lang, game))
