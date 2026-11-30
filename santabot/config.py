from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import time

from dotenv import load_dotenv

# Absolute upper bound for the number of participants in one game (protects the
# draw algorithm and Telegram rate limits). Organizers can set a lower limit.
HARD_PARTICIPANT_LIMIT = 300


@dataclass(frozen=True)
class Config:
    bot_token: str
    mongo_uri: str
    mongo_db: str
    # Timezone pre-selected when nothing else is known.
    default_timezone: str
    # Local hour (in the game's timezone) when daily reminders and date notifications go out.
    notify_hour: int
    # Draw time used when the organizer enters a date without a time.
    default_draw_time: time
    # Minimum number of participants required to run the draw.
    min_participants: int
    # How many unfinished games one user may organize at the same time.
    max_games_per_user: int
    # A game without an exchange date is closed this many days after the draw.
    game_ttl_days: int
    # How often (seconds) the background scheduler wakes up.
    scheduler_interval: int


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise RuntimeError(f"Environment variable {name} must be an integer, got {raw!r}") from exc


def _time_env(name: str, default: time) -> time:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        hours, minutes = raw.strip().split(":")
        return time(int(hours), int(minutes))
    except ValueError as exc:
        raise RuntimeError(f"Environment variable {name} must look like HH:MM, got {raw!r}") from exc


def load_config() -> Config:
    load_dotenv()
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("BOT_TOKEN is not set. Copy .env.example to .env and fill it in.")

    notify_hour = _int_env("NOTIFY_HOUR", 11)
    if not 0 <= notify_hour <= 23:
        raise RuntimeError("NOTIFY_HOUR must be between 0 and 23")

    min_participants = _int_env("MIN_PARTICIPANTS", 3)
    if min_participants < 2:
        raise RuntimeError("MIN_PARTICIPANTS must be at least 2")

    return Config(
        bot_token=token,
        mongo_uri=os.getenv("MONGO_URI", "mongodb://localhost:27017"),
        mongo_db=os.getenv("MONGO_DB", "santabot"),
        default_timezone=os.getenv("DEFAULT_TIMEZONE", "Europe/Moscow"),
        notify_hour=notify_hour,
        default_draw_time=_time_env("DEFAULT_DRAW_TIME", time(12, 0)),
        min_participants=min_participants,
        max_games_per_user=_int_env("MAX_GAMES_PER_USER", 10),
        game_ttl_days=_int_env("GAME_TTL_DAYS", 30),
        scheduler_interval=_int_env("SCHEDULER_INTERVAL", 60),
    )
