"""Game creation wizard: name -> budget -> timezone -> draw date -> exchange date -> role."""
from __future__ import annotations

from datetime import datetime, timedelta
from html import escape as h

from aiogram import F
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import keyboards as kb
from .. import screens, views
from ..dates import (
    TIMEZONE_CHOICES,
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
from ..keyboards import CurCb, TzCb, WizCb
from ..parsing import CURRENCY_CHOICES, format_amount, normalize_currency, parse_budget
from ..repo import Doc, Status
from ..screens import respond
from ..services import Services
from ..states import CreateGame
from ..texts import t
from . import join

router = private_router("create")


def example_datetime(tz: str) -> str:
    return (utc_to_local(utcnow(), tz) + timedelta(days=7)).strftime("%d.%m.%Y 18:00")


def example_date(tz: str) -> str:
    return (utc_to_local(utcnow(), tz) + timedelta(days=14)).strftime("%d.%m.%Y")


def draft_game(data: dict) -> Doc:
    tz = data["timezone"]
    return {
        "name": data["name"],
        "budget": data["budget"],
        "budget_max": data.get("budget_max"),
        "currency": data["currency"],
        "timezone": tz,
        "draw_at": local_to_utc(datetime.fromisoformat(data["draw_local"]), tz),
        "exchange_date": data.get("exchange_date"),
        "max_participants": None,
        "anonymous_chat": True,
        "rules": None,
        "status": Status.REGISTRATION,
    }


async def start(target: Message | CallbackQuery, state: FSMContext, svc: Services, lang: str) -> None:
    count = await svc.repo.count_unfinished_owned(target.from_user.id)
    if count >= svc.config.max_games_per_user:
        await respond(target, t(lang, "create_limit", count=count), kb.back_to_menu(lang))
        return
    await state.clear()
    await state.set_state(CreateGame.name)
    await respond(target, t(lang, "create_name"), kb.wizard_cancel(lang))


@router.callback_query(WizCb.filter(F.action == "cancel"))
async def wizard_cancel(callback: CallbackQuery, state: FSMContext, svc: Services, lang: str) -> None:
    await state.clear()
    await callback.answer(t(lang, "cancelled"))
    await respond(callback, *await screens.main_menu(svc, callback.from_user.id, lang))


@router.message(CreateGame.name, TEXT)
async def got_name(message: Message, state: FSMContext, lang: str) -> None:
    name = message.text.strip()
    if not 1 <= len(name) <= 64:
        await message.answer(t(lang, "err_game_name"), reply_markup=kb.wizard_cancel(lang))
        return
    await state.update_data(name=name)
    await state.set_state(CreateGame.budget)
    await message.answer(t(lang, "create_budget"), reply_markup=kb.wizard_cancel(lang))


@router.message(CreateGame.budget, TEXT)
async def got_budget(message: Message, state: FSMContext, lang: str) -> None:
    parsed = parse_budget(message.text)
    if parsed is None:
        await message.answer(t(lang, "err_budget"), reply_markup=kb.wizard_cancel(lang))
        return
    await state.update_data(budget=parsed.amount, budget_max=parsed.amount_max)
    if parsed.currency is None:
        await state.set_state(CreateGame.currency)
        amount = format_amount(parsed.amount, lang, parsed.amount_max)
        await message.answer(t(lang, "create_currency", amount=amount), reply_markup=kb.currencies(lang))
        return
    await state.update_data(currency=parsed.currency)
    await ask_timezone(message, state, lang)


@router.callback_query(CreateGame.currency, CurCb.filter())
async def got_currency_button(
    callback: CallbackQuery, callback_data: CurCb, state: FSMContext, lang: str
) -> None:
    await callback.answer()
    if callback_data.code == "other":
        await state.set_state(CreateGame.currency_custom)
        await respond(callback, t(lang, "create_currency_custom"), kb.wizard_cancel(lang))
        return
    try:
        currency = CURRENCY_CHOICES[int(callback_data.code)]
    except (ValueError, IndexError):
        return
    await state.update_data(currency=currency)
    await ask_timezone(callback, state, lang)


@router.message(CreateGame.currency_custom, TEXT)
async def got_currency_text(message: Message, state: FSMContext, lang: str) -> None:
    currency = normalize_currency(message.text)
    if currency is None:
        await message.answer(t(lang, "err_currency"), reply_markup=kb.wizard_cancel(lang))
        return
    await state.update_data(currency=currency)
    await ask_timezone(message, state, lang)


async def ask_timezone(target: Message | CallbackQuery, state: FSMContext, lang: str) -> None:
    await state.set_state(CreateGame.timezone)
    await respond(target, t(lang, "create_timezone"), kb.timezones(lang, WizCb(action="cancel")))


@router.callback_query(CreateGame.timezone, TzCb.filter())
async def got_timezone_button(
    callback: CallbackQuery, callback_data: TzCb, state: FSMContext, svc: Services, lang: str
) -> None:
    await callback.answer()
    if callback_data.idx == -1:
        await state.set_state(CreateGame.timezone_custom)
        await respond(callback, t(lang, "tz_custom_prompt"), kb.wizard_cancel(lang))
        return
    if not 0 <= callback_data.idx < len(TIMEZONE_CHOICES):
        return
    await ask_draw(callback, state, svc, lang, TIMEZONE_CHOICES[callback_data.idx])


@router.message(CreateGame.timezone_custom, TEXT)
async def got_timezone_text(message: Message, state: FSMContext, svc: Services, lang: str) -> None:
    tz = normalize_timezone(message.text)
    if tz is None:
        await message.answer(t(lang, "err_timezone"), reply_markup=kb.wizard_cancel(lang))
        return
    await ask_draw(message, state, svc, lang, tz)


async def ask_draw(
    target: Message | CallbackQuery, state: FSMContext, svc: Services, lang: str, tz: str
) -> None:
    await state.update_data(timezone=tz)
    await state.set_state(CreateGame.draw)
    text = t(
        lang,
        "create_draw",
        default_time=svc.config.default_draw_time.strftime("%H:%M"),
        now=format_datetime(utc_to_local(utcnow(), tz), lang),
    )
    await respond(target, text, kb.wizard_cancel(lang))


@router.message(CreateGame.draw, TEXT)
async def got_draw(message: Message, state: FSMContext, svc: Services, lang: str) -> None:
    tz = (await state.get_data())["timezone"]
    now = utcnow()
    naive = parse_datetime(message.text, utc_to_local(now, tz).date(), svc.config.default_draw_time)
    if naive is None:
        await message.answer(
            t(lang, "err_date_format", example=example_datetime(tz)), reply_markup=kb.wizard_cancel(lang)
        )
        return
    if local_to_utc(naive, tz) <= now:
        await message.answer(t(lang, "err_draw_past"), reply_markup=kb.wizard_cancel(lang))
        return
    await state.update_data(draw_local=naive.isoformat())
    await state.set_state(CreateGame.exchange)
    await message.answer(t(lang, "create_exchange"), reply_markup=kb.skip_exchange(lang))


@router.message(CreateGame.exchange, TEXT)
async def got_exchange(message: Message, state: FSMContext, lang: str) -> None:
    data = await state.get_data()
    tz = data["timezone"]
    draw_local = datetime.fromisoformat(data["draw_local"])
    day = parse_date(message.text, utc_to_local(utcnow(), tz).date())
    if day is None:
        await message.answer(
            t(lang, "err_date_format", example=example_date(tz)), reply_markup=kb.skip_exchange(lang)
        )
        return
    if day < draw_local.date():
        await message.answer(
            t(lang, "err_exchange_before_draw", draw=format_datetime(draw_local, lang)),
            reply_markup=kb.skip_exchange(lang),
        )
        return
    await state.update_data(exchange_date=day.isoformat())
    await ask_participate(message, state, lang)


@router.callback_query(CreateGame.exchange, WizCb.filter(F.action == "skip_exchange"))
async def skip_exchange(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    await callback.answer()
    await state.update_data(exchange_date=None)
    await ask_participate(callback, state, lang)


async def ask_participate(target: Message | CallbackQuery, state: FSMContext, lang: str) -> None:
    await state.set_state(CreateGame.participate)
    await respond(target, t(lang, "create_participate"), kb.participate(lang))


@router.callback_query(CreateGame.participate, WizCb.filter(F.action.in_({"part_yes", "part_no"})))
async def got_participate(
    callback: CallbackQuery, callback_data: WizCb, state: FSMContext, lang: str
) -> None:
    await callback.answer()
    participate = callback_data.action == "part_yes"
    await state.update_data(participate=participate)
    await state.set_state(CreateGame.confirm)
    draft = draft_game(await state.get_data())
    summary = "\n".join(
        [
            t(lang, "game_title", name=h(draft["name"])),
            views.game_info(draft, lang),
            t(lang, "info_timezone", tz=h(timezone_label(draft["timezone"], lang))),
        ]
    )
    role = t(lang, "role_participant" if participate else "role_organizer")
    await respond(callback, t(lang, "create_confirm", summary=summary, role=role), kb.confirm_create(lang))


@router.callback_query(CreateGame.confirm, WizCb.filter(F.action == "create"))
async def create_game(callback: CallbackQuery, state: FSMContext, svc: Services, lang: str) -> None:
    data = await state.get_data()
    user = callback.from_user
    draft = draft_game(data)
    if draft["draw_at"] <= utcnow():
        # The organizer was too slow and the draw moment has already passed.
        await callback.answer(t(lang, "err_draw_past"), show_alert=True)
        await ask_draw(callback, state, svc, lang, draft["timezone"])
        return
    count = await svc.repo.count_unfinished_owned(user.id)
    if count >= svc.config.max_games_per_user:
        await state.clear()
        await callback.answer()
        await respond(callback, t(lang, "create_limit", count=count), kb.back_to_menu(lang))
        return

    await callback.answer()
    await state.clear()
    game = await svc.repo.create_game({**draft, "owner_id": user.id})
    await respond(callback, t(lang, "game_created", name=h(game["name"]), code=game["code"]))
    await respond(callback, *await screens.invite_message(svc, game, lang), edit=False)

    if data.get("participate"):
        participant = await svc.repo.add_participant(game["_id"], user.id, user.full_name)
        if participant:
            await join.start_fill(callback, state, svc, game, participant, lang)
            return
    await respond(callback, *await screens.game_card(svc, game, user.id, lang), edit=False)
