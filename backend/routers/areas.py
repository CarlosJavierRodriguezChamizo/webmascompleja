from fastapi import APIRouter, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from backend.db import SessionDep
from backend.models import Area, AreaCreate, AreaRead, AreaUpdate, Tarea

router = APIRouter(prefix="/api/areas", tags=["areas"])


def _obtener(session: Session, area_id: int) -> Area:
    area = session.get(Area, area_id)
    if area is None:
        raise HTTPException(404, "Área no encontrada")
    return area


def _guardar(session: Session, area: Area) -> Area:
    session.add(area)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(409, "Ya existe un área con ese nombre") from None
    session.refresh(area)
    return area


@router.get("", response_model=list[AreaRead])
def listar(session: SessionDep):
    return session.exec(select(Area).order_by(Area.nombre)).all()


@router.post("", response_model=AreaRead, status_code=201)
def crear(datos: AreaCreate, session: SessionDep):
    return _guardar(session, Area.model_validate(datos))


@router.get("/{area_id}", response_model=AreaRead)
def leer(area_id: int, session: SessionDep):
    return _obtener(session, area_id)


@router.patch("/{area_id}", response_model=AreaRead)
def actualizar(area_id: int, datos: AreaUpdate, session: SessionDep):
    area = _obtener(session, area_id)
    area.sqlmodel_update(datos.model_dump(exclude_unset=True))
    return _guardar(session, area)


@router.delete("/{area_id}", status_code=204)
def borrar(area_id: int, session: SessionDep):
    area = _obtener(session, area_id)
    if session.exec(select(Tarea.id).where(Tarea.area_id == area_id)).first() is not None:
        raise HTTPException(409, "El área tiene tareas: muévelas o bórralas antes")
    session.delete(area)
    session.commit()
