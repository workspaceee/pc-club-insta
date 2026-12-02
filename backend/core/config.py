"""Deployment-level configuration (infrastructure only).

Everything that the club owner changes day-to-day lives in the database and is
edited from the admin panel. Only infra values live here (DB URL, encryption key,
public URL). On a VPS these come from docker-compose / .env.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

MONGO_URL = os.environ["MONGO_URL"]
DB_NAME = os.environ["DB_NAME"]
APP_ENCRYPTION_KEY = os.environ.get("APP_ENCRYPTION_KEY", "")
CORS_ORIGINS = os.environ.get("CORS_ORIGINS", "*")
PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "")  # optional override of the public https URL
GRAPH_VERSION = os.environ.get("IG_GRAPH_VERSION", "v27.0")
WORKER_CONCURRENCY = int(os.environ.get("WORKER_CONCURRENCY", "4"))
WORKER_ENABLED = os.environ.get("WORKER_ENABLED", "true").lower() == "true"


def emergent_llm_key() -> str:
    return os.environ.get("EMERGENT_LLM_KEY", "")
