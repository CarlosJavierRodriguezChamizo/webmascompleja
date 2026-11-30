from fastapi import APIRouter, HTTPException
from sqlmodel import Session, select

from backend.db import SessionDep
from backend.models import (
    Area,
    Estado,
    Tarea,
    TareaCreate,
    TareaRead,
    TareaUpdate,
    ahora_utc,
)

router = APIRouter(prefix="/api/tareas", tags=["tareas"])


def _obtener(session: Session, tarea_id: int) -> Tarea:
    tarea = session.get(Tarea, tarea_id)
    if tarea is None:
        raise HTTPException(404, "Tarea no encontrada")
    return tarea


def _validar_area(session: Session, area_id: int) -> None:
    if session.get(Area, area_id) is None:
        raise HTTPException(422, "El área no existe")


def _validar_padre(session: Session, parent_id: int, tarea_id: int | None = None) -> None:
    """Subtareas de un solo nivel."""
    if parent_id == tarea_id:
        raise HTTPException(422, "Una tarea no puede ser su propia subtarea")
    padre = session.get(Tarea, parent_id)
    if padre is None:
        raise HTTPException(422, "La tarea padre no existe")
    if padre.parent_id is not None:
        raise HTTPException(422, "Solo se permite un nivel de subtareas")
    if tarea_id is not None:
        tiene_hijas = session.exec(select(Tarea.id).where(Tarea.parent_id == tarea_id)).first()
        if tiene_hijas is not None:
            raise HTTPException(422, "Una tarea con subtareas no puede ser subtarea")


def _sincronizar_completada(tarea: Tarea) -> None:
    if tarea.estado == Estado.hecha:
        tarea.completada_en = tarea.completada_en or ahora_utc()
    else:
        tarea.completada_en = None


@router.get("", response_model=list[TareaRead])
def listar(
    session: SessionDep,
    area_id: int | None = None,
    estado: Estado | None = None,
):
    consulta = select(Tarea)
    if area_id is not None:
        consulta = consulta.where(Tarea.area_id == area_id)
    if estado is not None:
        consulta = consulta.where(Tarea.estado == estado)
    return session.exec(consulta.order_by(Tarea.id)).all()


@router.post("", response_model=TareaRead, status_code=201)
def crear(datos: TareaCreate, session: SessionDep):
    _validar_area(session, datos.area_id)
    if datos.parent_id is not None:
        _validar_padre(session, datos.parent_id)
    tarea = Tarea.model_validate(datos)
    _sincronizar_completada(tarea)
    session.add(tarea)
    session.commit()
    session.refresh(tarea)
    return tarea


@router.get("/{tarea_id}", response_model=TareaRead)
def leer(tarea_id: int, session: SessionDep):
    return _obtener(session, tarea_id)


@router.patch("/{tarea_id}", response_model=TareaRead)
def actualizar(tarea_id: int, datos: TareaUpdate, session: SessionDep):
    tarea = _obtener(session, tarea_id)
    cambios = datos.model_dump(exclude_unset=True)
    if cambios.get("area_id") is not None:
        _validar_area(session, cambios["area_id"])
    elif "area_id" in cambios:
        raise HTTPException(422, "area_id no puede ser nulo")
    if cambios.get("parent_id") is not None:
        _validar_padre(session, cambios["parent_id"], tarea_id)
    tarea.sqlmodel_update(cambios)
    _sincronizar_completada(tarea)
    session.add(tarea)
    session.commit()
    session.refresh(tarea)
    return tarea


@router.delete("/{tarea_id}", status_code=204)
def borrar(tarea_id: int, session: SessionDep):
    """Borra la tarea; sus subtareas se borran en cascada (FK ON DELETE CASCADE)."""
    tarea = _obtener(session, tarea_id)
    session.delete(tarea)
    session.commit()
