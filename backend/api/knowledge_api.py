"""База знаний: поля + загрузка документов; хранение в основной БД, RAG-поиск."""
import io

from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from api.deps import actor_of, admin_only, staff
from core.audit import audit
from core.db import db
from core.utils import clean, new_id, now_utc
from services.knowledge import rag

router = APIRouter(prefix="/api/knowledge")
KINDS = ["faq", "rules", "info", "document", "promo"]


class ItemIn(BaseModel):
    title: str
    content: str
    kind: str = "info"
    tags: list[str] = []
    active: bool = True


@router.get("")
async def list_items(q: str = "", kind: str = "", _=Depends(staff)):
    query: dict = {"deleted": {"$ne": True}}
    if kind:
        query["kind"] = kind
    if q:
        query["$or"] = [{"title": {"$regex": q, "$options": "i"}}, {"content": {"$regex": q, "$options": "i"}}]
    items = await db.knowledge_items.find(query, {"_id": 0}).sort("updated_at", -1).to_list(1000)
    for it in items:
        it["chunks"] = await db.knowledge_chunks.count_documents({"item_id": it["id"]})
    return clean(items)


@router.post("")
async def create_item(body: ItemIn, member=Depends(admin_only)):
    if body.kind not in KINDS:
        raise HTTPException(422, "Неизвестный тип")
    if not body.title.strip() or not body.content.strip():
        raise HTTPException(422, "Заполните заголовок и текст")
    doc = {"id": new_id(), **body.model_dump(), "source": "manual", "created_at": now_utc(), "updated_at": now_utc()}
    await db.knowledge_items.insert_one(doc)
    await rag.reindex_item(doc)
    await audit("knowledge.create", f"Добавлен материал «{body.title}»", actor=actor_of(member))
    return clean(doc)


@router.put("/{item_id}")
async def update_item(item_id: str, body: ItemIn, member=Depends(admin_only)):
    doc = await db.knowledge_items.find_one_and_update({"id": item_id}, {"$set": {**body.model_dump(), "updated_at": now_utc()}},
                                                       projection={"_id": 0}, return_document=True)
    if not doc:
        raise HTTPException(404, "Не найдено")
    await rag.reindex_item(doc)
    await audit("knowledge.update", f"Изменён материал «{body.title}»", actor=actor_of(member))
    return clean(doc)


@router.delete("/{item_id}")
async def delete_item(item_id: str, member=Depends(admin_only)):
    doc = await db.knowledge_items.find_one({"id": item_id}, {"_id": 0, "title": 1})
    if not doc:
        raise HTTPException(404, "Не найдено")
    # soft delete: the item stays in the DB (recoverable), only its search index is dropped
    await db.knowledge_items.update_one({"id": item_id}, {"$set": {"deleted": True, "active": False, "updated_at": now_utc()}})
    await rag.reindex_item({"id": item_id, "active": False})
    await audit("knowledge.delete", f"Удалён материал «{doc['title']}»", actor=actor_of(member))
    return {"ok": True}


def _extract(name: str, data: bytes) -> str:
    low = name.lower()
    if low.endswith((".txt", ".md", ".csv")):
        for enc in ("utf-8", "cp1251"):
            try:
                return data.decode(enc)
            except UnicodeDecodeError:
                continue
        return data.decode("utf-8", "ignore")
    if low.endswith(".pdf"):
        from pypdf import PdfReader
        return "\n\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(data)).pages)
    if low.endswith(".docx"):
        import docx
        return "\n\n".join(p.text for p in docx.Document(io.BytesIO(data)).paragraphs if p.text.strip())
    raise HTTPException(415, "Поддерживаются .txt, .md, .csv, .pdf, .docx")


@router.post("/upload")
async def upload(file: UploadFile = File(...), kind: str = Form("document"), title: str = Form(""), member=Depends(admin_only)):
    data = await file.read()
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(413, "Файл больше 5 МБ")
    text = _extract(file.filename or "file.txt", data).strip()
    if not text:
        raise HTTPException(422, "В файле не найден текст")
    doc = {"id": new_id(), "title": title.strip() or (file.filename or "Документ"), "content": text[:200_000],
           "kind": kind if kind in KINDS else "document", "tags": [], "active": True, "source": "upload",
           "filename": file.filename, "created_at": now_utc(), "updated_at": now_utc()}
    await db.knowledge_items.insert_one(doc)
    chunks = await rag.reindex_item(doc)
    await audit("knowledge.upload", f"Загружен документ «{doc['title']}» ({chunks} фрагм.)", actor=actor_of(member))
    return clean({**doc, "chunks": chunks})


@router.post("/search")
async def search(body: dict = Body(...), _=Depends(staff)):
    return await rag.search(body.get("query", ""), k=int(body.get("k", 5)))
