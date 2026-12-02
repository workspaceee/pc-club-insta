"""Диалоги: просмотр, причины передачи, ручной режим и возобновление AI."""
from fastapi import APIRouter, Depends, HTTPException

from api.deps import actor_of, staff
from core.db import db
from core.utils import clean
from services.conversations import service as cs

router = APIRouter(prefix="/api/conversations")


@router.get("")
async def list_conversations(status: str = "", channel: str = "", q: str = "", _=Depends(staff)):
    query: dict = {}
    if status:
        query["status"] = {"$in": status.split(",")}
    if channel:
        query["channel"] = channel
    if q:
        query["$or"] = [{"customer.username": {"$regex": q, "$options": "i"}}, {"customer.name": {"$regex": q, "$options": "i"}},
                        {"last_text": {"$regex": q, "$options": "i"}}]
    convs = await db.conversations.find(query, {"_id": 0}).sort("last_message_at", -1).to_list(300)
    counts = {s: await db.conversations.count_documents({"status": s}) for s in cs.STATUSES}
    return {"items": clean(convs), "counts": counts}


@router.get("/{cid}")
async def get_conversation(cid: str, _=Depends(staff)):
    conv = await db.conversations.find_one({"id": cid}, {"_id": 0})
    if not conv:
        raise HTTPException(404, "Не найдено")
    msgs = await db.messages.find({"conversation_id": cid}, {"_id": 0}).sort("created_at", 1).to_list(500)
    runs = await db.ai_runs.find({"conversation_id": cid}, {"_id": 0, "trace.raw": 0}).sort("created_at", -1).to_list(30)
    bookings = await db.reservations.find({"conversation_id": cid}, {"_id": 0}).sort("start_local", -1).to_list(50)
    if conv.get("unread"):
        await db.conversations.update_one({"id": cid}, {"$set": {"unread": 0}})
    return {"conversation": clean(conv), "messages": clean(msgs), "ai_runs": clean(runs), "bookings": clean(bookings),
            "in_window": cs.in_window(conv)}


@router.post("/{cid}/take")
async def take(cid: str, member=Depends(staff)):
    conv = await cs.set_status(cid, cs.HUMAN_ACTIVE, actor=actor_of(member), reason="менеджер забрал диалог")
    if not conv:
        raise HTTPException(404, "Не найдено")
    await db.conversations.update_one({"id": cid}, {"$set": {"assignee": actor_of(member)}})
    return clean(conv)


@router.post("/{cid}/pause")
async def pause(cid: str, member=Depends(staff)):
    conv = await cs.set_status(cid, cs.WAITING_HUMAN, actor=actor_of(member), reason="AI приостановлен вручную")
    if not conv:
        raise HTTPException(404, "Не найдено")
    return clean(conv)


@router.post("/{cid}/resume")
async def resume(cid: str, member=Depends(staff)):
    conv = await cs.set_status(cid, cs.AUTO, actor=actor_of(member), reason="менеджер вернул диалог AI")
    if not conv:
        raise HTTPException(404, "Не найдено")
    await db.conversations.update_one({"id": cid}, {"$set": {"assignee": None, "booking_draft": {}, "offered": None}})
    return clean(conv)
