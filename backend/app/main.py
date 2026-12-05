"""Krishimitra Crop Health Agent API (skeleton)."""

import logging

import psycopg
from fastapi import FastAPI

from app.config import get_settings

logger = logging.getLogger(__name__)

app = FastAPI(title="Krishimitra Crop Health Agent")


def database_is_up() -> bool:
    try:
        with psycopg.connect(get_settings().database_url, connect_timeout=2) as conn:
            conn.execute("SELECT 1")
    except psycopg.Error:
        logger.warning("Database check failed", exc_info=True)
        return False
    return True


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "db": "ok" if database_is_up() else "down"}
