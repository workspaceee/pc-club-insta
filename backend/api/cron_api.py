"""Platform-scheduled jobs (.emergent/crons.yml). Each endpoint only authenticates, records the run and hands off."""
import hmac
import os

from fastapi import APIRouter, Header, HTTPException, Request

from core.db import db
from core.utils import now_utc
from tasks.queue import enqueue

router = APIRouter(prefix="/api/cron")


def _check(auth: str | None) -> None:
    secret = os.environ.get("WEBHOOK_CRON_SECRET", "")
    if not secret or not auth or not auth.startswith("Bearer "):
        raise HTTPException(401, "unauthorized")
    if not hmac.compare_digest(auth[7:].encode(), secret.encode()):
        raise HTTPException(401, "unauthorized")


@router.post("/reminders")
async def reminders_tick(request: Request, authorization: str | None = Header(default=None),
                         x_webhook_id: str | None = Header(default=None)):
    # Cron endpoints must ack 2xx immediately; enqueue/background the actual work.
    _check(authorization)
    try:
        body = await request.json()
    except Exception:
        body = {}
    if body is not None and not isinstance(body, dict):
        raise HTTPException(400, "invalid body")
    run_id = x_webhook_id or (body or {}).get("run_id") or now_utc().strftime("%Y%m%d%H%M")
    await enqueue("send_reminders", {"run_id": run_id}, dedupe_key=f"cron:reminders:{run_id}", max_attempts=2)
    return {"accepted": True}
