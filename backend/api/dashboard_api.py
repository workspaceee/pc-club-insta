"""Обзор, журнал событий, текущий пользователь и доступы к панели."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from api.deps import IN_ENV, RANK, ROLES, actor_of, admin_only, current_member, effective_role, staff
from core.audit import audit
from core.db import db
from core.utils import clean
from services import settings_store
from services.bookings import service as bk
from services.conversations import service as cs

router = APIRouter(prefix="/api")


@router.get("/me")
async def me(member=Depends(current_member)):
    return clean(member)


@router.get("/dashboard")
async def dashboard(_=Depends(staff)):
    rules = await settings_store.get("booking_rules")
    tz_now = bk.club_now(rules["timezone"])
    today = tz_now.strftime("%Y-%m-%d")
    day_start_utc = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    cats = await db.resource_categories.find({"active": True}, {"_id": 0}).sort("sort", 1).to_list(100)
    now_s = bk.fmt(tz_now)
    now_e = bk.fmt(tz_now + timedelta(minutes=1))
    occupancy = []
    for c in cats:
        used = bk.peak_usage(await bk.overlapping(c["id"], now_s, now_e), now_s, now_e)
        occupancy.append({"id": c["id"], "name": c["name"], "capacity": c["capacity"], "used": used})
    days = []
    for i in range(6, -1, -1):
        d0 = day_start_utc - timedelta(days=i)
        d1 = d0 + timedelta(days=1)
        runs = await db.ai_runs.find({"created_at": {"$gte": d0, "$lt": d1}}, {"_id": 0, "outcome.kind": 1}).to_list(5000)
        kinds = [r["outcome"]["kind"] for r in runs]
        days.append({"date": d0.strftime("%Y-%m-%d"), "auto": sum(k in ("reply", "clarify", "booking", "unavailable") for k in kinds),
                     "handoff": kinds.count("handoff"), "bookings": kinds.count("booking")})
    today_bookings = await db.reservations.find({"start_local": {"$gte": f"{today}T00:00", "$lt": f"{today}T23:59"},
                                                 "status": {"$in": bk.ACTIVE_STATUSES}}, {"_id": 0}).sort("start_local", 1).to_list(500)
    upcoming = await db.reservations.find({"end_local": {"$gt": now_s}, "status": {"$in": bk.ACTIVE_STATUSES}}, {"_id": 0}).sort("start_local", 1).to_list(8)
    waiting = await db.conversations.find({"status": {"$in": [cs.WAITING_HUMAN, cs.HUMAN_ACTIVE]}}, {"_id": 0}).sort("last_message_at", -1).to_list(8)
    inbound_today = await db.messages.count_documents({"direction": "in", "created_at": {"$gte": day_start_utc}})
    ig = await settings_store.get("instagram")
    tgs = await settings_store.get("telegram")
    ai = await settings_store.get("ai")
    business = await settings_store.get("business")
    t = days[-1]
    total = t["auto"] + t["handoff"]
    return {
        "now_local": now_s, "today": today,
        "kpi": {"inbound_today": inbound_today, "auto_today": t["auto"], "handoff_today": t["handoff"],
                "automation_rate": round(t["auto"] / total * 100) if total else 0,
                "bookings_today": len(today_bookings), "seats_today": sum(b["quantity"] for b in today_bookings),
                "waiting": await db.conversations.count_documents({"status": cs.WAITING_HUMAN}),
                "human_active": await db.conversations.count_documents({"status": cs.HUMAN_ACTIVE}),
                "conversations": await db.conversations.count_documents({})},
        "days": days, "occupancy": occupancy, "upcoming": clean(upcoming), "attention": clean(waiting),
        "integrations": {"instagram": bool(ig.get("connected")), "instagram_user": ig.get("username", ""),
                         "telegram": bool(tgs.get("bot_token_enc") and tgs.get("chat_id")),
                         "llm_provider": ai["llm"]["provider"], "llm_model": ai["llm"]["model"],
                         "auto_reply": ai.get("auto_reply_enabled", True)},
        "manager_name": ai.get("manager_name"), "club_name": business.get("club_name") or business.get("business_name"),
        "business_is_sample": business.get("is_sample", False),
    }


@router.get("/audit")
async def audit_log(kind: str = "", limit: int = 200, _=Depends(admin_only)):
    q = {"kind": {"$regex": f"^{kind}"}} if kind else {}
    return clean(await db.audit_events.find(q, {"_id": 0}).sort("created_at", -1).to_list(min(limit, 500)))


@router.get("/users")
async def list_users(admin: dict = Depends(admin_only)):
    people = await db.users.find(IN_ENV, {"_id": 0}).sort("created_at", 1).to_list(1000)
    return {"roles": [r for r in ROLES if RANK[r] <= RANK[admin["role"]]],
            "users": clean([{**p, "role": effective_role(p.get("role"))} for p in people])}


class RoleIn(BaseModel):
    role: str


@router.patch("/users/{user_id}/role")
async def set_role(user_id: str, body: RoleIn, admin: dict = Depends(admin_only)):
    if body.role not in ROLES or RANK[body.role] > RANK[admin["role"]]:
        raise HTTPException(status_code=403, detail="Not allowed")
    target = await db.users.find_one({"user_id": user_id, **IN_ENV}, {"_id": 0})
    if target is None:
        raise HTTPException(status_code=404, detail="Not found")
    if (effective_role(target.get("role")) == "admin" and body.role != "admin"
            and await db.users.count_documents({"role": "admin", **IN_ENV}) <= 1):
        raise HTTPException(status_code=409, detail="Должен остаться хотя бы один администратор")
    await db.users.update_one({"user_id": user_id}, {"$set": {"role": body.role}})
    await audit("users.role", f"Роль {target.get('email') or user_id} → {body.role}", actor=actor_of(admin))
    return {"user_id": user_id, "role": body.role}
