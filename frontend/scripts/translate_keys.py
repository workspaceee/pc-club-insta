"""Translates keys_front.json / keys_back.json to English with the Emergent LLM key.
Keeps existing translations; run again to fill only new keys.
cd /app/backend && python ../frontend/scripts/translate_keys.py"""
import asyncio
import json
import os
import pathlib
import re
import uuid

from dotenv import load_dotenv
from emergentintegrations.llm.chat import LlmChat, UserMessage

load_dotenv("/app/backend/.env")
S = pathlib.Path("/app/frontend/scripts")
JOBS = [(S / "keys_front.json", pathlib.Path("/app/frontend/src/lib/en.json")),
        (S / "keys_back.json", pathlib.Path("/app/backend/core/i18n_en.json"))]
SYSTEM = (
    "You translate the user interface of an admin panel for a computer (PC gaming) club. The panel's AI administrator answers "
    "clients in Instagram Direct, books seats, and hands chats over to human managers via Telegram. Translate each Russian string "
    "into short, natural, professional UI English (US). Rules: keep placeholders like {0}, {1} and {manager_name} exactly; keep "
    "leading/trailing spaces and punctuation style; keep brand words AI, Instagram, Direct, Telegram, Meta, OpenRouter, Emergent, "
    "App ID, App Secret, Verify token, Callback URL; Russian «quotes» become \"quotes\"; '₽' stays; 'ч' as hour unit -> 'h', 'мин' -> 'min'; "
    "'бронь' -> 'booking'; 'диалог' -> 'conversation'; 'менеджер/сотрудник' -> 'manager/staff'; 'Мозг' (settings section) -> 'Brain'. "
    "Fragments (partial sentences) must stay fragments that read correctly when joined. "
    'Return ONLY a JSON object mapping each original string to its translation.')


async def batch(keys: list[str], sem: asyncio.Semaphore) -> dict:
    async with sem:
        for attempt in range(3):
            try:
                chat = LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=uuid.uuid4().hex, system_message=SYSTEM).with_model("openai", "gpt-4.1")
                raw = await chat.send_message(UserMessage(text=json.dumps(keys, ensure_ascii=False)))
                m = re.search(r"\{.*\}", raw, re.S)
                data = json.loads(m.group(0))
                return {k: v for k, v in data.items() if k in keys and isinstance(v, str) and v.strip()}
            except Exception as exc:  # retry on malformed output / network
                print("retry", attempt, exc)
        return {}


async def main():
    sem = asyncio.Semaphore(1)
    for src, dst in JOBS:
        keys = json.loads(src.read_text())
        have = json.loads(dst.read_text()) if dst.exists() else {}
        todo = [k for k in keys if k not in have]
        parts = [todo[i:i + 40] for i in range(0, len(todo), 40)]
        results = await asyncio.gather(*(batch(p, sem) for p in parts))
        for r in results:
            have.update(r)
        missing = [k for k in keys if k not in have]
        out = {k: have[k] for k in keys if k in have}
        dst.write_text(json.dumps(out, ensure_ascii=False, indent=1))
        print(dst.name, len(out), "missing", len(missing))


asyncio.run(main())
