"""A small distributed lease lock on top of Mongo (unique _id insert).

Used to serialise booking creation per resource category and message
processing per conversation. In the PostgreSQL version this becomes
`SELECT ... FOR UPDATE` on the category row inside a transaction.
"""
import asyncio
from contextlib import asynccontextmanager
from datetime import timedelta

from pymongo.errors import DuplicateKeyError

from core.db import db
from core.utils import new_id, now_utc


class LockBusy(Exception):
    pass


async def try_acquire(name: str, ttl: float = 30.0) -> str | None:
    token = new_id()
    now = now_utc()
    await db.locks.delete_one({"_id": name, "expires_at": {"$lt": now}})
    try:
        await db.locks.insert_one({"_id": name, "token": token, "expires_at": now + timedelta(seconds=ttl)})
        return token
    except DuplicateKeyError:
        return None


async def release(name: str, token: str) -> None:
    await db.locks.delete_one({"_id": name, "token": token})


@asynccontextmanager
async def lease(name: str, wait: float = 8.0, ttl: float = 30.0):
    deadline = asyncio.get_event_loop().time() + wait
    token = None
    while token is None:
        token = await try_acquire(name, ttl)
        if token:
            break
        if asyncio.get_event_loop().time() > deadline:
            raise LockBusy(name)
        await asyncio.sleep(0.03)
    try:
        yield
    finally:
        await release(name, token)
