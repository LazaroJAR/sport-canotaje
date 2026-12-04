"""Esquema canoeing: eventos, categorías ICF, reglamento, tipología de resultado, palistas, carreras, participaciones y parciales (C1 200 m)."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.db.base import Base

SCHEMA = "canoeing"

# Todos los tiempos se almacenan en milisegundos (enteros): la ICF cronometra a la milésima de segundo.


class SuiteEvent(Base):
    __tablename__ = "suite_events"
    __table_args__ = (
        UniqueConstraint("code", name="uq_canoeing_suite_events_code"),
        {"schema": SCHEMA},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    country_code: Mapped[str] = mapped_column(String(3), nullable=False, default="CUB")
    city: Mapped[str | None] = mapped_column(String(120), nullable=True)
    venue: Mapped[str | None] = mapped_column(String(160), nullable=True)  # campo de regatas
    starts_on: Mapped[date] = mapped_column(Date, nullable=False)
    ends_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    scope: Mapped[str] = mapped_column(String(24), nullable=False, default="national")
    event_kind: Mapped[str] = mapped_column(String(32), nullable=False, default="championship")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Category(Base):
    """Categoría de competencia ICF: clase de bote, distancia, sexo y grupo de edad (p. ej. C1 200 m senior masculino)."""

    __tablename__ = "categories"
    __table_args__ = (
        UniqueConstraint("code", name="uq_canoeing_categories_code"),
        {"schema": SCHEMA},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    boat_class: Mapped[str] = mapped_column(String(8), nullable=False, default="C1")
    distance_m: Mapped[int] = mapped_column(Integer, nullable=False, default=200)
    sex: Mapped[str | None] = mapped_column(String(12), nullable=True)
    age_group: Mapped[str | None] = mapped_column(String(24), nullable=True)  # junior | sub23 | senior | master
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Regulation(Base):
    """Reglamento ICF de velocidad (carriles, peso mínimo del bote, etc.)."""

    __tablename__ = "regulations"
    __table_args__ = (
        UniqueConstraint("code", name="uq_canoeing_regulations_code"),
        {"schema": SCHEMA},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    style: Mapped[str] = mapped_column(String(24), nullable=False, default="icf")
    lanes_count: Mapped[int] = mapped_column(Integer, nullable=False, default=9)
    min_boat_weight_kg: Mapped[Decimal | None] = mapped_column(Numeric(4, 1), nullable=True, default=Decimal("14.0"))
    split_checkpoints_m: Mapped[str] = mapped_column(String(64), nullable=False, default="50,100,150")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class ResultType(Base):
    """Tipología de resultado especial: DNS (no salió), DNF (no terminó), DSQ (descalificado), salida falsa, etc."""

    __tablename__ = "result_types"
    __table_args__ = (
        UniqueConstraint("code", name="uq_canoeing_result_types_code"),
        {"schema": SCHEMA},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(16), nullable=False)
    label: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(24), nullable=False)


class Paddler(Base):
    """Palista (canoísta) de velocidad."""

    __tablename__ = "paddlers"
    __table_args__ = {"schema": SCHEMA}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    athlete_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("deportistas.athletes.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    nickname: Mapped[str | None] = mapped_column(String(80), nullable=True)
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{SCHEMA}.categories.id", ondelete="SET NULL"),
        nullable=True,
    )
    paddling_side: Mapped[str | None] = mapped_column(String(8), nullable=True)  # left | right (lado de palada en C1)
    personal_best_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)  # mejor marca en su categoría
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    category: Mapped["Category | None"] = relationship()


class Race(Base):
    """Carrera (serie, semifinal o final) de una categoría, con las condiciones del agua y el viento."""

    __tablename__ = "races"
    __table_args__ = (
        Index("ix_canoeing_races_event", "suite_event_id"),
        {"schema": SCHEMA},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    suite_event_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{SCHEMA}.suite_events.id", ondelete="SET NULL"),
        nullable=True,
    )
    regulation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{SCHEMA}.regulations.id", ondelete="RESTRICT"),
        nullable=False,
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{SCHEMA}.categories.id", ondelete="RESTRICT"),
        nullable=False,
    )
    stage: Mapped[str] = mapped_column(String(16), nullable=False, default="heat")  # heat | semifinal | final_a | final_b
    heat_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    capture_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="draft")
    wind_speed_ms: Mapped[Decimal | None] = mapped_column(Numeric(4, 1), nullable=True)
    wind_direction: Mapped[str | None] = mapped_column(String(16), nullable=True)  # head | tail | cross_left | cross_right
    water_temp_c: Mapped[Decimal | None] = mapped_column(Numeric(4, 1), nullable=True)
    video_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    category: Mapped["Category"] = relationship()


class RaceEntry(Base):
    """Participación de un palista en una carrera: carril, resultado, tiempo final y puesto."""

    __tablename__ = "race_entries"
    __table_args__ = (
        UniqueConstraint("race_id", "paddler_id", name="uq_canoeing_race_entries_race_paddler"),
        UniqueConstraint("race_id", "lane", name="uq_canoeing_race_entries_race_lane"),
        CheckConstraint("lane BETWEEN 1 AND 12", name="ck_canoeing_race_entries_lane"),
        CheckConstraint("finish_time_ms IS NULL OR finish_time_ms > 0", name="ck_canoeing_race_entries_time"),
        Index("ix_canoeing_race_entries_paddler", "paddler_id"),
        {"schema": SCHEMA},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    race_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{SCHEMA}.races.id", ondelete="CASCADE"),
        nullable=False,
    )
    paddler_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{SCHEMA}.paddlers.id", ondelete="RESTRICT"),
        nullable=False,
    )
    lane: Mapped[int] = mapped_column(Integer, nullable=False)
    bib_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="registered")  # registered | finished | dns | dnf | dsq
    result_type_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{SCHEMA}.result_types.id", ondelete="SET NULL"),
        nullable=True,
    )
    finish_time_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gap_to_first_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    avg_speed_ms: Mapped[Decimal | None] = mapped_column(Numeric(5, 3), nullable=True)  # m/s = distancia / tiempo
    qualified: Mapped[bool | None] = mapped_column(Boolean, nullable=True)  # clasifica a la siguiente fase
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    paddler: Mapped["Paddler"] = relationship()


class RaceSplit(Base):
    """Parcial en un punto de control (50, 100, 150 m): tiempo acumulado y frecuencia de palada del tramo."""

    __tablename__ = "race_splits"
    __table_args__ = (
        UniqueConstraint("entry_id", "checkpoint_m", name="uq_canoeing_race_splits_entry_checkpoint"),
        CheckConstraint("checkpoint_m > 0", name="ck_canoeing_race_splits_checkpoint"),
        CheckConstraint("elapsed_ms > 0", name="ck_canoeing_race_splits_elapsed"),
        Index("ix_canoeing_race_splits_entry", "entry_id"),
        {"schema": SCHEMA},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    entry_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{SCHEMA}.race_entries.id", ondelete="CASCADE"),
        nullable=False,
    )
    checkpoint_m: Mapped[int] = mapped_column(Integer, nullable=False)
    elapsed_ms: Mapped[int] = mapped_column(Integer, nullable=False)  # tiempo acumulado desde la salida
    position: Mapped[int | None] = mapped_column(Integer, nullable=True)  # puesto en ese punto
    stroke_rate_spm: Mapped[Decimal | None] = mapped_column(Numeric(4, 1), nullable=True)  # paladas por minuto del tramo
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
