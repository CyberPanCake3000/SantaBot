"""Organizer tools: settings, participants, exclusions, manual draw, deletion."""
from __future__ import annotations

from collections.abc import Callable
from datetime import date
from html import escape as h

from aiogram import F
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import keyboards as kb
from .. import screens, views
from ..config import HARD_PARTICIPANT_LIMIT
from ..dates import (
    TIMEZONE_CHOICES,
    format_date,
    format_datetime,
    local_to_utc,
    normalize_timezone,
    parse_date,
    parse_datetime,
    timezone_label,
    utc_to_local,
    utcnow,
)
from ..filters import TEXT, private_router
from ..keyboards import EditCb, ExclDelCb, GameCb, TzCb, UserCb
from ..parsing import format_budget, parse_budget
from ..repo import ACTIVE_STATUSES, Doc, Status, display_name
from ..screens import respond
from ..services import Services
from ..states import EditGame, Exclusion
from ..texts import t
from .create import example_date, example_datetime

router = private_router("admin")


async def _owned_game(callback: CallbackQuery, svc: Services, gid: str, lang: str) -> Doc | None:
    game = await svc.repo.get_game(gid)
    if game is None:
        await callback.answer(t(lang, "game_not_found"), show_alert=True)
        return None
    if game["owner_id"] != callback.from_user.id:
        await callback.answer(t(lang, "not_owner"), show_alert=True)
        return None
    return game


async def _show_admin(target: Message | CallbackQuery, svc: Services, game: Doc, lang: str, prefix: str = "") -> None:
    text, markup = await screens.admin(svc, game, lang)
    await respond(target, f"{prefix}\n\n{text}" if prefix else text, markup)


@router.callback_query(GameCb.filter(F.action == "admin"))
async def admin_panel(
    callback: CallbackQuery, callback_data: GameCb, state: FSMContext, svc: Services, lang: str
) -> None:
    await state.clear()
    game = await _owned_game(callback, svc, callback_data.gid, lang)
    if game is None:
        return
    await callback.answer()
    await _show_admin(callback, svc, game, lang)


# ------------------------------------------------------------------ settings


@router.callback_query(EditCb.filter())
async def edit_setting(
    callback: CallbackQuery, callback_data: EditCb, state: FSMContext, svc: Services, lang: str
) -> None:
    game = await _owned_game(callback, svc, callback_data.gid, lang)
    if game is None:
        return
    field = callback_data.field
    status = game["status"]
    if status not in ACTIVE_STATUSES or (field in ("draw", "max") and status != Status.REGISTRATION):
        await callback.answer(t(lang, "edit_locked_after_draw"), show_alert=True)
        return
    gid = game["_id"]

    # Instant toggles / resets.
    if field == "anon":
        game = await svc.repo.update_game(gid, {"anonymous_chat": not game.get("anonymous_chat", True)})
        await state.clear()
        await callback.answer(t(lang, "saved"))
        await _show_admin(callback, svc, game, lang)
        return
    if field in ("exchange_clear", "rules_clear"):
        key = "exchange_date" if field == "exchange_clear" else "rules"
        game = await svc.repo.update_game(gid, {key: None})
        await state.clear()
        await callback.answer(t(lang, "saved"))
        await _show_admin(callback, svc, game, lang)
        if field == "exchange_clear":
            await svc.notify_game_changed(game, lambda l: t(l, "info_exchange_none"))
        return
    if field == "tz":
        await state.set_state(EditGame.timezone)
        await state.update_data(gid=str(gid))
        await callback.answer()
        current = t(lang, "current_value", value=h(timezone_label(game["timezone"], lang)))
        await respond(
            callback,
            t(lang, "edit_tz_prompt", current=current),
            kb.timezones(lang, GameCb(action="admin", gid=str(gid))),
        )
        return

    current_values = {
        "name": lambda: h(game["name"]),
        "budget": lambda: views.budget(game, lang),
        "draw": lambda: views.draw_when(game, lang),
        "exchange": lambda: views.exchange_when(game, lang) or t(lang, "not_set"),
        "max": lambda: str(game.get("max_participants") or t(lang, "no_limit")),
        "rules": lambda: h(game.get("rules") or t(lang, "not_set")),
    }
    if field not in current_values:
        await callback.answer(t(lang, "outdated_button"))
        return
    current = t(lang, "current_value", value=current_values[field]())
    prompt = t(
        lang,
        f"edit_{field}_prompt",
        current=current,
        min=svc.config.min_participants,
        hard=HARD_PARTICIPANT_LIMIT,
    )
    await state.set_state(EditGame.value)
    await state.update_data(gid=str(gid), field=field)
    await callback.answer()
    await respond(callback, prompt, kb.edit_prompt(lang, game, field))


@router.message(EditGame.value, TEXT)
async def got_setting_value(message: Message, state: FSMContext, svc: Services, lang: str) -> None:
    data = await state.get_data()
    field = data.get("field")
    game = await svc.repo.get_game(data.get("gid"))
    if game is None or game["owner_id"] != message.from_user.id or game["status"] not in ACTIVE_STATUSES:
        await state.clear()
        await message.answer(t(lang, "game_not_found"), reply_markup=kb.back_to_menu(lang))
        return

    async def fail(text: str) -> None:
        await message.answer(text, reply_markup=kb.edit_prompt(lang, game, field))

    text = message.text.strip()
    tz = game["timezone"]
    now = utcnow()
    today = utc_to_local(now, tz).date()
    change: Callable[[str], str] | None = None

    if field == "name":
        if not 1 <= len(text) <= 64:
            return await fail(t(lang, "err_game_name"))
        updates: dict = {"name": text}

    elif field == "budget":
        parsed = parse_budget(text)
        if parsed is None:
            return await fail(t(lang, "err_budget"))
        # A budget typed without a currency keeps the game's current currency.
        amount, amount_max, currency = parsed.amount, parsed.amount_max, parsed.currency or game["currency"]
        updates = {"budget": amount, "budget_max": amount_max, "currency": currency}
        change = lambda l: t(  # noqa: E731
            l, "info_budget", budget=h(format_budget(amount, currency, l, amount_max))
        )

    elif field == "draw":
        if game["status"] != Status.REGISTRATION:
            await state.clear()
            return await message.answer(t(lang, "edit_locked_after_draw"))
        naive = parse_datetime(text, today, svc.config.default_draw_time)
        if naive is None:
            return await fail(t(lang, "err_date_format", example=example_datetime(tz)))
        draw_at = local_to_utc(naive, tz)
        if draw_at <= now:
            return await fail(t(lang, "err_draw_past"))
        if game.get("exchange_date") and naive.date() > date.fromisoformat(game["exchange_date"]):
            return await fail(t(lang, "err_draw_after_exchange", exchange=views.exchange_when(game, lang)))
        updates = {"draw_at": draw_at, "draw_error": None}
        change = lambda l: t(l, "info_draw", date=format_datetime(naive, l))  # noqa: E731

    elif field == "exchange":
        day = parse_date(text, today)
        if day is None:
            return await fail(t(lang, "err_date_format", example=example_date(tz)))
        if day < today:
            return await fail(t(lang, "err_exchange_past"))
        draw_local = utc_to_local(game["draw_at"], tz)
        if game["status"] == Status.REGISTRATION and day < draw_local.date():
            return await fail(t(lang, "err_exchange_before_draw", draw=format_datetime(draw_local, lang)))
        updates = {"exchange_date": day.isoformat()}
        change = lambda l: t(l, "info_exchange", date=format_date(day, l))  # noqa: E731

    elif field == "max":
        try:
            limit = int(text)
        except ValueError:
            limit = -1
        if limit != 0 and not svc.config.min_participants <= limit <= HARD_PARTICIPANT_LIMIT:
            return await fail(t(lang, "err_max", min=svc.config.min_participants, hard=HARD_PARTICIPANT_LIMIT))
        updates = {"max_participants": limit or None}

    elif field == "rules":
        if text == "-":
            updates = {"rules": None}
        elif len(text) > 1000:
            return await fail(t(lang, "err_too_long", max=1000))
        else:
            updates = {"rules": text}
            change = lambda l: t(l, "info_rules", rules=h(text))  # noqa: E731

    else:
        await state.clear()
        return await message.answer(t(lang, "outdated_button"))

    game = await svc.repo.update_game(game["_id"], updates)
    await state.clear()
    await _show_admin(message, svc, game, lang, prefix=t(lang, "saved"))
    if change is not None:
        await svc.notify_game_changed(game, change)


async def _apply_timezone(
    target: Message | CallbackQuery, state: FSMContext, svc: Services, game: Doc, tz: str, lang: str
) -> None:
    updates: dict = {"timezone": tz}
    if game["status"] == Status.REGISTRATION:
        # Keep the same wall-clock time of the draw in the new timezone.
        local = utc_to_local(game["draw_at"], game["timezone"]).replace(tzinfo=None)
        new_draw_at = local_to_utc(local, tz)
        if new_draw_at > utcnow():
            updates["draw_at"] = new_draw_at
    game = await svc.repo.update_game(game["_id"], updates)
    await state.clear()
    await _show_admin(target, svc, game, lang, prefix=t(lang, "saved"))


@router.callback_query(EditGame.timezone, TzCb.filter())
async def got_timezone_button(
    callback: CallbackQuery, callback_data: TzCb, state: FSMContext, svc: Services, lang: str
) -> None:
    game = await _owned_game(callback, svc, (await state.get_data()).get("gid"), lang)
    if game is None:
        return
    await callback.answer()
    if callback_data.idx == -1:
        await state.set_state(EditGame.timezone_custom)
        await respond(callback, t(lang, "tz_custom_prompt"), kb.back_to_admin(lang, game))
        return
    if not 0 <= callback_data.idx < len(TIMEZONE_CHOICES):
        return
    await _apply_timezone(callback, state, svc, game, TIMEZONE_CHOICES[callback_data.idx], lang)


@router.message(EditGame.timezone_custom, TEXT)
async def got_timezone_text(message: Message, state: FSMContext, svc: Services, lang: str) -> None:
    game = await svc.repo.get_game((await state.get_data()).get("gid"))
    if game is None or game["owner_id"] != message.from_user.id:
        await state.clear()
        await message.answer(t(lang, "game_not_found"), reply_markup=kb.back_to_menu(lang))
        return
    tz = normalize_timezone(message.text)
    if tz is None:
        await message.answer(t(lang, "err_timezone"), reply_markup=kb.back_to_admin(lang, game))
        return
    await _apply_timezone(message, state, svc, game, tz, lang)


# -------------------------------------------------------------- participants


@router.callback_query(GameCb.filter(F.action == "people"))
async def people(callback: CallbackQuery, callback_data: GameCb, svc: Services, lang: str) -> None:
    game = await _owned_game(callback, svc, callback_data.gid, lang)
    if game is None:
        return
    await callback.answer()
    await respond(callback, *await screens.people(svc, game, lang))


@router.callback_query(UserCb.filter(F.action == "kick"))
async def kick(callback: CallbackQuery, callback_data: UserCb, svc: Services, lang: str) -> None:
    game = await _owned_game(callback, svc, callback_data.gid, lang)
    if game is None:
        return
    p = await svc.repo.get_participant(game["_id"], callback_data.uid)
    if p is None or game["status"] not in ACTIVE_STATUSES or p["user_id"] == game["owner_id"]:
        await callback.answer(t(lang, "outdated_button"))
        return
    await callback.answer()
    text = t(lang, "kick_confirm", name=h(display_name(p)))
    if game["status"] == Status.DRAWN:
        text += t(lang, "kick_confirm_drawn")
    gid = callback_data.gid
    await respond(
        callback,
        text,
        kb.confirm(
            lang,
            "btn_kick_confirm",
            UserCb(action="kick_ok", gid=gid, uid=callback_data.uid),
            GameCb(action="people", gid=gid),
        ),
    )


@router.callback_query(UserCb.filter(F.action == "kick_ok"))
async def kick_confirmed(callback: CallbackQuery, callback_data: UserCb, svc: Services, lang: str) -> None:
    game = await _owned_game(callback, svc, callback_data.gid, lang)
    if game is None:
        return
    p = await svc.repo.get_participant(game["_id"], callback_data.uid)
    if p is None or game["status"] not in ACTIVE_STATUSES or p["user_id"] == game["owner_id"]:
        await callback.answer(t(lang, "outdated_button"))
    else:
        await svc.remove_participant(game, p["user_id"], reason="kicked")
        await callback.answer(t(lang, "kicked_done", name=display_name(p)))
    await respond(callback, *await screens.people(svc, game, lang))


# ---------------------------------------------------------------- exclusions


async def _owned_registration_game(callback: CallbackQuery, svc: Services, gid: str, lang: str) -> Doc | None:
    game = await _owned_game(callback, svc, gid, lang)
    if game is not None and game["status"] != Status.REGISTRATION:
        await callback.answer(t(lang, "excl_locked"), show_alert=True)
        return None
    return game


@router.callback_query(GameCb.filter(F.action == "excl"))
async def exclusions(
    callback: CallbackQuery, callback_data: GameCb, state: FSMContext, svc: Services, lang: str
) -> None:
    await state.clear()
    game = await _owned_registration_game(callback, svc, callback_data.gid, lang)
    if game is None:
        return
    await callback.answer()
    await respond(callback, *await screens.exclusions(svc, game, lang))


@router.callback_query(GameCb.filter(F.action == "excl_add"))
async def exclusion_add(callback: CallbackQuery, callback_data: GameCb, svc: Services, lang: str) -> None:
    game = await _owned_registration_game(callback, svc, callback_data.gid, lang)
    if game is None:
        return
    participants = await svc.repo.list_participants(game["_id"])
    if len(participants) < 2:
        await callback.answer(t(lang, "excl_need_people"), show_alert=True)
        return
    await callback.answer()
    await respond(callback, t(lang, "excl_pick_first"), kb.pick_participant(lang, game, participants, "ex1"))


@router.callback_query(UserCb.filter(F.action == "ex1"))
async def exclusion_first(
    callback: CallbackQuery, callback_data: UserCb, state: FSMContext, svc: Services, lang: str
) -> None:
    game = await _owned_registration_game(callback, svc, callback_data.gid, lang)
    if game is None:
        return
    first = await svc.repo.get_participant(game["_id"], callback_data.uid)
    if first is None:
        await callback.answer(t(lang, "outdated_button"))
        return
    await state.set_state(Exclusion.second)
    await state.update_data(gid=callback_data.gid, first=callback_data.uid)
    participants = await svc.repo.list_participants(game["_id"])
    await callback.answer()
    await respond(
        callback,
        t(lang, "excl_pick_second", name=h(display_name(first))),
        kb.pick_participant(lang, game, participants, "ex2", skip_uid=callback_data.uid),
    )


@router.callback_query(Exclusion.second, UserCb.filter(F.action == "ex2"))
async def exclusion_second(
    callback: CallbackQuery, callback_data: UserCb, state: FSMContext, svc: Services, lang: str
) -> None:
    data = await state.get_data()
    await state.clear()
    game = await _owned_registration_game(callback, svc, callback_data.gid, lang)
    if game is None:
        return
    first, second = data.get("first"), callback_data.uid
    valid = (
        data.get("gid") == callback_data.gid
        and first != second
        and await svc.repo.get_participant(game["_id"], first)
        and await svc.repo.get_participant(game["_id"], second)
    )
    if not valid:
        await callback.answer(t(lang, "outdated_button"))
    else:
        added = await svc.repo.add_exclusion(game["_id"], first, second)
        await callback.answer(t(lang, "excl_added" if added else "excl_exists"))
        game = await svc.repo.get_game(game["_id"])
    await respond(callback, *await screens.exclusions(svc, game, lang))


@router.callback_query(ExclDelCb.filter())
async def exclusion_delete(callback: CallbackQuery, callback_data: ExclDelCb, svc: Services, lang: str) -> None:
    game = await _owned_registration_game(callback, svc, callback_data.gid, lang)
    if game is None:
        return
    pairs = list(game.get("exclusions", []))
    if 0 <= callback_data.idx < len(pairs):
        pairs.pop(callback_data.idx)
        await svc.repo.set_exclusions(game["_id"], pairs)
        game["exclusions"] = pairs
        await callback.answer(t(lang, "excl_removed"))
    else:
        await callback.answer(t(lang, "outdated_button"))
    await respond(callback, *await screens.exclusions(svc, game, lang))


# ---------------------------------------------------------------------- draw


@router.callback_query(GameCb.filter(F.action == "draw"))
async def draw(callback: CallbackQuery, callback_data: GameCb, svc: Services, lang: str) -> None:
    game = await _owned_game(callback, svc, callback_data.gid, lang)
    if game is None:
        return
    if game["status"] != Status.REGISTRATION:
        await callback.answer(t(lang, "draw_already"), show_alert=True)
        return
    count = await svc.repo.count_participants(game["_id"])
    if count < svc.config.min_participants:
        await callback.answer(
            t(lang, "admin_draw_error_not_enough", min=svc.config.min_participants).replace("⚠️ ", ""),
            show_alert=True,
        )
        return
    await callback.answer()
    gid = callback_data.gid
    await respond(
        callback,
        t(lang, "draw_confirm", count=count),
        kb.confirm(lang, "btn_draw_confirm", GameCb(action="draw_ok", gid=gid), GameCb(action="admin", gid=gid)),
    )


@router.callback_query(GameCb.filter(F.action == "draw_ok"))
async def draw_confirmed(callback: CallbackQuery, callback_data: GameCb, svc: Services, lang: str) -> None:
    game = await _owned_game(callback, svc, callback_data.gid, lang)
    if game is None:
        return
    await callback.answer()
    result, count = await svc.run_draw(game["_id"], manual=True)
    game = await svc.repo.get_game(game["_id"]) or game
    if result == "ok":
        await respond(callback, t(lang, "owner_draw_done", game=h(game["name"]), count=count), kb.open_game(lang, game))
    elif result == "already":
        await respond(callback, t(lang, "draw_already"), kb.back_to_admin(lang, game))
    else:
        text = t(lang, f"draw_failed_{result}", game=h(game["name"]), count=count, min=svc.config.min_participants)
        await respond(callback, text, kb.back_to_admin(lang, game))


# -------------------------------------------------------------------- delete


@router.callback_query(GameCb.filter(F.action == "delete"))
async def delete(callback: CallbackQuery, callback_data: GameCb, svc: Services, lang: str) -> None:
    game = await _owned_game(callback, svc, callback_data.gid, lang)
    if game is None:
        return
    await callback.answer()
    gid = callback_data.gid
    await respond(
        callback,
        t(lang, "delete_confirm", name=h(game["name"])),
        kb.confirm(lang, "btn_delete_confirm", GameCb(action="delete_ok", gid=gid), GameCb(action="admin", gid=gid)),
    )


@router.callback_query(GameCb.filter(F.action == "delete_ok"))
async def delete_confirmed(callback: CallbackQuery, callback_data: GameCb, svc: Services, lang: str) -> None:
    game = await _owned_game(callback, svc, callback_data.gid, lang)
    if game is None:
        return
    await callback.answer()
    await svc.delete_game(game)
    text, markup = await screens.main_menu(svc, callback.from_user.id, lang)
    await respond(callback, f"{t(lang, 'game_deleted_owner', name=h(game['name']))}\n\n{text}", markup)
