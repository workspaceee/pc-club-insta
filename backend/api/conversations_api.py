"""Диалоги: просмотр, причины передачи, ручной режим и возобновление AI."""
from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel, Field

from api.deps import actor_of, staff
from core.db import db
from core.audit import audit
from core.utils import clean, now_utc
from tasks.queue import enqueue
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


class ReplyIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


@router.post("/{cid}/reply")
async def manual_reply(cid: str, body: ReplyIn, member=Depends(staff)):
    """Staff answer the client from the panel. AI is paused for the dialog until someone returns it."""
    conv = await db.conversations.find_one({"id": cid}, {"_id": 0})
    if not conv:
        raise HTTPException(404, "Не найдено")
    if conv["channel"] == "instagram" and not cs.in_window(conv):
        raise HTTPException(409, "Прошло больше 24 часов с последнего сообщения клиента — Instagram не даёт ответить. Дождитесь, пока клиент напишет.")
    who = actor_of(member)
    if conv["status"] != cs.HUMAN_ACTIVE:
        conv = await cs.set_status(cid, cs.HUMAN_ACTIVE, actor=who, reason="менеджер ответил из панели")
    await db.conversations.update_one({"id": cid}, {"$set": {"assignee": who, "unread": 0}})
    msg = await cs.queue_outbound(conv, body.text.strip(), sender="human", kind="manual", meta={"by": who})
    await audit("conversation.reply", "Менеджер ответил клиенту из панели", actor=who, details={"conversation_id": cid})
    return clean(msg)


class ResumeIn(BaseModel):
    answer_pending: bool = False


@router.post("/{cid}/resume")
async def resume(cid: str, body: ResumeIn | None = Body(default=None), member=Depends(staff)):
    """Return the dialog to AI. With answer_pending=true AI also answers client messages that came in after the last reply."""
    conv = await db.conversations.find_one({"id": cid}, {"_id": 0})
    if not conv:
        raise HTTPException(404, "Не найдено")
    pending_ids: list[str] = []
    if body and body.answer_pending:
        last_out = await db.messages.find_one({"conversation_id": cid, "direction": "out"}, {"_id": 0, "created_at": 1}, sort=[("created_at", -1)])
        q = {"conversation_id": cid, "direction": "in", "processing": {"$in": ["skipped", "pending"]}}
        if last_out:
            q["created_at"] = {"$gt": last_out["created_at"]}
        pending_ids = [m["id"] for m in await db.messages.find(q, {"_id": 0, "id": 1}).to_list(50)]
    conv = await cs.set_status(cid, cs.AUTO, actor=actor_of(member), reason="менеджер вернул диалог AI")
    await db.conversations.update_one({"id": cid}, {"$set": {"assignee": None, "offered": None}})
    if pending_ids:
        await db.messages.update_many({"id": {"$in": pending_ids}}, {"$set": {"processing": "pending"}, "$unset": {"skip_reason": ""}})
        await enqueue("process_conversation", {"conversation_id": cid}, dedupe_key=f"resume:{cid}:{now_utc().isoformat()}")
    return {**clean(conv), "answering": len(pending_ids)}
