import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

RaceStage = Literal["heat", "semifinal", "final_a", "final_b"]
EntryStatus = Literal["registered", "finished", "dns", "dnf", "dsq"]
WindDirection = Literal["head", "tail", "cross_left", "cross_right"]


class SuiteEventBase(BaseModel):
    name: str = Field(max_length=200)
    code: str = Field(max_length=64)
    country_code: str = Field(default="CUB", max_length=3)
    city: str | None = Field(default=None, max_length=120)
    venue: str | None = Field(default=None, max_length=160)
    starts_on: date
    ends_on: date | None = None
    scope: Literal["national", "international", "regional", "club", "training"] = "national"
    event_kind: str = Field(default="championship", max_length=32)
    notes: str | None = None


class SuiteEventCreate(SuiteEventBase):
    pass


class SuiteEventRead(SuiteEventBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CategoryBase(BaseModel):
    code: str = Field(max_length=32)
    label: str = Field(max_length=120)
    boat_class: str = Field(default="C1", max_length=8)
    distance_m: int = Field(default=200, ge=50, le=10000)
    sex: str | None = Field(default=None, max_length=12)
    age_group: str | None = Field(default=None, max_length=24)
    sort_order: int = 0


class CategoryCreate(CategoryBase):
    pass


class CategoryRead(CategoryBase):
    id: uuid.UUID

    model_config = {"from_attributes": True}


class RegulationBase(BaseModel):
    code: str = Field(max_length=32)
    name: str = Field(max_length=120)
    style: Literal["icf", "national", "training"] = "icf"
    lanes_count: int = Field(default=9, ge=1, le=12)
    min_boat_weight_kg: Decimal | None = Field(default=Decimal("14.0"), gt=0, le=100, max_digits=4, decimal_places=1)
    split_checkpoints_m: str = Field(default="50,100,150", max_length=64)
    notes: str | None = None

    @field_validator("split_checkpoints_m")
    @classmethod
    def checkpoints(cls, v: str):
        try:
            pts = [int(x) for x in v.split(",") if x.strip()]
        except ValueError:
            raise ValueError("Puntos de control: enteros separados por coma")
        if not pts or pts[0] <= 0 or pts != sorted(set(pts)):
            raise ValueError("Puntos de control: valores positivos, únicos y en orden ascendente")
        return ",".join(str(p) for p in pts)


class RegulationCreate(RegulationBase):
    pass


class RegulationRead(RegulationBase):
    id: uuid.UUID

    model_config = {"from_attributes": True}


class ResultTypeBase(BaseModel):
    code: str = Field(max_length=16)
    label: str = Field(max_length=160)
    category: str = Field(max_length=24)


class ResultTypeCreate(ResultTypeBase):
    pass


class ResultTypeRead(ResultTypeBase):
    id: uuid.UUID

    model_config = {"from_attributes": True}


class PaddlerDeportistaCreate(BaseModel):
    primer_nombre: str = Field(max_length=100)
    segundo_nombre: str | None = None
    primer_apellido: str = Field(max_length=100)
    segundo_apellido: str | None = None
    fecha_nacimiento: date
    sexo: str
    lateralidad: str | None = None
    documento_identidad: str | None = Field(default=None, max_length=32)
    notas: str | None = None
    nickname: str | None = Field(default=None, max_length=80)
    category_id: uuid.UUID | None = None
    paddling_side: Literal["left", "right"] | None = None
    personal_best_ms: int | None = Field(default=None, ge=1, le=600000)

    @field_validator("sexo", mode="before")
    @classmethod
    def norm_sexo(cls, v):
        if isinstance(v, str):
            return v.strip().lower()
        return v

    @field_validator("lateralidad")
    @classmethod
    def lat(cls, v: str | None):
        if v is None or v == "":
            return None
        x = v.strip().lower()
        if x not in {"zurdo", "diestro", "ambidiestro"}:
            raise ValueError("Lateralidad: zurdo, diestro o ambidiestro")
        return x


class PaddlerRead(BaseModel):
    id: uuid.UUID
    athlete_id: uuid.UUID
    nickname: str | None
    category_id: uuid.UUID | None
    paddling_side: str | None
    personal_best_ms: int | None
    active: bool
    primer_nombre: str
    primer_apellido: str
    segundo_nombre: str | None
    segundo_apellido: str | None
    nombre_completo: str
    documento_identidad: str | None

    model_config = {"from_attributes": True}


class RaceCreate(BaseModel):
    suite_event_id: uuid.UUID | None = None
    regulation_id: uuid.UUID
    category_id: uuid.UUID
    stage: RaceStage = "heat"
    heat_number: int | None = Field(default=None, ge=1, le=99)
    scheduled_at: datetime | None = None
    capture_mode: Literal["live", "video"]
    wind_speed_ms: Decimal | None = Field(default=None, ge=0, le=50, max_digits=4, decimal_places=1)
    wind_direction: WindDirection | None = None
    water_temp_c: Decimal | None = Field(default=None, ge=-5, le=50, max_digits=4, decimal_places=1)
    video_url: str | None = None
    notes: str | None = None


class RaceRead(BaseModel):
    id: uuid.UUID
    suite_event_id: uuid.UUID | None
    regulation_id: uuid.UUID
    category_id: uuid.UUID
    stage: str
    heat_number: int | None
    scheduled_at: datetime | None
    capture_mode: str
    status: str
    wind_speed_ms: Decimal | None
    wind_direction: str | None
    water_temp_c: Decimal | None
    video_url: str | None
    notes: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class RaceStatusUpdate(BaseModel):
    status: Literal["draft", "in_progress", "finished"]


class RaceConditionsUpdate(BaseModel):
    wind_speed_ms: Decimal | None = Field(default=None, ge=0, le=50, max_digits=4, decimal_places=1)
    wind_direction: WindDirection | None = None
    water_temp_c: Decimal | None = Field(default=None, ge=-5, le=50, max_digits=4, decimal_places=1)


class RaceEntryCreate(BaseModel):
    paddler_id: uuid.UUID
    lane: int = Field(ge=1, le=12)
    bib_number: int | None = Field(default=None, ge=1, le=9999)


class RaceEntryRead(BaseModel):
    id: uuid.UUID
    race_id: uuid.UUID
    paddler_id: uuid.UUID
    lane: int
    bib_number: int | None
    status: EntryStatus
    result_type_id: uuid.UUID | None
    finish_time_ms: int | None
    position: int | None
    gap_to_first_ms: int | None
    avg_speed_ms: Decimal | None
    qualified: bool | None
    notes: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class RaceEntryResultUpdate(BaseModel):
    """Resultado del palista: tiempo final si terminó (finished); sin tiempo si fue DNS, DNF o DSQ."""

    status: Literal["finished", "dns", "dnf", "dsq"]
    finish_time_ms: int | None = Field(default=None, ge=1, le=600000)
    result_type_id: uuid.UUID | None = None
    qualified: bool | None = None

    @model_validator(mode="after")
    def check_time(self):
        if self.status == "finished" and self.finish_time_ms is None:
            raise ValueError("finish_time_ms es obligatorio cuando el estado es finished")
        if self.status != "finished" and self.finish_time_ms is not None:
            raise ValueError("Solo un palista que terminó (finished) tiene tiempo final")
        return self


class RaceSplitCreate(BaseModel):
    checkpoint_m: int = Field(ge=1, le=10000)
    elapsed_ms: int = Field(ge=1, le=600000)
    position: int | None = Field(default=None, ge=1, le=12)
    stroke_rate_spm: Decimal | None = Field(default=None, ge=0, le=200, max_digits=4, decimal_places=1)


class RaceSplitRead(BaseModel):
    id: uuid.UUID
    entry_id: uuid.UUID
    checkpoint_m: int
    elapsed_ms: int
    position: int | None
    stroke_rate_spm: Decimal | None
    created_at: datetime

    model_config = {"from_attributes": True}
