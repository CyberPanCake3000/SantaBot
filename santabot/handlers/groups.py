"""Bot membership updates: leave groups immediately, track users who block the bot."""
from __future__ import annotations

import logging
from contextlib import suppress

from aiogram import Bot, F, Router
from aiogram.enums import ChatMemberStatus, ChatType
from aiogram.exceptions import TelegramAPIError
from aiogram.types import ChatMemberUpdated, Message

from ..services import Services

log = logging.getLogger(__name__)

router = Router(name="groups")

GROUP_TYPES = {ChatType.GROUP, ChatType.SUPERGROUP, ChatType.CHANNEL}
PRESENT_STATUSES = {ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.RESTRICTED}


async def _leave(bot: Bot, chat_id: int) -> None:
    log.info("Leaving non-private chat %s", chat_id)
    with suppress(TelegramAPIError):
        await bot.leave_chat(chat_id)


@router.my_chat_member(F.chat.type.in_(GROUP_TYPES))
async def added_to_group(event: ChatMemberUpdated, bot: Bot) -> None:
    """Someone added the bot to a group or channel: leave silently, it works only in DMs."""
    if event.new_chat_member.status in PRESENT_STATUSES:
        await _leave(bot, event.chat.id)


@router.message(F.chat.type.in_(GROUP_TYPES))
async def group_message(message: Message, bot: Bot) -> None:
    await _leave(bot, message.chat.id)


@router.my_chat_member(F.chat.type == ChatType.PRIVATE)
async def private_status_changed(event: ChatMemberUpdated, svc: Services) -> None:
    status = event.new_chat_member.status
    if status == ChatMemberStatus.KICKED:
        await svc.handle_user_blocked(event.chat.id)
    elif status == ChatMemberStatus.MEMBER:
        await svc.repo.set_blocked(event.chat.id, False)
