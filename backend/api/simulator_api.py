"""Тестовый чат: имитирует входящее Direct-сообщение и проходит тот же путь
(сохранение + дедуп + очередь + AI + правила), но ответ показывается в панели."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from api.deps import staff
from core.db import db
from core.utils import clean
from services.conversations import service as cs

router = APIRouter(prefix="/api/simulator")


class SimIn(BaseModel):
    session_id: str
    text: str
    name: str = "Тестовый клиент"
    username: str = "test_client"
    external_id: str | None = None  # resend the same id to test duplicate deliveries


@router.post("/messages")
async def send(body: SimIn, _=Depends(staff)):
    if not body.text.strip():
        raise HTTPException(422, "Пустое сообщение")
    customer = await cs.get_or_create_customer("simulator", body.session_id, body.name, body.username)
    conv = await cs.get_or_create_conversation(customer)
    msg = await cs.store_inbound(conv, text=body.text.strip(), external_id=body.external_id)
    return {"conversation_id": conv["id"], "duplicate": msg is None, "message": clean(msg)}


@router.get("/{session_id}")
async def state(session_id: str, _=Depends(staff)):
    customer = await db.customers.find_one({"channel": "simulator", "external_id": session_id}, {"_id": 0})
    if not customer:
        return {"conversation": None, "messages": [], "ai_runs": [], "processing": False}
    conv = await db.conversations.find_one({"customer_id": customer["id"]}, {"_id": 0})
    msgs = await db.messages.find({"conversation_id": conv["id"]}, {"_id": 0}).sort("created_at", 1).to_list(300)
    runs = await db.ai_runs.find({"conversation_id": conv["id"]}, {"_id": 0, "trace.raw": 0}).sort("created_at", -1).to_list(20)
    processing = any(m["direction"] == "in" and m.get("processing") == "pending" for m in msgs) or \
        any(m["direction"] == "out" and m.get("state") in ("queued", "sending") for m in msgs)
    return {"conversation": clean(conv), "messages": clean(msgs), "ai_runs": clean(runs), "processing": processing}
