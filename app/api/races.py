from datetime import datetime, timezone
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import canoeing_read, canoeing_write
from app.db.session import get_db
from app.models.canoeing import (
    Category,
    Paddler,
    Race,
    RaceEntry,
    RaceSplit,
    Regulation,
    ResultType,
    SuiteEvent,
)
from app.schemas.canoeing import (
    RaceConditionsUpdate,
    RaceCreate,
    RaceEntryCreate,
    RaceEntryRead,
    RaceEntryResultUpdate,
    RaceRead,
    RaceSplitCreate,
    RaceSplitRead,
    RaceStatusUpdate,
)

router = APIRouter(prefix="/races", tags=["canoeing-carreras"])


# ---------------------------------------------------------------- helpers


async def _get_race(db: AsyncSession, race_id: UUID) -> Race:
    race = await db.get(Race, race_id)
    if not race:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Carrera no encontrada")
    return race


async def _get_entry(db: AsyncSession, race_id: UUID, entry_id: UUID) -> RaceEntry:
    e = await db.get(RaceEntry, entry_id)
    if not e or e.race_id != race_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Participación no encontrada")
    return e


def _ensure_not_finished(race: Race) -> None:
    if race.status == "finished":
        raise HTTPException(status.HTTP_409_CONFLICT, "La carrera ya está finalizada")


def _ensure_in_progress(race: Race) -> None:
    if race.status != "in_progress":
        raise HTTPException(status.HTTP_409_CONFLICT, "Solo se registran datos con la carrera en curso")


async def _finalize_race(db: AsyncSession, race: Race, now: datetime) -> None:
    """Calcula puesto, diferencia con el primero y velocidad media; actualiza las mejores marcas personales.

    Los tiempos iguales comparten puesto (empate). Un palista DNS/DNF/DSQ no recibe puesto.
    """
    r = await db.execute(select(RaceEntry).where(RaceEntry.race_id == race.id))
    entries = list(r.scalars().all())
    if any(e.status == "registered" for e in entries):
        raise HTTPException(status.HTTP_409_CONFLICT, "Hay participaciones sin resultado registrado")

    cat = await db.get(Category, race.category_id)
    if cat is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "La carrera no tiene categoría válida")
    for e in entries:
        e.position = None
        e.gap_to_first_ms = None
        e.avg_speed_ms = None
        e.updated_at = now

    ranked = sorted(
        (e for e in entries if e.status == "finished" and e.finish_time_ms is not None),
        key=lambda e: e.finish_time_ms,
    )
    best = ranked[0].finish_time_ms if ranked else None
    prev_time, prev_pos = None, 0
    for idx, e in enumerate(ranked, start=1):
        pos = prev_pos if e.finish_time_ms == prev_time else idx
        e.position = pos
        e.gap_to_first_ms = e.finish_time_ms - best
        e.avg_speed_ms = (Decimal(cat.distance_m) / (Decimal(e.finish_time_ms) / 1000)).quantize(Decimal("0.001"))
        prev_time, prev_pos = e.finish_time_ms, pos

        p = await db.get(Paddler, e.paddler_id)
        if p and p.category_id == race.category_id and (p.personal_best_ms is None or e.finish_time_ms < p.personal_best_ms):
            p.personal_best_ms = e.finish_time_ms
            p.updated_at = now


# ---------------------------------------------------------------- carreras


@router.get("", response_model=list[RaceRead])
async def list_races(
    _: Annotated[dict, Depends(canoeing_read)],
    db: Annotated[AsyncSession, Depends(get_db)],
    status_filter: str | None = None,
    suite_event_id: UUID | None = None,
    category_id: UUID | None = None,
    stage: str | None = None,
):
    q = select(Race).order_by(Race.scheduled_at.desc().nullslast(), Race.created_at.desc())
    if status_filter:
        q = q.where(Race.status == status_filter)
    if suite_event_id:
        q = q.where(Race.suite_event_id == suite_event_id)
    if category_id:
        q = q.where(Race.category_id == category_id)
    if stage:
        q = q.where(Race.stage == stage)
    r = await db.execute(q)
    return list(r.scalars().all())


@router.post("", response_model=RaceRead, status_code=status.HTTP_201_CREATED)
async def create_race(
    body: RaceCreate,
    _: Annotated[dict, Depends(canoeing_write)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    if not await db.get(Regulation, body.regulation_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Reglamento no encontrado")
    if not await db.get(Category, body.category_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Categoría no encontrada")
    if body.suite_event_id and not await db.get(SuiteEvent, body.suite_event_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Evento no encontrado")

    race = Race(**body.model_dump(), status="draft", updated_at=datetime.now(timezone.utc))
    db.add(race)
    await db.commit()
    await db.refresh(race)
    return race


@router.get("/{race_id}", response_model=RaceRead)
async def get_race(
    race_id: UUID,
    _: Annotated[dict, Depends(canoeing_read)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    return await _get_race(db, race_id)


@router.patch("/{race_id}/status", response_model=RaceRead)
async def update_race_status(
    race_id: UUID,
    body: RaceStatusUpdate,
    _: Annotated[dict, Depends(canoeing_write)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    race = await _get_race(db, race_id)
    now = datetime.now(timezone.utc)
    if body.status == "finished":
        await _finalize_race(db, race, now)
    race.status = body.status
    race.updated_at = now
    await db.commit()
    await db.refresh(race)
    return race


@router.patch("/{race_id}/conditions", response_model=RaceRead)
async def update_race_conditions(
    race_id: UUID,
    body: RaceConditionsUpdate,
    _: Annotated[dict, Depends(canoeing_write)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    race = await _get_race(db, race_id)
    race.wind_speed_ms = body.wind_speed_ms
    race.wind_direction = body.wind_direction
    race.water_temp_c = body.water_temp_c
    race.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(race)
    return race


# ---------------------------------------------------------------- participaciones


@router.get("/{race_id}/entries", response_model=list[RaceEntryRead])
async def list_entries(
    race_id: UUID,
    _: Annotated[dict, Depends(canoeing_read)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    await _get_race(db, race_id)
    r = await db.execute(select(RaceEntry).where(RaceEntry.race_id == race_id).order_by(RaceEntry.lane))
    return list(r.scalars().all())


@router.post("/{race_id}/entries", response_model=RaceEntryRead, status_code=status.HTTP_201_CREATED)
async def create_entry(
    race_id: UUID,
    body: RaceEntryCreate,
    _: Annotated[dict, Depends(canoeing_write)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    race = await _get_race(db, race_id)
    _ensure_not_finished(race)
    if not await db.get(Paddler, body.paddler_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Palista no encontrado")
    reg = await db.get(Regulation, race.regulation_id)
    if reg is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "La carrera no tiene reglamento válido")
    if body.lane > reg.lanes_count:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, f"El reglamento permite {reg.lanes_count} carriles"
        )
    if await db.scalar(select(RaceEntry).where(RaceEntry.race_id == race_id, RaceEntry.paddler_id == body.paddler_id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "El palista ya participa en esta carrera")
    if await db.scalar(select(RaceEntry).where(RaceEntry.race_id == race_id, RaceEntry.lane == body.lane)):
        raise HTTPException(status.HTTP_409_CONFLICT, "El carril ya está ocupado")

    now = datetime.now(timezone.utc)
    e = RaceEntry(race_id=race_id, **body.model_dump(), status="registered", updated_at=now)
    db.add(e)
    race.updated_at = now
    await db.commit()
    await db.refresh(e)
    return e


@router.patch("/{race_id}/entries/{entry_id}/result", response_model=RaceEntryRead)
async def update_entry_result(
    race_id: UUID,
    entry_id: UUID,
    body: RaceEntryResultUpdate,
    _: Annotated[dict, Depends(canoeing_write)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    race = await _get_race(db, race_id)
    _ensure_in_progress(race)
    e = await _get_entry(db, race_id, entry_id)
    if body.result_type_id and not await db.get(ResultType, body.result_type_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tipo de resultado no encontrado")
    if body.finish_time_ms is not None:
        last = await db.scalar(
            select(RaceSplit.elapsed_ms)
            .where(RaceSplit.entry_id == entry_id)
            .order_by(RaceSplit.elapsed_ms.desc())
            .limit(1)
        )
        if last is not None and body.finish_time_ms <= last:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, "El tiempo final debe ser mayor que el último parcial"
            )

    e.status = body.status
    e.finish_time_ms = body.finish_time_ms
    e.result_type_id = body.result_type_id
    if "qualified" in body.model_fields_set:
        e.qualified = body.qualified
    e.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(e)
    return e


@router.delete("/{race_id}/entries/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_entry(
    race_id: UUID,
    entry_id: UUID,
    _: Annotated[dict, Depends(canoeing_write)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    race = await _get_race(db, race_id)
    _ensure_not_finished(race)
    e = await _get_entry(db, race_id, entry_id)
    await db.delete(e)
    race.updated_at = datetime.now(timezone.utc)
    await db.commit()
    return None


# ---------------------------------------------------------------- parciales


@router.get("/{race_id}/entries/{entry_id}/splits", response_model=list[RaceSplitRead])
async def list_splits(
    race_id: UUID,
    entry_id: UUID,
    _: Annotated[dict, Depends(canoeing_read)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    await _get_race(db, race_id)
    await _get_entry(db, race_id, entry_id)
    r = await db.execute(select(RaceSplit).where(RaceSplit.entry_id == entry_id).order_by(RaceSplit.checkpoint_m))
    return list(r.scalars().all())


@router.post(
    "/{race_id}/entries/{entry_id}/splits", response_model=RaceSplitRead, status_code=status.HTTP_201_CREATED
)
async def create_split(
    race_id: UUID,
    entry_id: UUID,
    body: RaceSplitCreate,
    _: Annotated[dict, Depends(canoeing_write)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    race = await _get_race(db, race_id)
    _ensure_in_progress(race)
    e = await _get_entry(db, race_id, entry_id)
    reg = await db.get(Regulation, race.regulation_id)
    cat = await db.get(Category, race.category_id)
    if reg is None or cat is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "La carrera no tiene reglamento o categoría válidos")

    allowed = {int(x) for x in reg.split_checkpoints_m.split(",") if x.strip()}
    if body.checkpoint_m not in allowed or body.checkpoint_m >= cat.distance_m:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"Punto de control inválido; permitidos: {reg.split_checkpoints_m} m",
        )
    r = await db.execute(select(RaceSplit).where(RaceSplit.entry_id == entry_id))
    for s in r.scalars().all():
        if s.checkpoint_m == body.checkpoint_m:
            raise HTTPException(status.HTTP_409_CONFLICT, "Ya existe un parcial en ese punto de control")
        if (s.checkpoint_m < body.checkpoint_m and s.elapsed_ms >= body.elapsed_ms) or (
            s.checkpoint_m > body.checkpoint_m and s.elapsed_ms <= body.elapsed_ms
        ):
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, "Los tiempos acumulados deben crecer con la distancia"
            )
    if e.finish_time_ms is not None and body.elapsed_ms >= e.finish_time_ms:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "El parcial debe ser menor que el tiempo final")

    s = RaceSplit(entry_id=entry_id, **body.model_dump())
    db.add(s)
    race.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(s)
    return s


@router.delete("/{race_id}/entries/{entry_id}/splits/{split_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_split(
    race_id: UUID,
    entry_id: UUID,
    split_id: UUID,
    _: Annotated[dict, Depends(canoeing_write)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    race = await _get_race(db, race_id)
    _ensure_not_finished(race)
    await _get_entry(db, race_id, entry_id)
    s = await db.get(RaceSplit, split_id)
    if not s or s.entry_id != entry_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Parcial no encontrado")
    await db.delete(s)
    race.updated_at = datetime.now(timezone.utc)
    await db.commit()
    return None
