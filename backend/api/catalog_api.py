"""Категории ресурсов (ёмкость) и тарифы/услуги."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from api.deps import actor_of, admin_only, staff
from core.audit import audit
from core.db import db
from core.utils import clean, new_id, now_utc

router = APIRouter(prefix="/api")


class CategoryIn(BaseModel):
    name: str
    name_en: str = ""  # name on the English receipt picture ("PC General")
    capacity: int = Field(ge=0, le=1000)
    description: str = ""
    kind: str = "pc"  # pc | room | console | other
    active: bool = True
    sort: int = 0


class TariffIn(BaseModel):
    name: str
    kind: str = "tariff"  # tariff | package | service | promo
    category_id: Optional[str] = None
    price: float = Field(ge=0)
    unit: str = "hour"  # hour | package | session | item
    duration_minutes: Optional[int] = None
    conditions: str = ""
    time_from: str = ""  # HH:MM — the tariff applies only from this time of day (empty = any time)
    time_to: str = ""    # HH:MM — until this time; earlier than time_from = past midnight (15:00–06:00)
    active: bool = True
    sort: int = 0

    @field_validator("time_from", "time_to")
    @classmethod
    def _hhmm(cls, v: str) -> str:
        v = (v or "").strip()
        if not v:
            return ""
        try:
            h, m = v.split(":")
            if not (0 <= int(h) <= 24 and 0 <= int(m) < 60):
                raise ValueError
        except ValueError:
            raise ValueError("Время в формате ЧЧ:ММ")
        return f"{int(h) % 24:02d}:{int(m):02d}"


@router.get("/categories")
async def list_categories(_=Depends(staff)):
    return clean(await db.resource_categories.find({"deleted": {"$ne": True}}, {"_id": 0}).sort("sort", 1).to_list(200))


@router.post("/categories")
async def create_category(body: CategoryIn, member=Depends(admin_only)):
    if not body.name.strip():
        raise HTTPException(422, "Укажите название")
    doc = {"id": new_id(), **body.model_dump(), "created_at": now_utc(), "updated_at": now_utc()}
    await db.resource_categories.insert_one(doc)
    await audit("category.create", f"Категория «{body.name}» ({body.capacity} мест)", actor=actor_of(member))
    return clean(doc)


@router.put("/categories/{cid}")
async def update_category(cid: str, body: CategoryIn, member=Depends(admin_only)):
    doc = await db.resource_categories.find_one_and_update({"id": cid}, {"$set": {**body.model_dump(), "updated_at": now_utc()}},
                                                           projection={"_id": 0}, return_document=True)
    if not doc:
        raise HTTPException(404, "Не найдено")
    await db.tariffs.update_many({"category_id": cid}, {"$set": {"category_name": body.name}})
    await audit("category.update", f"Категория «{body.name}»: {body.capacity} мест, {'активна' if body.active else 'выключена'}", actor=actor_of(member))
    return clean(doc)


@router.delete("/categories/{cid}")
async def delete_category(cid: str, member=Depends(admin_only)):
    doc = await db.resource_categories.find_one({"id": cid}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "Не найдено")
    await db.resource_categories.update_one({"id": cid}, {"$set": {"deleted": True, "active": False, "updated_at": now_utc()}})
    await audit("category.delete", f"Удалена категория «{doc['name']}»", actor=actor_of(member))
    return {"ok": True}


async def _cat_name(cid):
    if not cid:
        return ""
    c = await db.resource_categories.find_one({"id": cid}, {"_id": 0, "name": 1})
    if not c:
        raise HTTPException(422, "Категория не найдена")
    return c["name"]


@router.get("/tariffs")
async def list_tariffs(_=Depends(staff)):
    return clean(await db.tariffs.find({"deleted": {"$ne": True}}, {"_id": 0}).sort([("sort", 1), ("created_at", 1)]).to_list(500))


@router.post("/tariffs")
async def create_tariff(body: TariffIn, member=Depends(admin_only)):
    if not body.name.strip():
        raise HTTPException(422, "Укажите название")
    doc = {"id": new_id(), **body.model_dump(), "category_name": await _cat_name(body.category_id),
           "created_at": now_utc(), "updated_at": now_utc()}
    await db.tariffs.insert_one(doc)
    await audit("tariff.create", f"Тариф «{body.name}» — {body.price:g}", actor=actor_of(member))
    return clean(doc)


@router.put("/tariffs/{tid}")
async def update_tariff(tid: str, body: TariffIn, member=Depends(admin_only)):
    doc = await db.tariffs.find_one_and_update({"id": tid}, {"$set": {**body.model_dump(), "category_name": await _cat_name(body.category_id),
                                                                    "updated_at": now_utc()}}, projection={"_id": 0}, return_document=True)
    if not doc:
        raise HTTPException(404, "Не найдено")
    await audit("tariff.update", f"Тариф «{body.name}» — {body.price:g}", actor=actor_of(member))
    return clean(doc)


@router.delete("/tariffs/{tid}")
async def delete_tariff(tid: str, member=Depends(admin_only)):
    doc = await db.tariffs.find_one({"id": tid}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "Не найдено")
    await db.tariffs.update_one({"id": tid}, {"$set": {"deleted": True, "active": False, "updated_at": now_utc()}})
    await audit("tariff.delete", f"Удалён тариф «{doc['name']}»", actor=actor_of(member))
    return {"ok": True}
