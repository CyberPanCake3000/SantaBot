"""End-to-end scenario: real Dispatcher + real MongoDB, fake Telegram API.

Requires a MongoDB at $TEST_MONGO_URI (default mongodb://localhost:27018); skipped otherwise.
"""
from __future__ import annotations

import itertools
import os
import time as _time
import uuid
from collections.abc import AsyncGenerator
from datetime import datetime, time, timedelta, timezone
from typing import Any

import pytest
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.base import BaseSession
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramForbiddenError
from aiogram.fsm.storage.pymongo import PyMongoStorage
from aiogram.types import Chat, Message, MessageId, Update, User
from pymongo import AsyncMongoClient

from santabot.config import Config
from santabot.dates import local_to_utc, utc_to_local
from santabot.draw import is_valid_assignment
from santabot.handlers import build_router
from santabot.keyboards import AnonCb, CurCb, EditCb, GameCb, ProfileCb, TzCb, UserCb, WizCb
from santabot.middlewares import UserMiddleware
from santabot.parsing import parse_budget
from santabot.repo import Repo, Status
from santabot.scheduler import Scheduler
from santabot.services import Services

MONGO_URI = os.getenv("TEST_MONGO_URI", "mongodb://localhost:27018")
TZ = "Europe/Moscow"
BOT_USER = {"id": 42, "is_bot": True, "first_name": "Santa", "username": "santa_test_bot"}

OWNER, ANNA, BOB, CARL, LATE = 1001, 2001, 2002, 2003, 2004
NBSP = "\u00a0"  # thousands separator in Russian amounts

# Module-level routers can only be attached once, so the tree is built once and
# re-attached to a fresh Dispatcher in every test.
ROOT_ROUTER = build_router()


class FakeSession(BaseSession):
    def __init__(self) -> None:
        super().__init__()
        self.calls: list[Any] = []
        self.blocked: set[int] = set()
        self._ids = itertools.count(5000)

    async def close(self) -> None:
        pass

    async def stream_content(self, *args: Any, **kwargs: Any):  # pragma: no cover
        yield b""

    async def make_request(self, bot: Bot, method: Any, timeout: int | None = None) -> Any:
        self.calls.append(method)
        name = type(method).__name__
        chat_id = getattr(method, "chat_id", None)
        if chat_id in self.blocked and name in ("SendMessage", "CopyMessage"):
            raise TelegramForbiddenError(method=method, message="Forbidden: bot was blocked by the user")
        if name == "GetMe":
            return User(**BOT_USER)
        if name == "SendMessage":
            return Message(
                message_id=next(self._ids),
                date=datetime.now(timezone.utc),
                chat=Chat(id=chat_id, type="private"),
                text=method.text,
            )
        if name == "CopyMessage":
            return MessageId(message_id=next(self._ids))
        return True

    # helpers ---------------------------------------------------------------
    def texts(self, chat_id: int) -> list[str]:
        return [
            c.text
            for c in self.calls
            if type(c).__name__ in ("SendMessage", "EditMessageText") and c.chat_id == chat_id
        ]

    def last(self, chat_id: int) -> str:
        texts = self.texts(chat_id)
        return texts[-1] if texts else ""

    def methods(self, name: str) -> list[Any]:
        return [c for c in self.calls if type(c).__name__ == name]

    def reset(self) -> None:
        self.calls.clear()


class Harness:
    def __init__(self, bot: Bot, dp: Dispatcher, session: FakeSession, repo: Repo, svc: Services) -> None:
        self.bot, self.dp, self.session, self.repo, self.svc = bot, dp, session, repo, svc
        self._ids = itertools.count(1)

    def _user(self, uid: int, lang: str) -> dict:
        return {"id": uid, "is_bot": False, "first_name": f"User{uid}", "language_code": lang}

    async def feed(self, payload: dict) -> None:
        payload["update_id"] = next(self._ids)
        update = Update.model_validate(payload, context={"bot": self.bot})
        await self.dp.feed_update(self.bot, update)

    async def text(self, uid: int, text: str, lang: str = "ru") -> None:
        message: dict = {
            "message_id": next(self._ids),
            "date": int(_time.time()),
            "chat": {"id": uid, "type": "private"},
            "from": self._user(uid, lang),
            "text": text,
        }
        if text.startswith("/"):
            message["entities"] = [{"type": "bot_command", "offset": 0, "length": len(text.split()[0])}]
        await self.feed({"message": message})

    async def click(self, uid: int, data: Any, lang: str = "ru") -> None:
        await self.feed(
            {
                "callback_query": {
                    "id": str(next(self._ids)),
                    "from": self._user(uid, lang),
                    "chat_instance": "ci",
                    "data": data.pack() if hasattr(data, "pack") else data,
                    "message": {
                        "message_id": next(self._ids),
                        "date": int(_time.time()),
                        "chat": {"id": uid, "type": "private"},
                        "from": BOT_USER,
                        "text": "previous screen",
                    },
                }
            }
        )

    async def chat_member(self, chat: dict, uid: int, old: str, new: str) -> None:
        new_member: dict = {"status": new, "user": BOT_USER}
        if new == "kicked":
            new_member["until_date"] = 0
        await self.feed(
            {
                "my_chat_member": {
                    "chat": chat,
                    "from": self._user(uid, "ru"),
                    "date": int(_time.time()),
                    "old_chat_member": {"status": old, "user": BOT_USER},
                    "new_chat_member": new_member,
                }
            }
        )


@pytest.fixture
async def h() -> AsyncGenerator[Harness, None]:
    client: AsyncMongoClient = AsyncMongoClient(MONGO_URI, tz_aware=True, serverSelectionTimeoutMS=1500)
    try:
        await client.admin.command("ping")
    except Exception:
        await client.close()
        pytest.skip(f"MongoDB is not available at {MONGO_URI}")
    db_name = f"santabot_test_{uuid.uuid4().hex[:8]}"
    config = Config(
        bot_token="42:TEST",
        mongo_uri=MONGO_URI,
        mongo_db=db_name,
        default_timezone=TZ,
        notify_hour=11,
        default_draw_time=time(12, 0),
        min_participants=3,
        max_games_per_user=10,
        game_ttl_days=30,
        scheduler_interval=60,
    )
    repo = Repo(client, db_name)
    await repo.init_indexes()
    session = FakeSession()
    bot = Bot(config.bot_token, session=session, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    svc = Services(bot, repo, config, BOT_USER["username"])
    dp = Dispatcher(storage=PyMongoStorage(client, db_name=db_name), repo=repo, svc=svc, config=config)
    dp.message.outer_middleware(UserMiddleware())
    dp.callback_query.outer_middleware(UserMiddleware())
    dp.include_router(ROOT_ROUTER)
    import santabot.services as services_module

    services_module.SEND_DELAY = 0
    try:
        yield Harness(bot, dp, session, repo, svc)
    finally:
        ROOT_ROUTER._parent_router = None
        await client.drop_database(db_name)
        await client.close()


def local_at(day_offset: int, hour: int, minute: int = 0) -> datetime:
    """A UTC moment at the given local (Moscow) wall-clock time, N days from today."""
    today = utc_to_local(datetime.now(timezone.utc), TZ).date()
    naive = datetime.combine(today + timedelta(days=day_offset), time(hour, minute))
    return local_to_utc(naive, TZ)


async def create_game(h: Harness, budget: str = "3000") -> dict:
    today = utc_to_local(datetime.now(timezone.utc), TZ).date()
    expected_budget = parse_budget(budget)
    draw_day = today + timedelta(days=2)
    exchange_day = today + timedelta(days=10)
    await h.text(OWNER, "/start")
    await h.text(OWNER, "/new")
    await h.text(OWNER, "Офис <2026>")
    await h.text(OWNER, budget)
    if expected_budget.currency is None:
        assert "валюте" in h.session.last(OWNER)
        await h.click(OWNER, CurCb(code="0"))  # ₽
    await h.click(OWNER, TzCb(idx=1))  # Europe/Moscow
    await h.text(OWNER, "31.02.2030")
    assert "Не понял дату" in h.session.last(OWNER)
    await h.text(OWNER, draw_day.strftime("%d.%m.%Y 12:00"))
    await h.text(OWNER, (draw_day - timedelta(days=1)).strftime("%d.%m.%Y"))
    assert "не может быть раньше" in h.session.last(OWNER)
    await h.text(OWNER, exchange_day.strftime("%d.%m.%Y"))
    await h.click(OWNER, WizCb(action="part_yes"))
    assert "Проверьте настройки" in h.session.last(OWNER)
    await h.click(OWNER, WizCb(action="create"))
    games = await h.repo.games_of_user(OWNER)
    assert len(games) == 1
    game = games[0]
    assert game["name"] == "Офис <2026>"
    assert game["budget"] == expected_budget.amount
    assert game["budget_max"] == expected_budget.amount_max
    assert game["currency"] == (expected_budget.currency or "₽")
    assert game["exchange_date"] == exchange_day.isoformat()
    texts = h.session.texts(OWNER)
    assert any("Офис &lt;2026&gt;" in t and game["code"] in t for t in texts), "invite message with escaped name"
    # Owner fills in the profile.
    assert "Как представить вас" in h.session.last(OWNER)
    await h.click(OWNER, ProfileCb(action="usetg", gid=str(game["_id"])))
    await h.text(OWNER, "Книгу")
    await h.click(OWNER, ProfileCb(action="skip", gid=str(game["_id"])))
    assert "Анкета сохранена" in h.session.last(OWNER)
    return game


async def join(h: Harness, uid: int, game: dict, *, lang: str, fill: bool = True) -> None:
    await h.text(uid, f"/start {game['code']}", lang=lang)
    await h.click(uid, GameCb(action="join", gid=str(game["_id"])), lang=lang)
    await h.text(uid, f"Name{uid}", lang=lang)
    if fill:
        await h.text(uid, "Socks & <b>tea</b>", lang=lang)
        await h.text(uid, "Nothing loud", lang=lang)


async def test_full_game(h: Harness) -> None:
    game = await create_game(h)
    gid = str(game["_id"])

    await join(h, ANNA, game, lang="en")
    assert "You're invited" in h.session.texts(ANNA)[0]
    assert "Profile saved" in h.session.last(ANNA)
    assert any("User2001 присоединяется" in t for t in h.session.texts(OWNER))
    await join(h, BOB, game, lang="ru", fill=False)  # leaves the profile unfinished
    await join(h, CARL, game, lang="ru")
    bob = await h.repo.get_participant(game["_id"], BOB)
    assert bob["name"] == "Name2002" and not bob["completed"]

    # Exclusion: owner and Anna never give to each other.
    await h.click(OWNER, GameCb(action="excl_add", gid=gid))
    await h.click(OWNER, UserCb(action="ex1", gid=gid, uid=OWNER))
    await h.click(OWNER, UserCb(action="ex2", gid=gid, uid=ANNA))
    game = await h.repo.get_game(gid)
    assert game["exclusions"] == [sorted([OWNER, ANNA])]

    # Owner changes the budget -> participants are notified in their language.
    h.session.reset()
    await h.click(OWNER, EditCb(field="budget", gid=gid))
    await h.text(OWNER, "5000")
    assert (await h.repo.get_game(gid))["budget"] == 5000
    assert "changed the settings" in h.session.last(ANNA)
    assert "изменил настройки" in h.session.last(CARL)

    # ...and to a range; the currency stays the same when it isn't typed.
    await h.click(OWNER, EditCb(field="budget", gid=gid))
    await h.text(OWNER, "от 4000 до 6000")
    game = await h.repo.get_game(gid)
    assert (game["budget"], game["budget_max"], game["currency"]) == (4000, 6000, "₽")
    assert "4,000–6,000 ₽" in h.session.last(ANNA)
    assert f"4{NBSP}000–6{NBSP}000 ₽" in h.session.last(CARL)

    # Day before the draw: notifications + Bob's daily reminder.
    sched = Scheduler(h.svc)
    h.session.reset()
    await sched.tick(local_at(1, 12))
    assert "Завтра в 12:00" in h.session.last(OWNER)
    assert any("Tomorrow" in t or "tomorrow" in t for t in h.session.texts(ANNA))
    assert any("не заполнили анкету" in t for t in h.session.texts(BOB))
    h.session.reset()
    await sched.tick(local_at(1, 13))  # same day: nothing is sent twice
    assert h.session.methods("SendMessage") == []

    # The draw.
    h.session.reset()
    await sched.tick(local_at(2, 12, 1))
    game = await h.repo.get_game(gid)
    assert game["status"] == Status.DRAWN
    participants = await h.repo.list_participants(game["_id"])
    mapping = {p["user_id"]: p["recipient_id"] for p in participants}
    ids = [OWNER, ANNA, BOB, CARL]
    assert is_valid_assignment(mapping, ids, game["exclusions"])
    for uid in ids:
        assert any("Жеребьёвка" in t or "draw in" in t for t in h.session.texts(uid)), uid
    assert any(f"Бюджет: 4{NBSP}000–6{NBSP}000 ₽" in t for t in h.session.texts(OWNER))
    # Wishes are HTML-escaped in the recipient card.
    santa_of_anna = next(u for u, r in mapping.items() if r == ANNA)
    assert any("Socks &amp; &lt;b&gt;tea&lt;/b&gt;" in t for t in h.session.texts(santa_of_anna))

    # Nobody can join after the draw.
    await h.text(LATE, f"/start {game['code']}")
    assert "уже прошла" in h.session.last(LATE)

    # Anonymous message from Anna to her recipient.
    h.session.reset()
    anna_recipient = mapping[ANNA]
    await h.click(ANNA, AnonCb(target="recipient", gid=gid), lang="en")
    await h.text(ANNA, "Hi! What size?", lang="en")
    copies = h.session.methods("CopyMessage")
    assert len(copies) == 1 and copies[0].chat_id == anna_recipient
    header = h.session.texts(anna_recipient)[-1]
    assert "Тайного Санты" in header or "Secret Santa" in header
    assert "Name2001" not in header and "User2001" not in header
    assert "delivered" in h.session.last(ANNA)

    # Bob finally fills in his profile after the draw -> his Santa sees the new wishes.
    h.session.reset()
    santa_of_bob = next(u for u, r in mapping.items() if r == BOB)
    await h.click(BOB, ProfileCb(action="fill", gid=gid))
    await h.text(BOB, "Пазл на 1000 деталей")
    await h.click(BOB, ProfileCb(action="skip", gid=gid))
    assert (await h.repo.get_participant(game["_id"], BOB))["completed"]
    assert any("Пазл на 1000 деталей" in t for t in h.session.texts(santa_of_bob))

    # Carl blocks the bot: he is removed and the chain is repaired.
    h.session.reset()
    await h.chat_member({"id": CARL, "type": "private", "first_name": "Carl"}, CARL, "member", "kicked")
    participants = await h.repo.list_participants(game["_id"])
    mapping = {p["user_id"]: p["recipient_id"] for p in participants}
    assert set(mapping) == {OWNER, ANNA, BOB}
    assert is_valid_assignment(mapping, [OWNER, ANNA, BOB])
    assert any("заблокировал" in t for t in h.session.texts(OWNER))
    assert (await h.repo.get_user(CARL))["blocked"] is True

    # Sending fails for Bob (blocked without an update): he is removed too, but the
    # remaining two still give presents to each other.
    h.session.blocked.add(BOB)
    await h.click(OWNER, EditCb(field="rules", gid=gid))
    await h.text(OWNER, "Встречаемся в 19:00")
    participants = await h.repo.list_participants(game["_id"])
    mapping = {p["user_id"]: p["recipient_id"] for p in participants}
    # Only the excluded pair is left, so the exclusion has to give way to keep the game going.
    assert mapping == {OWNER: ANNA, ANNA: OWNER}
    assert (await h.repo.get_user(BOB))["blocked"] is True

    # Exchange notifications: a week before, the day before, on the day; then the game ends.
    h.session.reset()
    await sched.tick(local_at(3, 12))
    assert any("неделя" in t for t in h.session.texts(OWNER))
    await sched.tick(local_at(9, 12))
    assert any("Tomorrow" in t or "tomorrow" in t for t in h.session.texts(ANNA))
    await sched.tick(local_at(10, 12))
    assert any("Сегодня обмен" in t for t in h.session.texts(OWNER))

    # The next morning before NOTIFY_HOUR nothing happens yet (no farewell at midnight).
    h.session.reset()
    await sched.tick(local_at(11, 9))
    assert await h.repo.get_game(gid) is not None
    assert h.session.methods("SendMessage") == []

    # At NOTIFY_HOUR: a warm goodbye to everyone, then the group is disbanded.
    await sched.tick(local_at(11, 12))
    assert await h.repo.get_game(gid) is None
    assert await h.repo.list_participants(game["_id"]) == []
    owner_bye = h.session.last(OWNER)
    assert "подошла к концу" in owner_bye and "спасибо вам за организацию" in owner_bye
    assert "has come to an end" in h.session.last(ANNA)
    assert "organizing" not in h.session.last(ANNA)
    assert len(h.session.methods("SendMessage")) == 2
    h.session.reset()
    await sched.tick(local_at(11, 13))
    assert h.session.methods("SendMessage") == []
    await h.text(ANNA, "/start", lang="en")
    assert "You don't have any games yet" in h.session.last(ANNA)


async def test_farewell_for_organizer_who_does_not_play(h: Harness) -> None:
    game = await create_game(h)
    gid = game["_id"]
    for uid in (ANNA, BOB, CARL):
        await join(h, uid, game, lang="ru")
    # The organizer steps out of the exchange before the draw.
    await h.click(OWNER, GameCb(action="leave_ok", gid=str(gid)))
    sched = Scheduler(h.svc)
    await sched.tick(local_at(2, 12, 1))
    assert (await h.repo.get_game(gid))["status"] == Status.DRAWN

    h.session.reset()
    await sched.tick(local_at(11, 12))
    assert await h.repo.get_game(gid) is None
    organizer_bye = h.session.last(OWNER)
    assert "подошла к концу" in organizer_bye and "Без организатора" in organizer_bye
    for uid in (ANNA, BOB, CARL):
        assert "Спасибо, что были Тайным Сантой" in h.session.last(uid)


async def test_interrupted_disband_is_cleaned_up(h: Harness) -> None:
    game = await create_game(h)
    await h.repo.games.update_one({"_id": game["_id"]}, {"$set": {"status": Status.FINISHED}})
    assert await h.repo.purge_finished_games() == 1
    assert await h.repo.get_game(game["_id"]) is None
    assert await h.repo.list_participants(game["_id"]) == []


async def test_budget_range_in_wizard(h: Harness) -> None:
    game = await create_game(h, budget="50-100 €")  # currency typed -> no currency question
    gid = str(game["_id"])
    invite = next(t for t in h.session.texts(OWNER) if "Приглашаю" in t)
    assert "Бюджет подарка: 50–100 €" in invite and "~50" not in invite

    # Back to an average amount: the range is dropped, "~" comes back, € is kept.
    await h.click(OWNER, EditCb(field="budget", gid=gid))
    assert "50–100 €" in h.session.last(OWNER)  # current value in the prompt
    await h.text(OWNER, "70")
    game = await h.repo.get_game(gid)
    assert (game["budget"], game["budget_max"], game["currency"]) == (70, None, "€")
    assert "Бюджет подарка: ~70 €" in h.session.last(OWNER)

    # Garbage is rejected with examples.
    await h.click(OWNER, EditCb(field="budget", gid=gid))
    await h.text(OWNER, "50 $ - 100 €")
    assert "50-100 €" in h.session.last(OWNER)
    assert (await h.repo.get_game(gid))["currency"] == "€"


async def test_draw_failure_and_manual_draw(h: Harness) -> None:
    game = await create_game(h)
    gid = str(game["_id"])
    await join(h, ANNA, game, lang="en")

    # Not enough participants at the scheduled time -> owner is told, no retry loop.
    h.session.reset()
    sched = Scheduler(h.svc)
    await sched.tick(local_at(2, 12, 5))
    game = await h.repo.get_game(gid)
    assert game["status"] == Status.REGISTRATION and game["draw_error"] == "not_enough"
    assert "не состоялась" in h.session.last(OWNER)
    h.session.reset()
    await sched.tick(local_at(2, 12, 6))
    assert not any("не состоялась" in t for t in h.session.texts(OWNER))

    # Joining is still possible, then the organizer runs the draw by hand.
    await join(h, BOB, game, lang="ru")
    await h.click(OWNER, GameCb(action="draw", gid=gid))
    await h.click(OWNER, GameCb(action="draw_ok", gid=gid))
    game = await h.repo.get_game(gid)
    assert game["status"] == Status.DRAWN
    assert "проведена" in h.session.last(OWNER) or "Жеребьёвка" in h.session.last(OWNER)


async def test_groups_and_misc(h: Harness) -> None:
    # Added to a group -> leaves immediately and writes nothing there.
    await h.chat_member({"id": -100500, "type": "supergroup", "title": "Friends"}, OWNER, "left", "member")
    leaves = h.session.methods("LeaveChat")
    assert len(leaves) == 1 and leaves[0].chat_id == -100500
    assert not [c for c in h.session.methods("SendMessage") if c.chat_id == -100500]

    # Language switch.
    await h.text(OWNER, "/start", lang="ru")
    assert "Тайный Санта" in h.session.last(OWNER)
    await h.click(OWNER, "l:en")
    assert "Secret Santa" in h.session.last(OWNER)
    assert (await h.repo.get_user(OWNER))["lang"] == "en"

    # Unknown code, garbage input and stale buttons don't crash.
    await h.text(OWNER, "/join ZZZZ9999", lang="en")
    assert "Send the invite code" in h.session.last(OWNER)
    await h.text(OWNER, "/cancel", lang="en")
    await h.text(OWNER, "hello there", lang="en")
    assert "didn't get that" in h.session.last(OWNER)
    await h.click(OWNER, GameCb(action="view", gid="000000000000000000000000"), lang="en")
    await h.click(OWNER, "garbage:data", lang="en")

    # Only the organizer may manage a game.
    await h.click(OWNER, "l:ru")
    game = await create_game(h)
    await h.click(ANNA, GameCb(action="admin", gid=str(game["_id"])), lang="en")
    answers = h.session.methods("AnswerCallbackQuery")
    assert "Only the game organizer" in (answers[-1].text or "")

    # Leaving before the draw and deleting the game.
    await join(h, ANNA, game, lang="en")
    await h.click(ANNA, GameCb(action="leave_ok", gid=str(game["_id"])), lang="en")
    assert await h.repo.get_participant(game["_id"], ANNA) is None
    await join(h, ANNA, game, lang="en")
    await h.click(OWNER, GameCb(action="delete_ok", gid=str(game["_id"])))
    assert await h.repo.get_game(game["_id"]) is None
    assert "cancelled" in h.session.last(ANNA)
