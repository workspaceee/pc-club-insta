"""RAG as an application layer: chunks of the business knowledge are stored in
the main database and ranked with BM25 over lightly-stemmed tokens (RU/EN).
No separate vector database is required (per the spec). The interface
`search(query, k)` can later be backed by pgvector without touching callers.
"""
import math
import re
from collections import Counter

from core.db import db
from core.utils import new_id, now_utc

_WORD = re.compile(r"[a-zA-Zа-яА-ЯёЁ0-9]+")
_RU_ENDINGS = sorted([
    "иями", "ями", "ами", "ого", "ему", "ому", "ыми", "ими", "ейш", "ией", "иях", "ами",
    "ая", "яя", "ое", "ее", "ые", "ие", "ой", "ей", "ый", "ий", "ом", "ем", "ам", "ям", "ах", "ях",
    "ов", "ев", "ую", "юю", "ит", "ет", "ут", "ют", "ат", "ят", "ил", "ыл", "ть", "ти", "ешь",
    "а", "я", "о", "е", "ы", "и", "у", "ю", "ь", "й",
], key=len, reverse=True)
_STOP = {"и", "в", "во", "на", "с", "со", "по", "за", "у", "к", "ко", "из", "для", "о", "об", "а", "но", "или",
         "не", "да", "ли", "же", "бы", "то", "это", "как", "что", "а", "мне", "вы", "вас", "увас", "есть",
         "the", "a", "an", "of", "to", "is", "and", "or", "in", "on", "for", "do", "you"}


def stem(word: str) -> str:
    w = word.lower().replace("ё", "е")
    if len(w) <= 4 or not re.match(r"[а-я]", w):
        return w[:8]
    for end in _RU_ENDINGS:
        if w.endswith(end) and len(w) - len(end) >= 3:
            w = w[: -len(end)]
            break
    return w[:7]


def tokenize(text: str) -> list[str]:
    return [stem(t) for t in _WORD.findall(text or "") if t.lower() not in _STOP]


def chunk_text(text: str, size: int = 700) -> list[str]:
    paras = [p.strip() for p in re.split(r"\n\s*\n|\r\n\r\n", text or "") if p.strip()]
    chunks, buf = [], ""
    for p in paras:
        if len(p) > size:
            for i in range(0, len(p), size):
                if buf:
                    chunks.append(buf)
                    buf = ""
                chunks.append(p[i:i + size])
            continue
        if len(buf) + len(p) + 2 > size and buf:
            chunks.append(buf)
            buf = p
        else:
            buf = f"{buf}\n\n{p}" if buf else p
    if buf:
        chunks.append(buf)
    return chunks or ([text.strip()] if text and text.strip() else [])


async def reindex_item(item: dict) -> int:
    await db.knowledge_chunks.delete_many({"item_id": item["id"]})
    if not item.get("active", True):
        return 0
    header = item.get("title", "")
    body = item.get("content", "")
    if item.get("kind") == "faq":
        pieces = [f"Вопрос: {header}\nОтвет: {body}"]
    else:
        pieces = [f"{header}\n{c}" if header else c for c in chunk_text(body)]
    docs = []
    for i, text in enumerate(pieces):
        toks = tokenize(text)
        docs.append({"id": new_id(), "item_id": item["id"], "title": header, "kind": item.get("kind", "info"),
                     "position": i, "text": text, "tokens": toks, "length": len(toks), "created_at": now_utc()})
    if docs:
        await db.knowledge_chunks.insert_many(docs)
    return len(docs)


async def search(query: str, k: int = 5, min_score: float = 0.35) -> list[dict]:
    q = [t for t in tokenize(query) if t]
    if not q:
        return []
    chunks = await db.knowledge_chunks.find({}, {"_id": 0, "tokens": 1, "text": 1, "item_id": 1, "title": 1, "kind": 1, "length": 1}).to_list(5000)
    if not chunks:
        return []
    n = len(chunks)
    avgdl = sum(c["length"] for c in chunks) / n or 1
    df = Counter()
    for c in chunks:
        for t in set(c["tokens"]):
            df[t] += 1
    k1, b = 1.4, 0.75
    scored = []
    for c in chunks:
        tf = Counter(c["tokens"])
        score = 0.0
        for t in set(q):
            if t not in tf:
                continue
            idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
            f = tf[t]
            score += idf * (f * (k1 + 1)) / (f + k1 * (1 - b + b * c["length"] / avgdl))
        if score >= min_score:
            scored.append((score, c))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [{"item_id": c["item_id"], "title": c["title"], "kind": c["kind"], "text": c["text"], "score": round(s, 3)}
            for s, c in scored[:k]]
