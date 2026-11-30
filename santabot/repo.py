"""MongoDB data access.

Collections:
    users         _id = Telegram user id; language, blocked flag
    games         one document per game (settings, status, exclusions)
    participants  one document per (game, user): profile + assigned recipient
"""
from __future__ import annotations

import secrets
from collections.abc import Iterable
from datetime import datetime
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import ASCENDING, DESCENDING, AsyncMongoClient, ReturnDocument, UpdateOne
from pymongo.errors import DuplicateKeyError

from .dates import utcnow

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O, 1/I lookalikes
CODE_LENGTH = 8

SUPPORTED_LANGS = ("ru", "en")


class Status:
    REGISTRATION = "registration"  # people can join
    DRAWING = "drawing"  # the draw is running right now (short-lived lock)
    DRAWN = "drawn"  # everybody knows their recipient
    FINISHED = "finished"  # game over: farewell is being sent, then the game is deleted


ACTIVE_STATUSES = (Status.REGISTRATION, Status.DRAWN)
UNFINISHED_STATUSES = (Status.REGISTRATION, Status.DRAWING, Status.DRAWN)

Doc = dict[str, Any]


def to_oid(value: Any) -> ObjectId | None:
    if isinstance(value, ObjectId):
        return value
    try:
        return ObjectId(str(value))
    except (InvalidId, TypeError):
        return None


def generate_code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))


def profile_completed(p: Doc) -> bool:
    """Name and wishes are required; "doesn't want" may be skipped (stored as "")."""
    return bool(p.get("name")) and bool(p.get("wishes")) and p.get("dislikes") is not None


def next_missing_field(p: Doc) -> str | None:
    if not p.get("name"):
        return "name"
    if not p.get("wishes"):
        return "wishes"
    if p.get("dislikes") is None:
        return "dislikes"
    return None


def display_name(p: Doc) -> str:
    return p.get("name") or p.get("tg_name") or "???"


def detect_lang(language_code: str | None) -> str:
    return "ru" if (language_code or "").lower().startswith("ru") else "en"


class Repo:
    def __init__(self, client: AsyncMongoClient, db_name: str) -> None:
        self.client = client
        db = client[db_name]
        self.users = db["users"]
        self.games = db["games"]
        self.participants = db["participants"]

    async def init_indexes(self) -> None:
        await self.games.create_index("code", unique=True)
        await self.games.create_index([("status", ASCENDING), ("draw_at", ASCENDING)])
        await self.games.create_index("owner_id")
        await self.participants.create_index(
            [("game_id", ASCENDING), ("user_id", ASCENDING)], unique=True
        )
        await self.participants.create_index("user_id")
        await self.participants.create_index([("game_id", ASCENDING), ("recipient_id", ASCENDING)])

    # ------------------------------------------------------------------ users

    async def upsert_user(
        self, user_id: int, first_name: str, username: str | None, language_code: str | None
    ) -> Doc:
        now = utcnow()
        return await self.users.find_one_and_update(
            {"_id": user_id},
            {
                "$set": {
                    "first_name": first_name,
                    "username": username,
                    "blocked": False,
                    "updated_at": now,
                },
                "$setOnInsert": {"lang": detect_lang(language_code), "created_at": now},
            },
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )

    async def get_user(self, user_id: int) -> Doc | None:
        return await self.users.find_one({"_id": user_id})

    async def get_users(self, user_ids: Iterable[int]) -> dict[int, Doc]:
        ids = list(set(user_ids))
        if not ids:
            return {}
        docs = await self.users.find({"_id": {"$in": ids}}).to_list(None)
        return {doc["_id"]: doc for doc in docs}

    async def get_lang(self, user_id: int) -> str:
        doc = await self.users.find_one({"_id": user_id}, {"lang": 1})
        return (doc or {}).get("lang", "en")

    async def set_lang(self, user_id: int, lang: str) -> None:
        if lang not in SUPPORTED_LANGS:
            raise ValueError(f"Unsupported language: {lang}")
        await self.users.update_one({"_id": user_id}, {"$set": {"lang": lang}})

    async def set_blocked(self, user_id: int, blocked: bool) -> None:
        await self.users.update_one(
            {"_id": user_id}, {"$set": {"blocked": blocked, "updated_at": utcnow()}}
        )

    # ------------------------------------------------------------------ games

    async def create_game(self, data: Doc) -> Doc:
        for _ in range(20):
            doc: Doc = {
                **data,
                "code": generate_code(),
                "status": Status.REGISTRATION,
                "exclusions": [],
                "notifications_sent": [],
                "draw_error": None,
                "created_at": utcnow(),
                "drawn_at": None,
            }
            try:
                await self.games.insert_one(doc)
            except DuplicateKeyError:
                continue
            return doc
        raise RuntimeError("Could not generate a unique game code")

    async def get_game(self, game_id: Any) -> Doc | None:
        oid = to_oid(game_id)
        if oid is None:
            return None
        return await self.games.find_one({"_id": oid})

    async def get_game_by_code(self, code: str) -> Doc | None:
        return await self.games.find_one({"code": code.strip().upper()})

    async def update_game(self, game_id: ObjectId, fields: Doc) -> Doc | None:
        return await self.games.find_one_and_update(
            {"_id": game_id}, {"$set": fields}, return_document=ReturnDocument.AFTER
        )

    async def delete_game(self, game_id: ObjectId) -> None:
        await self.participants.delete_many({"game_id": game_id})
        await self.games.delete_one({"_id": game_id})

    async def count_unfinished_owned(self, user_id: int) -> int:
        return await self.games.count_documents(
            {"owner_id": user_id, "status": {"$in": list(UNFINISHED_STATUSES)}}
        )

    async def games_of_user(self, user_id: int, limit: int = 30) -> list[Doc]:
        game_ids = await self.participants.distinct("game_id", {"user_id": user_id})
        games = (
            await self.games.find({"$or": [{"owner_id": user_id}, {"_id": {"$in": game_ids}}]})
            .sort("created_at", DESCENDING)
            .limit(limit)
            .to_list(None)
        )
        # Active games first, finished ones at the bottom.
        return sorted(games, key=lambda g: g["status"] == Status.FINISHED)

    async def games_due_for_draw(self, now: datetime) -> list[Doc]:
        return await self.games.find(
            {"status": Status.REGISTRATION, "draw_at": {"$lte": now}, "draw_error": None}
        ).to_list(None)

    async def active_games(self) -> list[Doc]:
        return await self.games.find({"status": {"$in": list(ACTIVE_STATUSES)}}).to_list(None)

    async def lock_for_draw(self, game_id: ObjectId) -> Doc | None:
        """Atomically move registration -> drawing so the draw can never run twice."""
        return await self.games.find_one_and_update(
            {"_id": game_id, "status": Status.REGISTRATION},
            {"$set": {"status": Status.DRAWING, "draw_error": None}},
            return_document=ReturnDocument.AFTER,
        )

    async def mark_draw_failed(self, game_id: ObjectId, error: str) -> None:
        await self.games.update_one(
            {"_id": game_id}, {"$set": {"status": Status.REGISTRATION, "draw_error": error}}
        )

    async def mark_drawn(self, game_id: ObjectId) -> None:
        await self.games.update_one(
            {"_id": game_id}, {"$set": {"status": Status.DRAWN, "drawn_at": utcnow()}}
        )

    async def begin_disband(self, game_id: ObjectId) -> bool:
        """Atomically mark an active game as finished. True only for the caller that did it."""
        result = await self.games.update_one(
            {"_id": game_id, "status": {"$in": list(ACTIVE_STATUSES)}},
            {"$set": {"status": Status.FINISHED}},
        )
        return result.modified_count == 1

    async def purge_finished_games(self) -> int:
        """Delete games whose disbanding was interrupted by a crash."""
        games = await self.games.find({"status": Status.FINISHED}, {"_id": 1}).to_list(None)
        for game in games:
            await self.delete_game(game["_id"])
        return len(games)

    async def reset_stuck_draws(self) -> int:
        """A crash in the middle of a draw leaves the game in ``drawing``; retry it."""
        result = await self.games.update_many(
            {"status": Status.DRAWING}, {"$set": {"status": Status.REGISTRATION}}
        )
        return result.modified_count

    async def claim_notification(self, game_id: ObjectId, key: str) -> bool:
        """Returns True exactly once per (game, key), so notifications are never duplicated."""
        result = await self.games.update_one(
            {"_id": game_id, "notifications_sent": {"$ne": key}},
            {"$push": {"notifications_sent": key}},
        )
        return result.modified_count == 1

    async def add_exclusion(self, game_id: ObjectId, a: int, b: int) -> bool:
        pair = sorted([a, b])
        result = await self.games.update_one(
            {"_id": game_id, "exclusions": {"$ne": pair}}, {"$push": {"exclusions": pair}}
        )
        return result.modified_count == 1

    async def set_exclusions(self, game_id: ObjectId, exclusions: list[list[int]]) -> None:
        await self.games.update_one({"_id": game_id}, {"$set": {"exclusions": exclusions}})

    async def drop_user_exclusions(self, game_id: ObjectId, user_id: int) -> None:
        game = await self.games.find_one({"_id": game_id}, {"exclusions": 1})
        if not game:
            return
        kept = [pair for pair in game.get("exclusions", []) if user_id not in pair]
        if len(kept) != len(game.get("exclusions", [])):
            await self.set_exclusions(game_id, kept)

    # ----------------------------------------------------------- participants

    async def add_participant(self, game_id: ObjectId, user_id: int, tg_name: str) -> Doc | None:
        doc: Doc = {
            "game_id": game_id,
            "user_id": user_id,
            "tg_name": tg_name,
            "name": None,
            "wishes": None,
            "dislikes": None,
            "completed": False,
            "joined_at": utcnow(),
            "last_reminded_on": None,
            "recipient_id": None,
        }
        try:
            await self.participants.insert_one(doc)
        except DuplicateKeyError:
            return None
        return doc

    async def get_participant(self, game_id: ObjectId, user_id: int) -> Doc | None:
        return await self.participants.find_one({"game_id": game_id, "user_id": user_id})

    async def list_participants(self, game_id: ObjectId) -> list[Doc]:
        return (
            await self.participants.find({"game_id": game_id})
            .sort("joined_at", ASCENDING)
            .to_list(None)
        )

    async def count_participants(self, game_id: ObjectId) -> int:
        return await self.participants.count_documents({"game_id": game_id})

    async def participations_of(self, user_id: int) -> list[Doc]:
        return await self.participants.find({"user_id": user_id}).to_list(None)

    async def update_profile_field(
        self, game_id: ObjectId, user_id: int, field: str, value: str
    ) -> Doc | None:
        if field not in ("name", "wishes", "dislikes"):
            raise ValueError(f"Unknown profile field: {field}")
        p = await self.participants.find_one_and_update(
            {"game_id": game_id, "user_id": user_id},
            {"$set": {field: value}},
            return_document=ReturnDocument.AFTER,
        )
        if p is None:
            return None
        completed = profile_completed(p)
        if completed != p.get("completed"):
            await self.participants.update_one({"_id": p["_id"]}, {"$set": {"completed": completed}})
            p["completed"] = completed
        return p

    async def delete_participant(self, game_id: ObjectId, user_id: int) -> None:
        await self.participants.delete_one({"game_id": game_id, "user_id": user_id})

    async def set_recipient(self, game_id: ObjectId, user_id: int, recipient_id: int | None) -> None:
        await self.participants.update_one(
            {"game_id": game_id, "user_id": user_id}, {"$set": {"recipient_id": recipient_id}}
        )

    async def save_assignment(self, game_id: ObjectId, mapping: dict[int, int]) -> None:
        ops = [
            UpdateOne({"game_id": game_id, "user_id": giver}, {"$set": {"recipient_id": recipient}})
            for giver, recipient in mapping.items()
        ]
        if ops:
            await self.participants.bulk_write(ops)

    async def find_santa(self, game_id: ObjectId, user_id: int) -> Doc | None:
        return await self.participants.find_one({"game_id": game_id, "recipient_id": user_id})

    async def participants_to_remind(self, game_id: ObjectId, today: str) -> list[Doc]:
        return await self.participants.find(
            {"game_id": game_id, "completed": False, "last_reminded_on": {"$ne": today}}
        ).to_list(None)

    async def set_reminded(self, participant_id: ObjectId, today: str) -> None:
        await self.participants.update_one(
            {"_id": participant_id}, {"$set": {"last_reminded_on": today}}
        )
