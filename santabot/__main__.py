"""Entry point: ``python -m santabot``."""
from __future__ import annotations

import asyncio
import logging
import os
from contextlib import suppress

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.pymongo import PyMongoStorage
from aiogram.types import BotCommand, BotCommandScopeAllPrivateChats
from pymongo import AsyncMongoClient

from .config import load_config
from .handlers import build_router
from .middlewares import UserMiddleware
from .repo import Repo
from .scheduler import Scheduler
from .services import Services
from .texts import t

log = logging.getLogger("santabot")

COMMANDS = ("start", "new", "join", "language", "help", "cancel")


async def set_commands(bot: Bot) -> None:
    for lang in ("en", "ru"):
        await bot.set_my_commands(
            [BotCommand(command=c, description=t(lang, f"cmd_{c}")) for c in COMMANDS],
            scope=BotCommandScopeAllPrivateChats(),
            language_code=None if lang == "en" else lang,
        )


async def main() -> None:
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    config = load_config()

    client: AsyncMongoClient = AsyncMongoClient(config.mongo_uri, tz_aware=True)
    bot = Bot(
        config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML, link_preview_is_disabled=True),
    )
    scheduler_task: asyncio.Task | None = None
    try:
        repo = Repo(client, config.mongo_db)
        await repo.init_indexes()
        if stuck := await repo.reset_stuck_draws():
            log.warning("Reset %d interrupted draw(s); they will be retried", stuck)
        if purged := await repo.purge_finished_games():
            log.warning("Deleted %d game(s) whose disbanding was interrupted", purged)

        me = await bot.get_me()
        svc = Services(bot, repo, config, me.username)

        dp = Dispatcher(
            storage=PyMongoStorage(client, db_name=config.mongo_db, collection_name="fsm"),
            repo=repo,
            svc=svc,
            config=config,
        )
        dp.message.outer_middleware(UserMiddleware())
        dp.callback_query.outer_middleware(UserMiddleware())
        dp.include_router(build_router())

        await set_commands(bot)
        scheduler_task = asyncio.create_task(Scheduler(svc).run())
        log.info("Bot @%s started", me.username)
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        if scheduler_task is not None:
            scheduler_task.cancel()
            with suppress(asyncio.CancelledError):
                await scheduler_task
        await bot.session.close()
        await client.close()


def run() -> None:
    with suppress(KeyboardInterrupt):
        asyncio.run(main())


if __name__ == "__main__":
    run()
