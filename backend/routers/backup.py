"""Exportar e importar todos los datos en JSON (copia de seguridad y cambios de esquema)."""

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from backend.db import SessionDep
from backend.models import Area, Backup, Revision, Tarea

router = APIRouter(prefix="/api", tags=["copia de seguridad"])


@router.get("/export", response_model=Backup)
def exportar(session: SessionDep):
    return Backup(
        exportado_en=datetime.now(UTC),
        areas=session.exec(select(Area).order_by(Area.id)).all(),
        tareas=session.exec(select(Tarea).order_by(Tarea.id)).all(),
        revisiones=session.exec(select(Revision).order_by(Revision.semana)).all(),
    )


@router.post("/import")
def importar(datos: Backup, session: SessionDep):
    """Reemplaza TODO el contenido por el del JSON, en una sola transacción."""
    ids_tarea = {t.id for t in datos.tareas}
    padres = {t.id: t.parent_id for t in datos.tareas}
    for t in datos.tareas:
        if t.parent_id is not None:
            if t.parent_id not in ids_tarea:
                raise HTTPException(422, f"La tarea {t.id} apunta a un padre inexistente")
            if padres[t.parent_id] is not None:
                raise HTTPException(422, f"La tarea {t.id} supera un nivel de subtareas")

    try:
        session.exec(delete(Revision))
        session.exec(delete(Tarea))
        session.exec(delete(Area))
        for a in datos.areas:
            session.add(Area.model_validate(a))
        session.flush()
        # Primero las tareas padre, después las subtareas.
        for t in sorted(datos.tareas, key=lambda t: t.parent_id is not None):
            valores = t.model_dump()
            for campo in ("creada_en", "completada_en"):
                if valores[campo] is not None:
                    valores[campo] = valores[campo].astimezone(UTC)
            session.add(Tarea.model_validate(valores))
            session.flush()
        for r in datos.revisiones:
            session.add(Revision.model_validate(r.model_dump()))
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(422, "El JSON no es coherente (áreas o ids)") from None
    return {"areas": len(datos.areas), "tareas": len(datos.tareas)}
