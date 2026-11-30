"""Catch-all handlers. Registered last."""
from __future__ import annotations

from aiogram import F
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import screens
from ..filters import private_router
from ..parsing import extract_code
from ..screens import respond
from ..services import Services
from ..states import TEXT_INPUT_STATES
from ..texts import t
from . import join

router = private_router("fallback")


@router.message(StateFilter(*TEXT_INPUT_STATES))
async def not_text_in_text_state(message: Message, lang: str) -> None:
    await message.answer(t(lang, "only_text"))


@router.message(~StateFilter(None))
async def message_in_button_state(message: Message, lang: str) -> None:
    await message.answer(t(lang, "use_buttons"))


@router.message(F.text & ~F.text.startswith("/"))
async def any_text(message: Message, svc: Services, lang: str) -> None:
    # Someone pasted an invite code or link without using /join.
    code = extract_code(message.text)
    if code and await join.open_invitation(message, svc, code, lang):
        return
    text, markup = await screens.main_menu(svc, message.from_user.id, lang)
    await message.answer(f"{t(lang, 'unknown_input')}\n\n{text}", reply_markup=markup)


@router.message()
async def anything_else(message: Message, state: FSMContext, svc: Services, lang: str) -> None:
    text, markup = await screens.main_menu(svc, message.from_user.id, lang)
    await respond(message, f"{t(lang, 'unknown_input')}\n\n{text}", markup)


@router.callback_query()
async def stale_button(callback: CallbackQuery, lang: str) -> None:
    await callback.answer(t(lang, "outdated_button"))
