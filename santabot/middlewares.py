from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.enums import ChatType
from aiogram.types import Chat, TelegramObject, User

from .repo import Repo, detect_lang


class UserMiddleware(BaseMiddleware):
    """Registers/refreshes the user and injects ``lang`` into every handler."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user: User | None = data.get("event_from_user")
        chat: Chat | None = data.get("event_chat")
        if user and not user.is_bot and (chat is None or chat.type == ChatType.PRIVATE):
            repo: Repo = data["repo"]
            doc = await repo.upsert_user(user.id, user.first_name, user.username, user.language_code)
            data["lang"] = doc.get("lang", "en")
        else:
            data["lang"] = detect_lang(user.language_code if user else None)
        return await handler(event, data)
