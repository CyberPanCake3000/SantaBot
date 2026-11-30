"""Commands and the main menu. Registered first so commands work from any state."""
from __future__ import annotations

from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import keyboards as kb
from .. import screens
from ..filters import private_router
from ..keyboards import LangCb, MenuCb
from ..parsing import extract_code
from ..repo import SUPPORTED_LANGS
from ..screens import respond
from ..services import Services
from ..texts import t
from . import create, join

router = private_router("menu")


@router.message(CommandStart(deep_link=True))
async def start_with_code(
    message: Message, command: CommandObject, state: FSMContext, svc: Services, lang: str
) -> None:
    await state.clear()
    code = extract_code(command.args or "")
    if code and await join.open_invitation(message, svc, code, lang):
        return
    await message.answer(t(lang, "err_code"))
    await respond(message, *await screens.main_menu(svc, message.from_user.id, lang))


@router.message(CommandStart())
async def start(message: Message, state: FSMContext, svc: Services, lang: str) -> None:
    await state.clear()
    await respond(message, *await screens.main_menu(svc, message.from_user.id, lang))


@router.message(Command("help"))
async def help_command(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await message.answer(t(lang, "help"), reply_markup=kb.back_to_menu(lang))


@router.message(Command("language"))
async def language_command(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(t("en", "choose_language"), reply_markup=kb.languages())


@router.message(Command("cancel"))
async def cancel_command(message: Message, state: FSMContext, svc: Services, lang: str) -> None:
    await state.clear()
    text, markup = await screens.main_menu(svc, message.from_user.id, lang)
    await message.answer(f"{t(lang, 'cancelled')}\n\n{text}", reply_markup=markup)


@router.message(Command("new"))
async def new_command(message: Message, state: FSMContext, svc: Services, lang: str) -> None:
    await state.clear()
    await create.start(message, state, svc, lang)


@router.message(Command("join"))
async def join_command(
    message: Message, command: CommandObject, state: FSMContext, svc: Services, lang: str
) -> None:
    await state.clear()
    code = extract_code(command.args) if command.args else None
    if code and await join.open_invitation(message, svc, code, lang):
        return
    if code:
        await message.answer(t(lang, "err_code"))
    await join.ask_code(message, state, lang)


@router.callback_query(MenuCb.filter())
async def menu_button(
    callback: CallbackQuery, callback_data: MenuCb, state: FSMContext, svc: Services, lang: str
) -> None:
    await state.clear()
    await callback.answer()
    action = callback_data.action
    if action == "new":
        await create.start(callback, state, svc, lang)
    elif action == "join":
        await join.ask_code(callback, state, lang)
    elif action == "lang":
        await respond(callback, t(lang, "choose_language"), kb.languages())
    elif action == "help":
        await respond(callback, t(lang, "help"), kb.back_to_menu(lang))
    else:
        await respond(callback, *await screens.main_menu(svc, callback.from_user.id, lang))


@router.callback_query(LangCb.filter())
async def language_chosen(callback: CallbackQuery, callback_data: LangCb, svc: Services) -> None:
    lang = callback_data.code
    if lang not in SUPPORTED_LANGS:
        await callback.answer()
        return
    await svc.repo.set_lang(callback.from_user.id, lang)
    await callback.answer(t(lang, "language_set"))
    await respond(callback, *await screens.main_menu(svc, callback.from_user.id, lang))
