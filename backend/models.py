"""Modelos de datos y esquemas de entrada/salida."""

from datetime import UTC, date, datetime
from enum import StrEnum

from pydantic import field_validator
from sqlalchemy import JSON, Column, ForeignKey, Integer
from sqlmodel import Field, SQLModel


def ahora_utc() -> datetime:
    return datetime.now(UTC)


class Estado(StrEnum):
    pendiente = "pendiente"
    en_curso = "en_curso"
    hecha = "hecha"


# ---------- Area ----------


class AreaBase(SQLModel):
    nombre: str = Field(min_length=1, max_length=50)
    color: str = Field(default="#2f6f4f", max_length=20)


class Area(AreaBase, table=True):
    id: int | None = Field(default=None, primary_key=True)
    nombre: str = Field(min_length=1, max_length=50, unique=True)


class AreaCreate(AreaBase):
    pass


class AreaUpdate(SQLModel):
    nombre: str | None = Field(default=None, min_length=1, max_length=50)
    color: str | None = Field(default=None, max_length=20)


class AreaRead(AreaBase):
    id: int


# ---------- Tarea ----------


class TareaBase(SQLModel):
    titulo: str = Field(min_length=1, max_length=200)
    descripcion: str = Field(default="", max_length=2000)
    estado: Estado = Field(default=Estado.pendiente, index=True)
    prioridad: int = Field(default=2, ge=1, le=3)
    fecha_limite: date | None = Field(default=None, index=True)


class Tarea(TareaBase, table=True):
    id: int | None = Field(default=None, primary_key=True)
    area_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("area.id", ondelete="RESTRICT"), nullable=False, index=True
        )
    )
    parent_id: int | None = Field(
        default=None,
        sa_column=Column(
            Integer, ForeignKey("tarea.id", ondelete="CASCADE"), nullable=True, index=True
        ),
    )
    creada_en: datetime = Field(default_factory=ahora_utc)
    completada_en: datetime | None = None


class TareaCreate(TareaBase):
    area_id: int
    parent_id: int | None = None


class TareaUpdate(SQLModel):
    titulo: str | None = Field(default=None, min_length=1, max_length=200)
    descripcion: str | None = Field(default=None, max_length=2000)
    estado: Estado | None = None
    prioridad: int | None = Field(default=None, ge=1, le=3)
    fecha_limite: date | None = None
    area_id: int | None = None
    parent_id: int | None = None


class TareaRead(TareaBase):
    id: int
    area_id: int
    parent_id: int | None
    creada_en: datetime
    completada_en: datetime | None

    @field_validator("creada_en", "completada_en")
    @classmethod
    def marcar_utc(cls, valor: datetime | None) -> datetime | None:
        if valor is not None and valor.tzinfo is None:
            return valor.replace(tzinfo=UTC)
        return valor


# ---------- Revisión semanal ----------


class Revision(SQLModel, table=True):
    """Una revisión por semana ISO (p. ej. «2026-W49»); se guarda y se puede releer."""

    id: int | None = Field(default=None, primary_key=True)
    semana: str = Field(unique=True, index=True, max_length=10)
    creada_en: datetime = Field(default_factory=ahora_utc)
    resumen: str
    # Recuento calculado en código (no por la IA): hechas, abiertas, vencidas.
    cifras: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    # Lista de propuestas; cada una con estado «pendiente» | «aplicada» | «descartada».
    propuestas: list = Field(default_factory=list, sa_column=Column(JSON, nullable=False))


class RevisionRead(SQLModel):
    semana: str
    creada_en: datetime
    resumen: str
    cifras: dict
    propuestas: list

    @field_validator("creada_en")
    @classmethod
    def marcar_utc(cls, valor: datetime) -> datetime:
        return valor.replace(tzinfo=UTC) if valor.tzinfo is None else valor


# ---------- Copia de seguridad ----------


class AreaExport(AreaRead):
    pass


class TareaExport(TareaRead):
    pass


class Backup(SQLModel):
    version: int = 1
    exportado_en: datetime | None = None
    areas: list[AreaExport]
    tareas: list[TareaExport]
    revisiones: list[RevisionRead] = []
