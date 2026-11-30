"""Endpoints de IA. Solo devuelven PROPUESTAS: guardar es siempre un paso aparte del usuario."""

from datetime import date

from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from sqlmodel import select

from backend import ai
from backend.db import SessionDep
from backend.models import Area, Estado, Tarea

router = APIRouter(prefix="/api/ia", tags=["ia"])


class EstadoIA(BaseModel):
    disponible: bool
    modelo: str


class PeticionCaptura(BaseModel):
    texto: str = Field(min_length=1, max_length=ai.MAX_CAPTURA)


class PropuestaTarea(BaseModel):
    titulo: str
    descripcion: str
    area_id: int | None
    fecha_limite: date | None
    prioridad: int


class SubtareaPropuesta(BaseModel):
    titulo: str
    prioridad: int


class PropuestaSubtareas(BaseModel):
    tarea_id: int
    subtareas: list[SubtareaPropuesta]


class TareaElegida(BaseModel):
    tarea_id: int
    titulo: str
    motivo: str


class RespuestaHoy(BaseModel):
    resumen: str
    tareas: list[TareaElegida]
    enviadas: int


def _prioridad(valor: int) -> int:
    return min(3, max(1, valor))


async def _ejecutar(funcion, *args):
    try:
        return await run_in_threadpool(funcion, *args)
    except ai.IANoDisponible as e:
        raise HTTPException(503, str(e)) from None
    except ai.IAError as e:
        raise HTTPException(502, str(e)) from None


@router.get("/estado", response_model=EstadoIA)
def estado():
    return EstadoIA(disponible=ai.disponible(), modelo=ai.modelo())


@router.post("/captura", response_model=PropuestaTarea)
async def captura(peticion: PeticionCaptura, session: SessionDep):
    areas = session.exec(select(Area).order_by(Area.nombre)).all()
    propuesta = await _ejecutar(ai.capturar, peticion.texto, [a.nombre for a in areas])
    por_nombre = {a.nombre.casefold(): a.id for a in areas}
    return PropuestaTarea(
        titulo=propuesta.titulo.strip()[:200] or peticion.texto[:200],
        descripcion=propuesta.descripcion.strip()[:2000],
        area_id=por_nombre.get((propuesta.area or "").casefold()),
        fecha_limite=propuesta.fecha_limite,
        prioridad=_prioridad(propuesta.prioridad),
    )


@router.post("/descomponer/{tarea_id}", response_model=PropuestaSubtareas)
async def descomponer(tarea_id: int, session: SessionDep):
    tarea = session.get(Tarea, tarea_id)
    if tarea is None:
        raise HTTPException(404, "Tarea no encontrada")
    if tarea.parent_id is not None:
        raise HTTPException(422, "Una subtarea no se puede descomponer (máximo 1 nivel)")
    propuesta = await _ejecutar(ai.descomponer, tarea)
    subtareas = [
        SubtareaPropuesta(titulo=s.titulo.strip()[:200], prioridad=_prioridad(s.prioridad))
        for s in propuesta.subtareas
        if s.titulo.strip()
    ][:7]
    return PropuestaSubtareas(tarea_id=tarea_id, subtareas=subtareas)


@router.post("/hoy", response_model=RespuestaHoy)
async def hoy(session: SessionDep):
    abiertas = session.exec(select(Tarea).where(Tarea.estado != Estado.hecha)).all()
    if not abiertas:
        return RespuestaHoy(resumen="No tienes tareas abiertas. ¡Día libre!", tareas=[], enviadas=0)
    propuesta = await _ejecutar(ai.que_hago_hoy, abiertas)
    titulos = {t.id: t.titulo for t in abiertas}
    return RespuestaHoy(
        resumen=propuesta.resumen,
        tareas=[
            TareaElegida(tarea_id=e.tarea_id, titulo=titulos[e.tarea_id], motivo=e.motivo)
            for e in propuesta.tareas
        ],
        enviadas=min(len(abiertas), ai.MAX_TAREAS_IA),
    )
