from datetime import datetime, timezone
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import canoeing_read, canoeing_write
from app.db.session import get_db
from app.models import AthleteMirror, Category, Paddler
from app.schemas.canoeing import PaddlerDeportistaCreate, PaddlerRead

router = APIRouter(prefix="/paddlers", tags=["canoeing-palistas"])


def _nombre_completo(a: AthleteMirror) -> str:
    parts = [a.primer_nombre, a.segundo_nombre, a.primer_apellido, a.segundo_apellido]
    return " ".join(p for p in parts if p)


def _to_read(p: Paddler, a: AthleteMirror) -> PaddlerRead:
    return PaddlerRead(
        id=p.id,
        athlete_id=p.athlete_id,
        nickname=p.nickname,
        category_id=p.category_id,
        paddling_side=p.paddling_side,
        personal_best_ms=p.personal_best_ms,
        active=p.active,
        primer_nombre=a.primer_nombre,
        primer_apellido=a.primer_apellido,
        segundo_nombre=a.segundo_nombre,
        segundo_apellido=a.segundo_apellido,
        nombre_completo=_nombre_completo(a),
        documento_identidad=a.documento_identidad,
    )


@router.get("", response_model=list[PaddlerRead])
async def list_paddlers(
    _: Annotated[dict, Depends(canoeing_read)],
    db: Annotated[AsyncSession, Depends(get_db)],
    solo_activos: bool = True,
    buscar: str | None = None,
    category_id: UUID | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
):
    q = select(Paddler, AthleteMirror).join(AthleteMirror, Paddler.athlete_id == AthleteMirror.id)
    if solo_activos:
        q = q.where(Paddler.active.is_(True), AthleteMirror.activo.is_(True))
    if category_id:
        q = q.where(Paddler.category_id == category_id)
    if buscar and buscar.strip():
        pat = f"%{buscar.strip()}%"
        q = q.where(
            or_(
                AthleteMirror.primer_nombre.ilike(pat),
                AthleteMirror.primer_apellido.ilike(pat),
                AthleteMirror.documento_identidad.ilike(pat),
            )
        )
    q = q.order_by(AthleteMirror.primer_apellido, AthleteMirror.primer_nombre).offset(skip).limit(limit)
    r = await db.execute(q)
    return [_to_read(p, a) for p, a in r.all()]


@router.post("", response_model=PaddlerRead, status_code=status.HTTP_201_CREATED)
async def create_paddler_with_athlete(
    body: PaddlerDeportistaCreate,
    _: Annotated[dict, Depends(canoeing_write)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    if body.documento_identidad:
        ex = await db.scalar(
            select(AthleteMirror).where(AthleteMirror.documento_identidad == body.documento_identidad.strip())
        )
        if ex:
            raise HTTPException(status.HTTP_409_CONFLICT, "Documento ya registrado como deportista")

    if body.category_id and not await db.get(Category, body.category_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Categoría no encontrada")

    now = datetime.now(timezone.utc)
    athlete = AthleteMirror(
        primer_nombre=body.primer_nombre.strip(),
        segundo_nombre=body.segundo_nombre.strip() if body.segundo_nombre else None,
        primer_apellido=body.primer_apellido.strip(),
        segundo_apellido=body.segundo_apellido.strip() if body.segundo_apellido else None,
        fecha_nacimiento=body.fecha_nacimiento,
        sexo=str(body.sexo).lower().strip(),
        lateralidad=body.lateralidad,
        documento_identidad=body.documento_identidad.strip() if body.documento_identidad else None,
        deporte_principal="canoeing",
        notas=body.notas,
        activo=True,
        updated_at=now,
    )
    db.add(athlete)
    await db.flush()

    p = Paddler(
        athlete_id=athlete.id,
        nickname=body.nickname.strip() if body.nickname else None,
        category_id=body.category_id,
        paddling_side=body.paddling_side,
        personal_best_ms=body.personal_best_ms,
        active=True,
        updated_at=now,
    )
    db.add(p)
    await db.commit()
    await db.refresh(athlete)
    await db.refresh(p)
    return _to_read(p, athlete)


@router.get("/{paddler_id}", response_model=PaddlerRead)
async def get_paddler(
    paddler_id: UUID,
    _: Annotated[dict, Depends(canoeing_read)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    r = await db.execute(
        select(Paddler, AthleteMirror)
        .join(AthleteMirror, Paddler.athlete_id == AthleteMirror.id)
        .where(Paddler.id == paddler_id)
    )
    row = r.one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Palista no encontrado")
    p, a = row
    return _to_read(p, a)
