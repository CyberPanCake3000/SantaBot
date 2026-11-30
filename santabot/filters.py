from aiogram import F, Router
from aiogram.enums import ChatType

# A typed answer that is not a command.
TEXT = F.text & ~F.text.startswith("/")


def private_router(name: str) -> Router:
    """A router that only reacts to private chats: the bot never talks in groups."""
    router = Router(name=name)
    router.message.filter(F.chat.type == ChatType.PRIVATE)
    router.callback_query.filter(F.message.chat.type == ChatType.PRIVATE)
    return router
