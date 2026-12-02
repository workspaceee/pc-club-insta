"""Panel access: Clerk identity + roles stored in the app DB.
admin   — everything incl. settings, integrations, users
manager — dashboard, dialogs, bookings, test chat
pending — signed up, waiting for an admin to grant access
First admin: ADMIN_EMAIL (verified) or, if it is not set, the first person to sign in.
"""
import os

import requests
from fastapi import Depends, HTTPException
from pymongo import ReturnDocument

from clerk_auth import require_user
from core.db import db
from core.utils import now_utc

ROLES = ["admin", "manager", "pending"]
DEFAULT_ROLE = "pending"
RETIRED_ROLES: dict[str, str] = {}
RANK = {r: len(ROLES) - i for i, r in enumerate(ROLES)}
ENV = "live" if os.environ.get("CLERK_PUBLISHABLE_KEY", "").startswith("pk_live_") else "preview"
IN_ENV = {"env": {"$in": [ENV, None]}}


def effective_role(role) -> str:
    role = RETIRED_ROLES.get(role, role)
    return role if role in ROLES else DEFAULT_ROLE


def _clerk_user(user_id: str) -> dict:
    r = requests.get(f"https://api.clerk.com/v1/users/{user_id}", timeout=10,
                     headers={"Authorization": f"Bearer {os.environ['CLERK_SECRET_KEY']}", "User-Agent": "emergent-app"})
    r.raise_for_status()
    return r.json()


async def _initial_role(info: dict) -> str:
    admins = {e.strip().lower() for e in os.environ.get("ADMIN_EMAIL", "").split(",") if e.strip()}
    verified = [e["email_address"].lower() for e in info.get("email_addresses", [])
                if (e.get("verification") or {}).get("status") == "verified"]
    if admins:
        return "admin" if any(e in admins for e in verified) else DEFAULT_ROLE
    has_admin = await db.users.count_documents({"role": "admin", **IN_ENV})
    return "admin" if not has_admin and verified else DEFAULT_ROLE


async def current_member(user: dict = Depends(require_user)) -> dict:
    uid = user["user_id"]
    member = await db.users.find_one({"user_id": uid}, {"_id": 0})
    if member is None or not member.get("role"):
        info = _clerk_user(uid)
        role = await _initial_role(info)
        emails = info.get("email_addresses") or []
        email = emails[0]["email_address"] if emails else ""
        name = " ".join(filter(None, [info.get("first_name"), info.get("last_name")])) or email.split("@")[0]
        await db.users.update_one({"user_id": uid, "role": {"$in": [None, ""]}}, {"$set": {"role": role}})
        member = await db.users.find_one_and_update(
            {"user_id": uid}, {"$setOnInsert": {"user_id": uid, "role": role, "email": email, "name": name, "created_at": now_utc()}},
            upsert=True, projection={"_id": 0}, return_document=ReturnDocument.AFTER)
    if member.get("env") != ENV:
        await db.users.update_one({"user_id": uid}, {"$set": {"env": ENV}})
    return {**member, "env": ENV, "role": effective_role(member["role"])}


def require_role(*roles: str):
    async def check(member: dict = Depends(current_member)) -> dict:
        if member["role"] not in roles:
            raise HTTPException(status_code=403, detail="Недостаточно прав")
        return member
    return check


staff = require_role("admin", "manager")
admin_only = require_role("admin")


def actor_of(member: dict) -> str:
    return member.get("email") or member.get("user_id", "user")
