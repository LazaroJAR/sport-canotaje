"""Servicio deportivo: canotaje — piraguistas (deportistas)"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from app.api import router as api_router
from app.db.base import Base
from app.db.session import engine
from app.models import (  # noqa: F401 — metadatos
    AthleteMirror,
    Race,
    RaceEntry,
    Category,
    Paddler,
    Regulation,
    ResultType,
    SuiteEvent,
    RaceSplit,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    async with engine.begin() as conn:
        await conn.execute(text("CREATE SCHEMA IF NOT EXISTS deportistas"))
        await conn.execute(text("CREATE SCHEMA IF NOT EXISTS canoeing"))
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


app = FastAPI(
    title="Suite Deportiva Cuba — Canotaje",
    description="Atletas (deportistas), eventos y estadísticas.",
    version="0.1.0",
    lifespan=lifespan,
)
app.include_router(api_router, prefix="")


@app.get("/health")
def health():
    return {"service": "sport-canoeing", "sport": "canoeing", "status": "ok"}
