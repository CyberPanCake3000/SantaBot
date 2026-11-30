"""Business operations shared by handlers and the scheduler."""
from __future__ import annotations

import asyncio
import logging
import random
from collections.abc import Callable
from datetime import date
from html import escape as h

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter
from aiogram.types import InlineKeyboardMarkup, Message
from bson import ObjectId

from . import keyboards as kb
from . import views
from .config import Config
from .dates import utc_to_local
from .draw import build_forbidden, make_assignment
from .repo import ACTIVE_STATUSES, Doc, Repo, Status, display_name
from .texts import t

log = logging.getLogger(__name__)

# Pause between messages in bulk sends to stay well below Telegram's ~30 msg/s limit.
SEND_DELAY = 0.05


class Services:
    def __init__(self, bot: Bot, repo: Repo, config: Config, bot_username: str) -> None:
        self.bot = bot
        self.repo = repo
        self.config = config
        self.bot_username = bot_username
        self._blocking: set[int] = set()

    def invite_link(self, code: str) -> str:
        return f"https://t.me/{self.bot_username}?start={code}"

    # ------------------------------------------------------------ messaging

    async def send(
        self, user_id: int, text: str, reply_markup: InlineKeyboardMarkup | None = None
    ) -> Message | None:
        """Send a message; a user who blocked the bot is removed from their games."""
        for _ in range(3):
            try:
                return await self.bot.send_message(user_id, text, reply_markup=reply_markup)
            except TelegramRetryAfter as exc:
                await asyncio.sleep(exc.retry_after + 0.5)
            except TelegramForbiddenError:
                await self.handle_user_blocked(user_id)
                return None
            except TelegramBadRequest as exc:
                log.warning("Cannot send a message to %s: %s", user_id, exc)
                return None
        return None

    async def owner_name(self, game: Doc) -> str:
        p = await self.repo.get_participant(game["_id"], game["owner_id"])
        if p and p.get("name"):
            return p["name"]
        user = await self.repo.get_user(game["owner_id"])
        return (user or {}).get("first_name") or "?"

    async def _send_recipient_card(self, game: Doc, to_id: int, recipient_id: int, key: str) -> None:
        recipient = await self.repo.get_participant(game["_id"], recipient_id)
        if recipient is None:
            return
        lang = await self.repo.get_lang(to_id)
        text = t(lang, key, game=h(game["name"])) + views.recipient_card(game, recipient, lang)
        await self.send(to_id, text, kb.open_game(lang, game, write_recipient=True))

    async def notify_participants(
        self,
        game: Doc,
        build: Callable[[str, Doc], tuple[str, InlineKeyboardMarkup | None] | None],
        exclude: set[int] | None = None,
    ) -> None:
        exclude = exclude or set()
        for p in await self.repo.list_participants(game["_id"]):
            if p["user_id"] in exclude:
                continue
            lang = await self.repo.get_lang(p["user_id"])
            built = build(lang, p)
            if built is None:
                continue
            text, markup = built
            await self.send(p["user_id"], text, markup)
            await asyncio.sleep(SEND_DELAY)

    # ------------------------------------------------------ leaving / blocking

    async def handle_user_blocked(self, user_id: int) -> None:
        """The user blocked the bot: mark them and drop them from all active games."""
        if user_id in self._blocking:
            return
        self._blocking.add(user_id)
        try:
            await self.repo.set_blocked(user_id, True)
            for p in await self.repo.participations_of(user_id):
                game = await self.repo.get_game(p["game_id"])
                if game and game["status"] in ACTIVE_STATUSES:
                    log.info("User %s blocked the bot, removing from game %s", user_id, game["_id"])
                    await self.remove_participant(game, user_id, reason="blocked")
        finally:
            self._blocking.discard(user_id)

    async def remove_participant(self, game: Doc, user_id: int, reason: str) -> bool:
        """reason: "left" | "kicked" | "blocked"."""
        gid = game["_id"]
        p = await self.repo.get_participant(gid, user_id)
        if p is None:
            return False
        if game["status"] == Status.DRAWN:
            await self._reassign_after_removal(game, p)
        await self.repo.delete_participant(gid, user_id)
        await self.repo.drop_user_exclusions(gid, user_id)

        name, game_name = h(display_name(p)), h(game["name"])
        if reason == "kicked":
            lang = await self.repo.get_lang(user_id)
            await self.send(user_id, t(lang, "you_were_kicked", game=game_name), kb.back_to_menu(lang))
        elif game["owner_id"] != user_id:
            count = await self.repo.count_participants(gid)
            lang = await self.repo.get_lang(game["owner_id"])
            key = "owner_participant_blocked" if reason == "blocked" else "owner_participant_left"
            await self.send(game["owner_id"], t(lang, key, name=name, game=game_name, count=count))
        return True

    async def _reassign_after_removal(self, game: Doc, removed: Doc) -> None:
        """Keep the chain intact after the draw: Santa -> removed -> X becomes Santa -> X."""
        gid = game["_id"]
        uid = removed["user_id"]
        santa = await self.repo.find_santa(gid, uid)
        if santa is None or santa["user_id"] == uid:
            return
        santa_id = santa["user_id"]
        next_id = removed.get("recipient_id")

        if next_id is not None and next_id != santa_id:
            await self.repo.set_recipient(gid, santa_id, next_id)
            await self._send_recipient_card(game, santa_id, next_id, "recipient_changed")
            return

        # The Santa and the removed person were giving presents to each other.
        # Splice the Santa into another pair: other -> their_recipient becomes other -> santa -> their_recipient.
        forbidden = build_forbidden(game.get("exclusions", []))
        others = [
            p
            for p in await self.repo.list_participants(gid)
            if p["user_id"] not in (uid, santa_id) and p.get("recipient_id") not in (None, uid, santa_id)
        ]
        allowed = [
            p
            for p in others
            if (p["user_id"], santa_id) not in forbidden and (santa_id, p["recipient_id"]) not in forbidden
        ]
        pool = allowed or others
        if not pool:
            await self.repo.set_recipient(gid, santa_id, None)
            lang = await self.repo.get_lang(santa_id)
            await self.send(santa_id, t(lang, "recipient_gone", game=h(game["name"])), kb.open_game(lang, game))
            return
        other = random.choice(pool)
        new_recipient = other["recipient_id"]
        await self.repo.set_recipient(gid, other["user_id"], santa_id)
        await self.repo.set_recipient(gid, santa_id, new_recipient)
        await self._send_recipient_card(game, santa_id, new_recipient, "recipient_changed")
        await self._send_recipient_card(game, other["user_id"], santa_id, "recipient_reassigned")

    # ------------------------------------------------------------------ draw

    async def run_draw(self, game_id: ObjectId, *, manual: bool = False) -> tuple[str, int]:
        """Run the draw. Returns (result, number_of_participants).

        result: "ok" | "already" | "not_enough" | "impossible" | "error".
        With ``manual=False`` (scheduled draw) the organizer is notified about failures.
        """
        game = await self.repo.lock_for_draw(game_id)
        if game is None:
            return "already", 0

        participants: list[Doc] = []
        try:
            participants = await self.repo.list_participants(game_id)
            ids = [p["user_id"] for p in participants]
            mapping: dict[int, int] | None = None
            if len(ids) < self.config.min_participants:
                error: str | None = "not_enough"
            else:
                mapping = make_assignment(ids, game.get("exclusions", []))
                error = None if mapping else "impossible"
            if error or mapping is None:
                error = error or "impossible"
                await self.repo.mark_draw_failed(game_id, error)
                if not manual:
                    await self._notify_draw_failed(game, error, len(ids))
                return error, len(ids)
            await self.repo.save_assignment(game_id, mapping)
            await self.repo.mark_drawn(game_id)
        except Exception:
            log.exception("Draw failed for game %s", game_id)
            await self.repo.mark_draw_failed(game_id, "error")
            if not manual:
                await self._notify_draw_failed(game, "error", len(participants))
            return "error", len(participants)

        log.info("Draw done for game %s (%d participants)", game_id, len(mapping))
        game = await self.repo.get_game(game_id) or game
        await self._announce_draw(game, list(mapping))
        if not manual and game["owner_id"] not in mapping:
            lang = await self.repo.get_lang(game["owner_id"])
            await self.send(
                game["owner_id"],
                t(lang, "owner_draw_done", game=h(game["name"]), count=len(mapping)),
                kb.open_game(lang, game),
            )
        return "ok", len(mapping)

    async def _announce_draw(self, game: Doc, giver_ids: list[int]) -> None:
        gid = game["_id"]
        for giver_id in giver_ids:
            # Re-read every time: someone may have blocked the bot meanwhile and the chain changed.
            me = await self.repo.get_participant(gid, giver_id)
            if not me or not me.get("recipient_id"):
                continue
            recipient = await self.repo.get_participant(gid, me["recipient_id"])
            if not recipient:
                continue
            lang = await self.repo.get_lang(giver_id)
            text = t(lang, "draw_done", game=h(game["name"])) + views.recipient_card(game, recipient, lang)
            await self.send(giver_id, text, kb.open_game(lang, game, write_recipient=True))
            await asyncio.sleep(SEND_DELAY)

    async def _notify_draw_failed(self, game: Doc, error: str, count: int) -> None:
        lang = await self.repo.get_lang(game["owner_id"])
        text = t(
            lang,
            f"draw_failed_{error}",
            game=h(game["name"]),
            count=count,
            min=self.config.min_participants,
        )
        await self.send(game["owner_id"], text, kb.draw_failed(lang, game))

    # ---------------------------------------------------------- game changes

    async def notify_owner_joined(self, game: Doc, tg_name: str) -> None:
        count = await self.repo.count_participants(game["_id"])
        lang = await self.repo.get_lang(game["owner_id"])
        await self.send(
            game["owner_id"],
            t(lang, "owner_new_participant", name=h(tg_name), game=h(game["name"]), count=count),
        )

    async def notify_santa_profile_updated(self, game: Doc, p: Doc) -> None:
        if game["status"] != Status.DRAWN:
            return
        santa = await self.repo.find_santa(game["_id"], p["user_id"])
        if santa:
            await self._send_recipient_card(game, santa["user_id"], p["user_id"], "recipient_updated")

    async def notify_game_changed(self, game: Doc, change: Callable[[str], str]) -> None:
        def build(lang: str, _p: Doc) -> tuple[str, InlineKeyboardMarkup]:
            text = t(lang, "game_changed", game=h(game["name"]), change=change(lang))
            return text, kb.open_game(lang, game)

        await self.notify_participants(game, build, exclude={game["owner_id"]})

    async def delete_game(self, game: Doc) -> None:
        participants = await self.repo.list_participants(game["_id"])
        await self.repo.delete_game(game["_id"])
        for p in participants:
            if p["user_id"] == game["owner_id"]:
                continue
            lang = await self.repo.get_lang(p["user_id"])
            await self.send(
                p["user_id"], t(lang, "game_deleted_notice", name=h(game["name"])), kb.back_to_menu(lang)
            )
            await asyncio.sleep(SEND_DELAY)

    async def end_game(self, game: Doc) -> None:
        """The game is over: say goodbye (if the draw happened) and disband the group."""
        gid = game["_id"]
        # While the game is "finished", a participant blocking the bot no longer
        # triggers recipient reassignment, so the farewell can't cause chain repairs.
        if not await self.repo.begin_disband(gid):
            return
        if game["status"] == Status.DRAWN:
            await self._send_farewell(game)
        await self.repo.delete_game(gid)
        log.info("Game %s is over and has been disbanded", gid)

    async def _send_farewell(self, game: Doc) -> None:
        name, owner_id = h(game["name"]), game["owner_id"]
        owner_notified = False
        for p in await self.repo.list_participants(game["_id"]):
            lang = await self.repo.get_lang(p["user_id"])
            text = t(lang, "farewell", game=name)
            if p["user_id"] == owner_id:
                text += t(lang, "farewell_owner")
                owner_notified = True
            await self.send(p["user_id"], text, kb.after_farewell(lang))
            await asyncio.sleep(SEND_DELAY)
        if not owner_notified:
            lang = await self.repo.get_lang(owner_id)
            await self.send(owner_id, t(lang, "farewell_organizer", game=name), kb.after_farewell(lang))

    # --------------------------------------------------- scheduled messages

    async def notify_draw_tomorrow(self, game: Doc) -> None:
        participants = await self.repo.list_participants(game["_id"])
        at, name = views.draw_time(game), h(game["name"])
        for p in participants:
            if p["user_id"] == game["owner_id"]:
                continue
            lang = await self.repo.get_lang(p["user_id"])
            text = t(lang, "notify_draw_tomorrow", time=at, game=name)
            if p.get("completed"):
                markup = kb.open_game(lang, game)
            else:
                text += t(lang, "notify_draw_tomorrow_profile")
                markup = kb.fill_profile(lang, game)
            await self.send(p["user_id"], text, markup)
            await asyncio.sleep(SEND_DELAY)

        lang = await self.repo.get_lang(game["owner_id"])
        text = t(lang, "notify_draw_tomorrow_owner", time=at, game=name, count=len(participants))
        if len(participants) < self.config.min_participants:
            text += t(lang, "notify_draw_tomorrow_owner_low", min=self.config.min_participants)
        await self.send(game["owner_id"], text, kb.open_game(lang, game))

    async def notify_exchange(self, game: Doc, kind: str) -> None:
        """kind: "exchange_week" | "exchange_tomorrow" | "exchange_today"."""
        participants = await self.repo.list_participants(game["_id"])
        by_id = {p["user_id"]: p for p in participants}
        name = h(game["name"])
        owner_notified = False
        for p in participants:
            lang = await self.repo.get_lang(p["user_id"])
            when = views.exchange_when(game, lang)
            recipient = by_id.get(p.get("recipient_id"))
            if recipient:
                text = t(lang, f"notify_{kind}", game=name, date=when, recipient=h(display_name(recipient)))
            else:
                text = t(lang, f"notify_{kind}_plain", game=name, date=when)
            await self.send(p["user_id"], text, kb.open_game(lang, game))
            owner_notified = owner_notified or p["user_id"] == game["owner_id"]
            await asyncio.sleep(SEND_DELAY)
        if not owner_notified:
            lang = await self.repo.get_lang(game["owner_id"])
            text = t(lang, f"notify_{kind}_plain", game=name, date=views.exchange_when(game, lang))
            await self.send(game["owner_id"], text, kb.open_game(lang, game))

    async def send_profile_reminders(self, game: Doc, today: date) -> int:
        """Daily nudge for participants who haven't filled in their profile (not on the join day)."""
        today_s = today.isoformat()
        sent = 0
        for p in await self.repo.participants_to_remind(game["_id"], today_s):
            if utc_to_local(p["joined_at"], game["timezone"]).date() >= today:
                continue
            await self.repo.set_reminded(p["_id"], today_s)
            lang = await self.repo.get_lang(p["user_id"])
            await self.send(
                p["user_id"], t(lang, "reminder_profile", game=h(game["name"])), kb.fill_profile(lang, game)
            )
            sent += 1
            await asyncio.sleep(SEND_DELAY)
        return sent
