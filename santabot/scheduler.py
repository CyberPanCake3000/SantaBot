"""Background loop: runs draws on time, sends date notifications and daily reminders.

All work is idempotent (flags in MongoDB), so restarts never cause duplicate messages.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime, timedelta

from .dates import utc_to_local, utcnow
from .repo import Doc, Status
from .services import Services

log = logging.getLogger(__name__)

# days before the exchange date -> notification kind
EXCHANGE_NOTIFICATIONS = {7: "exchange_week", 1: "exchange_tomorrow", 0: "exchange_today"}


class Scheduler:
    def __init__(self, svc: Services) -> None:
        self.svc = svc
        self.repo = svc.repo
        self.config = svc.config

    async def run(self) -> None:
        log.info("Scheduler started (every %s s)", self.config.scheduler_interval)
        while True:
            try:
                await self.tick()
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("Scheduler tick failed")
            await asyncio.sleep(self.config.scheduler_interval)

    async def tick(self, now: datetime | None = None) -> None:
        now = now or utcnow()
        for game in await self.repo.games_due_for_draw(now):
            log.info("Running scheduled draw for game %s", game["_id"])
            await self.svc.run_draw(game["_id"])
        for game in await self.repo.active_games():
            try:
                await self.process_game(game, now)
            except Exception:
                log.exception("Failed to process game %s", game["_id"])

    async def process_game(self, game: Doc, now: datetime) -> None:
        local_now = utc_to_local(now, game["timezone"])
        today = local_now.date()
        exchange = date.fromisoformat(game["exchange_date"]) if game.get("exchange_date") else None
        ttl = timedelta(days=self.config.game_ttl_days)

        if local_now.hour < self.config.notify_hour:
            return

        # The day after the exchange (at NOTIFY_HOUR, not at midnight): farewell + disband.
        if self._should_finish(game, now, today, exchange, ttl):
            await self.svc.end_game(game)
            return

        if game["status"] == Status.REGISTRATION:
            draw_day = utc_to_local(game["draw_at"], game["timezone"]).date()
            if (draw_day - today).days == 1 and await self.repo.claim_notification(
                game["_id"], f"draw_tomorrow:{draw_day.isoformat()}"
            ):
                await self.svc.notify_draw_tomorrow(game)

        if game["status"] == Status.DRAWN and exchange:
            kind = EXCHANGE_NOTIFICATIONS.get((exchange - today).days)
            if kind and await self.repo.claim_notification(game["_id"], f"{kind}:{exchange.isoformat()}"):
                await self.svc.notify_exchange(game, kind)

        if exchange is None or today < exchange:
            await self.svc.send_profile_reminders(game, today)

    @staticmethod
    def _should_finish(
        game: Doc, now: datetime, today: date, exchange: date | None, ttl: timedelta
    ) -> bool:
        if game["status"] == Status.DRAWN:
            if exchange:
                return today > exchange
            drawn_at = game.get("drawn_at")
            return drawn_at is not None and now - drawn_at > ttl
        # A registration game whose draw failed and was abandoned by the organizer.
        if game["status"] == Status.REGISTRATION and game.get("draw_error"):
            return now - game["draw_at"] > ttl
        return False
