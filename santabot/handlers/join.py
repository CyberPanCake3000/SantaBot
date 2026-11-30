"""Joining a game (invite link / code) and filling in the participant profile."""
from __future__ import annotations

from html import escape as h

from aiogram import F
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import keyboards as kb
from .. import screens, views
from ..config import HARD_PARTICIPANT_LIMIT
from ..filters import TEXT, private_router
from ..keyboards import GameCb, ProfileCb
from ..parsing import extract_code
from ..repo import ACTIVE_STATUSES, Doc, Status, next_missing_field
from ..screens import respond
from ..services import Services
from ..states import JoinGame, ProfileForm
from ..texts import t

router = private_router("join")

FIELD_STATES = {
    "name": ProfileForm.name,
    "wishes": ProfileForm.wishes,
    "dislikes": ProfileForm.dislikes,
}
FIELD_PROMPTS = {
    "name": "profile_ask_name",
    "wishes": "profile_ask_wishes",
    "dislikes": "profile_ask_dislikes",
}
FIELD_LIMITS = {"name": 64, "wishes": 1000, "dislikes": 1000}


# ---------------------------------------------------------------------- join


async def ask_code(target: Message | CallbackQuery, state: FSMContext, lang: str) -> None:
    await state.set_state(JoinGame.code)
    await respond(target, t(lang, "join_prompt"), kb.wizard_cancel(lang))


async def open_invitation(message: Message, svc: Services, code: str, lang: str) -> bool:
    game = await svc.repo.get_game_by_code(code)
    if game is None:
        return False
    await respond(message, *await screens.invitation(svc, game, message.from_user.id, lang))
    return True


@router.message(JoinGame.code, TEXT)
async def got_code(message: Message, state: FSMContext, svc: Services, lang: str) -> None:
    code = extract_code(message.text)
    game = await svc.repo.get_game_by_code(code) if code else None
    if game is None:
        await message.answer(t(lang, "err_code"), reply_markup=kb.wizard_cancel(lang))
        return
    await state.clear()
    await respond(message, *await screens.invitation(svc, game, message.from_user.id, lang))


@router.callback_query(GameCb.filter(F.action == "join"))
async def join_game(
    callback: CallbackQuery, callback_data: GameCb, state: FSMContext, svc: Services, lang: str
) -> None:
    user = callback.from_user
    repo = svc.repo
    game = await repo.get_game(callback_data.gid)
    if game is None:
        await callback.answer(t(lang, "game_not_found"), show_alert=True)
        return
    if await repo.get_participant(game["_id"], user.id):
        await callback.answer(t(lang, "already_member"))
        await respond(callback, *await screens.game_card(svc, game, user.id, lang))
        return
    if game["status"] != Status.REGISTRATION:
        await callback.answer()
        await respond(callback, t(lang, "join_closed", name=h(game["name"])), kb.back_to_menu(lang))
        return
    limit = min(game.get("max_participants") or HARD_PARTICIPANT_LIMIT, HARD_PARTICIPANT_LIMIT)
    if await repo.count_participants(game["_id"]) >= limit:
        await callback.answer(t(lang, "join_full", name=game["name"], max=limit), show_alert=True)
        return

    participant = await repo.add_participant(game["_id"], user.id, user.full_name)
    if participant is None:  # double tap
        await callback.answer(t(lang, "already_member"))
        return
    # The draw might have started between our check and the insert.
    fresh = await repo.get_game(game["_id"])
    if fresh is None or fresh["status"] != Status.REGISTRATION:
        await repo.delete_participant(game["_id"], user.id)
        await callback.answer()
        await respond(callback, t(lang, "join_closed", name=h(game["name"])), kb.back_to_menu(lang))
        return

    await callback.answer()
    if user.id != game["owner_id"]:
        await svc.notify_owner_joined(game, user.full_name)
    await respond(callback, t(lang, "joined", name=h(game["name"])))
    await start_fill(callback, state, svc, game, participant, lang)


# ------------------------------------------------------------------- profile


async def ask_field(
    target: Message | CallbackQuery,
    state: FSMContext,
    game: Doc,
    p: Doc,
    field: str,
    lang: str,
    mode: str,
) -> None:
    """mode "fill": walk through all missing fields; mode "single": edit one field."""
    await state.set_state(FIELD_STATES[field])
    await state.update_data(gid=str(game["_id"]), mode=mode)
    text = t(lang, FIELD_PROMPTS[field])
    if mode == "single" and p.get(field):
        text += t(lang, "profile_current", value=h(p[field]))
    markup = kb.profile_question(
        lang, game, field, tg_name=target.from_user.full_name, single=mode == "single"
    )
    await respond(target, text, markup, edit=False)


async def start_fill(
    target: Message | CallbackQuery, state: FSMContext, svc: Services, game: Doc, p: Doc, lang: str
) -> None:
    field = next_missing_field(p)
    if field is None:
        await state.clear()
        await finish_fill(target, svc, game, p, lang)
        return
    await ask_field(target, state, game, p, field, lang, "fill")


async def finish_fill(target: Message | CallbackQuery, svc: Services, game: Doc, p: Doc, lang: str) -> None:
    done = t(lang, "profile_done_drawn" if game["status"] == Status.DRAWN else "profile_done")
    text, markup = await screens.game_card(svc, game, target.from_user.id, lang)
    await respond(target, f"{done}\n\n{text}", markup, edit=False)


async def save_field(
    target: Message | CallbackQuery, state: FSMContext, svc: Services, lang: str, field: str, value: str
) -> None:
    data = await state.get_data()
    game = await svc.repo.get_game(data.get("gid"))
    if game is None:
        await state.clear()
        await respond(target, t(lang, "game_not_found"), kb.back_to_menu(lang), edit=False)
        return
    p = await svc.repo.update_profile_field(game["_id"], target.from_user.id, field, value)
    if p is None:
        await state.clear()
        await respond(target, t(lang, "not_member"), kb.back_to_menu(lang), edit=False)
        return

    if data.get("mode") == "single":
        await state.clear()
        text = t(lang, "saved") + "\n\n" + views.profile(game, p, lang)
        await respond(target, text, kb.profile_view(lang, game), edit=False)
        await svc.notify_santa_profile_updated(game, p)
        return

    next_field = next_missing_field(p)
    if next_field:
        await ask_field(target, state, game, p, next_field, lang, "fill")
        return
    await state.clear()
    await finish_fill(target, svc, game, p, lang)
    await svc.notify_santa_profile_updated(game, p)


async def _save_text(message: Message, state: FSMContext, svc: Services, lang: str, field: str) -> None:
    value = message.text.strip()
    if field == "name" and not 1 <= len(value) <= FIELD_LIMITS["name"]:
        await message.answer(t(lang, "err_profile_name"))
        return
    if not value or len(value) > FIELD_LIMITS[field]:
        await message.answer(t(lang, "err_too_long", max=FIELD_LIMITS[field]))
        return
    await save_field(message, state, svc, lang, field, value)


@router.message(ProfileForm.name, TEXT)
async def got_name(message: Message, state: FSMContext, svc: Services, lang: str) -> None:
    await _save_text(message, state, svc, lang, "name")


@router.message(ProfileForm.wishes, TEXT)
async def got_wishes(message: Message, state: FSMContext, svc: Services, lang: str) -> None:
    await _save_text(message, state, svc, lang, "wishes")


@router.message(ProfileForm.dislikes, TEXT)
async def got_dislikes(message: Message, state: FSMContext, svc: Services, lang: str) -> None:
    await _save_text(message, state, svc, lang, "dislikes")


@router.callback_query(ProfileForm.name, ProfileCb.filter(F.action == "usetg"))
async def use_telegram_name(callback: CallbackQuery, state: FSMContext, svc: Services, lang: str) -> None:
    await callback.answer()
    await save_field(callback, state, svc, lang, "name", callback.from_user.full_name[:64])


@router.callback_query(ProfileForm.dislikes, ProfileCb.filter(F.action == "skip"))
async def skip_dislikes(callback: CallbackQuery, state: FSMContext, svc: Services, lang: str) -> None:
    await callback.answer()
    await save_field(callback, state, svc, lang, "dislikes", "")


async def _load_my_game(
    callback: CallbackQuery, svc: Services, gid: str, lang: str
) -> tuple[Doc, Doc] | None:
    game = await svc.repo.get_game(gid)
    if game is None:
        await callback.answer(t(lang, "game_not_found"), show_alert=True)
        return None
    p = await svc.repo.get_participant(game["_id"], callback.from_user.id)
    if p is None:
        await callback.answer(t(lang, "not_member"), show_alert=True)
        return None
    return game, p


@router.callback_query(ProfileCb.filter(F.action == "show"))
async def show_profile(
    callback: CallbackQuery, callback_data: ProfileCb, state: FSMContext, svc: Services, lang: str
) -> None:
    await state.clear()
    loaded = await _load_my_game(callback, svc, callback_data.gid, lang)
    if not loaded:
        return
    game, p = loaded
    await callback.answer()
    await respond(callback, views.profile(game, p, lang), kb.profile_view(lang, game))


@router.callback_query(ProfileCb.filter(F.action.in_({"name", "wishes", "dislikes"})))
async def edit_profile_field(
    callback: CallbackQuery, callback_data: ProfileCb, state: FSMContext, svc: Services, lang: str
) -> None:
    loaded = await _load_my_game(callback, svc, callback_data.gid, lang)
    if not loaded:
        return
    game, p = loaded
    if game["status"] not in ACTIVE_STATUSES:
        await callback.answer(t(lang, "outdated_button"), show_alert=True)
        return
    await callback.answer()
    await ask_field(callback, state, game, p, callback_data.action, lang, "single")


@router.callback_query(ProfileCb.filter(F.action == "fill"))
async def fill_profile(
    callback: CallbackQuery, callback_data: ProfileCb, state: FSMContext, svc: Services, lang: str
) -> None:
    loaded = await _load_my_game(callback, svc, callback_data.gid, lang)
    if not loaded:
        return
    game, p = loaded
    if game["status"] not in ACTIVE_STATUSES:
        await callback.answer(t(lang, "outdated_button"), show_alert=True)
        return
    await callback.answer()
    await start_fill(callback, state, svc, game, p, lang)
