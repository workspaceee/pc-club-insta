"""AI-администратор компьютерного клуба — FastAPI entrypoint."""
import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi import FastAPI  # noqa: E402
from starlette.middleware.cors import CORSMiddleware  # noqa: E402

from core.config import CORS_ORIGINS, WORKER_CONCURRENCY, WORKER_ENABLED  # noqa: E402
from core.db import client, ensure_indexes  # noqa: E402
from core.i18n import EnglishMiddleware  # noqa: E402
from clerk_auth import clerk_router  # noqa: E402
from api import (bookings_api, catalog_api, conversations_api, cron_api, dashboard_api, integrations_api,  # noqa: E402
                 knowledge_api, settings_api, simulator_api, telegram_api)
from seed import seed  # noqa: E402
import tasks.handlers  # noqa: E402,F401  (registers job handlers)
from tasks.queue import Worker  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
for noisy in ("httpx", "LiteLLM", "litellm"):
    logging.getLogger(noisy).setLevel(logging.WARNING)  # never log request URLs that may carry tokens

worker = Worker(WORKER_CONCURRENCY)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await ensure_indexes()
    await seed()
    if WORKER_ENABLED:
        await worker.start()
    yield
    await worker.stop()
    client.close()


app = FastAPI(title="Club AI Admin", lifespan=lifespan)


@app.get("/api/health")
async def health():
    return {"ok": True}


for r in (settings_api, knowledge_api, catalog_api, bookings_api, conversations_api, integrations_api, simulator_api, dashboard_api, cron_api, telegram_api):
    app.include_router(r.router)
app.include_router(clerk_router)

app.add_middleware(EnglishMiddleware)  # X-Lang: en -> system texts in English
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=CORS_ORIGINS.split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)
