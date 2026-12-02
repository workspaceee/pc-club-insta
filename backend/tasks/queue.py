"""Background job queue.

Interface mirrors Celery (`enqueue(name, payload)` + `@task(name)` handlers with
retries) so it can be replaced by Redis + Celery on a VPS without touching the
business logic. Here jobs are persisted in MongoDB and executed by an asyncio
worker inside the FastAPI process: a webhook only stores the event and the job,
then answers 200 immediately.
"""
import asyncio
import logging
import traceback
from datetime import timedelta
from typing import Awaitable, Callable

from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from core.db import db
from core.utils import new_id, now_utc

log = logging.getLogger("queue")

Handler = Callable[[dict], Awaitable[None]]
HANDLERS: dict[str, Handler] = {}
ON_FAIL: dict[str, Handler] = {}
PERIODIC: list[tuple[float, Callable[[], Awaitable[None]]]] = []


class Retry(Exception):
    """Reschedule without counting as a failed attempt (e.g. a lock is busy)."""

    def __init__(self, delay: float = 2.0):
        super().__init__(f"retry in {delay}s")
        self.delay = delay


class Permanent(Exception):
    """Do not retry."""


def task(name: str, on_fail: Handler | None = None):
    def deco(fn: Handler) -> Handler:
        HANDLERS[name] = fn
        if on_fail:
            ON_FAIL[name] = on_fail
        return fn
    return deco


def periodic(every_seconds: float):
    def deco(fn):
        PERIODIC.append((every_seconds, fn))
        return fn
    return deco


async def enqueue(name: str, payload: dict, *, dedupe_key: str | None = None, delay: float = 0,
                  max_attempts: int = 4) -> bool:
    doc = {"id": new_id(), "name": name, "payload": payload, "status": "queued", "attempts": 0,
           "max_attempts": max_attempts, "run_at": now_utc() + timedelta(seconds=delay),
           "created_at": now_utc(), "last_error": ""}
    if dedupe_key:
        doc["dedupe_key"] = dedupe_key
    try:
        await db.jobs.insert_one(doc)
        return True
    except DuplicateKeyError:
        return False


class Worker:
    def __init__(self, concurrency: int = 4):
        self.concurrency = concurrency
        self._tasks: list[asyncio.Task] = []
        self._stop = asyncio.Event()

    async def start(self):
        await db.jobs.update_many({"status": "running", "locked_until": {"$lt": now_utc()}},
                                  {"$set": {"status": "queued"}})
        for i in range(self.concurrency):
            self._tasks.append(asyncio.create_task(self._loop(i)))
        for every, fn in PERIODIC:
            self._tasks.append(asyncio.create_task(self._periodic(every, fn)))

    async def stop(self):
        self._stop.set()
        for t in self._tasks:
            t.cancel()

    async def _claim(self) -> dict | None:
        now = now_utc()
        return await db.jobs.find_one_and_update(
            {"$or": [{"status": "queued", "run_at": {"$lte": now}},
                     {"status": "running", "locked_until": {"$lt": now}}]},
            {"$set": {"status": "running", "locked_until": now + timedelta(seconds=120), "started_at": now}},
            sort=[("run_at", 1)], return_document=ReturnDocument.AFTER)

    async def _loop(self, idx: int):
        while not self._stop.is_set():
            try:
                job = await self._claim()
            except Exception:
                log.exception("claim failed")
                await asyncio.sleep(2)
                continue
            if not job:
                await asyncio.sleep(0.4)
                continue
            await self._run(job)

    async def _run(self, job: dict):
        handler = HANDLERS.get(job["name"])
        if not handler:
            await db.jobs.update_one({"id": job["id"]}, {"$set": {"status": "failed", "last_error": "no handler"}})
            return
        try:
            await handler(job["payload"])
            await db.jobs.update_one({"id": job["id"]}, {"$set": {"status": "done", "finished_at": now_utc()}})
        except Retry as r:
            await db.jobs.update_one({"id": job["id"]}, {"$set": {"status": "queued", "run_at": now_utc() + timedelta(seconds=r.delay)}})
        except Exception as exc:
            attempts = job.get("attempts", 0) + 1
            err = f"{type(exc).__name__}: {str(exc)[:400]}"
            permanent = isinstance(exc, Permanent) or getattr(exc, "transient", True) is False
            if attempts < job.get("max_attempts", 4) and not permanent:
                delay = min(60, 2 ** attempts)
                await db.jobs.update_one({"id": job["id"]}, {"$set": {
                    "status": "queued", "attempts": attempts, "last_error": err,
                    "run_at": now_utc() + timedelta(seconds=delay)}})
                log.warning("job %s %s failed (attempt %s): %s", job["name"], job["id"], attempts, err)
            else:
                await db.jobs.update_one({"id": job["id"]}, {"$set": {"status": "failed", "attempts": attempts, "last_error": err, "finished_at": now_utc()}})
                log.error("job %s %s failed permanently: %s\n%s", job["name"], job["id"], err, traceback.format_exc()[-1500:])
                fail = ON_FAIL.get(job["name"])
                if fail:
                    try:
                        await fail({**job["payload"], "_error": err})
                    except Exception:
                        log.exception("on_fail hook failed")

    async def _periodic(self, every: float, fn):
        await asyncio.sleep(10)
        while not self._stop.is_set():
            try:
                await fn()
            except Exception:
                log.exception("periodic task failed")
            await asyncio.sleep(every)
