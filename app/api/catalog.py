from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import canoeing_read, canoeing_write
from app.db.session import get_db
from app.models.canoeing import Category, Regulation, ResultType, SuiteEvent
from app.schemas.canoeing import (
    CategoryCreate,
    CategoryRead,
    RegulationCreate,
    RegulationRead,
    ResultTypeCreate,
    ResultTypeRead,
    SuiteEventCreate,
    SuiteEventRead,
)

router = APIRouter(tags=["canoeing-catalogo"])


@router.get("/suite-events", response_model=list[SuiteEventRead])
async def list_suite_events(
    _: Annotated[dict, Depends(canoeing_read)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    r = await db.execute(select(SuiteEvent).order_by(SuiteEvent.starts_on.desc()))
    return list(r.scalars().all())


@router.post("/suite-events", response_model=SuiteEventRead, status_code=status.HTTP_201_CREATED)
async def create_suite_event(
    body: SuiteEventCreate,
    _: Annotated[dict, Depends(canoeing_write)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    e = SuiteEvent(**body.model_dump())
    db.add(e)
    await db.commit()
    await db.refresh(e)
    return e


@router.get("/categories", response_model=list[CategoryRead])
async def list_categories(
    _: Annotated[dict, Depends(canoeing_read)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    r = await db.execute(select(Category).order_by(Category.sort_order, Category.label))
    return list(r.scalars().all())


@router.post("/categories", response_model=CategoryRead, status_code=status.HTTP_201_CREATED)
async def create_category(
    body: CategoryCreate,
    _: Annotated[dict, Depends(canoeing_write)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    c = Category(**body.model_dump())
    db.add(c)
    await db.commit()
    await db.refresh(c)
    return c


@router.get("/regulations", response_model=list[RegulationRead])
async def list_regulations(
    _: Annotated[dict, Depends(canoeing_read)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    r = await db.execute(select(Regulation).order_by(Regulation.name))
    return list(r.scalars().all())


@router.post("/regulations", response_model=RegulationRead, status_code=status.HTTP_201_CREATED)
async def create_regulation(
    body: RegulationCreate,
    _: Annotated[dict, Depends(canoeing_write)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    reg = Regulation(**body.model_dump())
    db.add(reg)
    await db.commit()
    await db.refresh(reg)
    return reg


@router.get("/result-types", response_model=list[ResultTypeRead])
async def list_result_types(
    _: Annotated[dict, Depends(canoeing_read)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    r = await db.execute(select(ResultType).order_by(ResultType.label))
    return list(r.scalars().all())


@router.post("/result-types", response_model=ResultTypeRead, status_code=status.HTTP_201_CREATED)
async def create_result_type(
    body: ResultTypeCreate,
    _: Annotated[dict, Depends(canoeing_write)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    rt = ResultType(**body.model_dump())
    db.add(rt)
    await db.commit()
    await db.refresh(rt)
    return rt
