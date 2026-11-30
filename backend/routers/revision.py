"""Revisión semanal: se genera con IA una vez por semana ISO, se guarda y se puede releer.

Las propuestas solo se aplican cuando el usuario las confirma, de una en una (regla 4).
"""

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException
from sqlalchemy.orm.attributes import flag_modified
from sqlmodel import Session, select

from backend import ai, fechas
from backend.db import SessionDep
from backend.models import Area, Estado, Revision, RevisionRead, Tarea
from backend.routers.ia import _ejecutar

router = APIRouter(prefix="/api", tags=["revisión semanal"])


def semana_actual() -> tuple[str, datetime, datetime]:
    """Clave ISO de la semana local y sus límites en UTC [lunes 00:00, lunes siguiente 00:00)."""
    hoy = fechas.hoy_local()
    lunes, domingo = fechas.semana_iso(hoy)
    iso = hoy.isocalendar()
    inicio = datetime.combine(lunes, datetime.min.time(), tzinfo=fechas.zona())
    fin = datetime.combine(domingo, datetime.max.time(), tzinfo=fechas.zona())
    return f"{iso.year}-W{iso.week:02d}", inicio.astimezone(UTC), fin.astimezone(UTC)


def _obtener(session: Session, semana: str) -> Revision:
    revision = session.exec(select(Revision).where(Revision.semana == semana)).first()
    if revision is None:
        raise HTTPException(404, "No hay revisión para esa semana")
    return revision


@router.get("/revisiones", response_model=list[RevisionRead])
def listar(session: SessionDep):
    return session.exec(select(Revision).order_by(Revision.semana.desc())).all()


@router.get("/revisiones/actual", response_model=RevisionRead | None)
def actual(session: SessionDep):
    semana, _, _ = semana_actual()
    return session.exec(select(Revision).where(Revision.semana == semana)).first()


@router.get("/revisiones/{semana}", response_model=RevisionRead)
def leer(semana: str, session: SessionDep):
    return _obtener(session, semana)


@router.post("/ia/revision", response_model=RevisionRead)
async def generar(session: SessionDep, regenerar: bool = False):
    """Devuelve la revisión guardada de esta semana; solo llama a la IA si no existe
    (o si se pide `regenerar=true` explícitamente)."""
    semana, inicio, fin = semana_actual()
    existente = session.exec(select(Revision).where(Revision.semana == semana)).first()
    if existente and not regenerar:
        return existente

    hoy = fechas.hoy_local()
    tareas = session.exec(select(Tarea)).all()
    hechas = [
        t
        for t in tareas
        if t.estado == Estado.hecha
        and t.completada_en
        and inicio <= fechas.a_local(t.completada_en) <= fin
    ]
    abiertas = [t for t in tareas if t.estado != Estado.hecha]
    areas = session.exec(select(Area).order_by(Area.nombre)).all()

    resultado = await _ejecutar(
        ai.revision_semanal, hechas, abiertas, [a.nombre for a in areas], semana
    )

    por_nombre = {a.nombre.casefold(): a.id for a in areas}
    titulos = {t.id: t.titulo for t in abiertas}
    propuestas = []
    for p in resultado.propuestas:
        propuesta = {
            "tipo": p.tipo,
            "tarea_id": p.tarea_id if p.tipo != "nueva" else None,
            "tarea_titulo": titulos.get(p.tarea_id) if p.tipo != "nueva" else None,
            "fecha_limite": p.fecha_limite.isoformat() if p.fecha_limite else None,
            "prioridad": min(3, max(1, p.prioridad)) if p.prioridad else None,
            "titulo": p.titulo.strip()[:200] if p.titulo else None,
            "area_id": por_nombre.get((p.area or "").casefold()),
            "motivo": p.motivo,
            "estado": "pendiente",
        }
        if p.tipo == "nueva" and propuesta["area_id"] is None:
            continue  # sin área válida no se puede crear la tarea
        propuestas.append(propuesta)

    cifras = {
        "hechas": len(hechas),
        "abiertas": len(abiertas),
        "vencidas": sum(1 for t in abiertas if t.fecha_limite and t.fecha_limite < hoy),
        "enviadas": min(len(abiertas), ai.MAX_TAREAS_IA),
    }
    revision = existente or Revision(semana=semana, resumen="")
    revision.resumen = resultado.resumen
    revision.cifras = cifras
    revision.propuestas = propuestas
    revision.creada_en = datetime.now(UTC)
    session.add(revision)
    session.commit()
    session.refresh(revision)
    return revision


def _propuesta(revision: Revision, indice: int) -> dict:
    if not 0 <= indice < len(revision.propuestas):
        raise HTTPException(404, "Propuesta no encontrada")
    propuesta = revision.propuestas[indice]
    if propuesta["estado"] != "pendiente":
        raise HTTPException(409, f"La propuesta ya está {propuesta['estado']}")
    return propuesta


def _marcar(session: Session, revision: Revision, indice: int, estado: str) -> None:
    propuestas = [dict(p) for p in revision.propuestas]
    propuestas[indice]["estado"] = estado
    revision.propuestas = propuestas
    flag_modified(revision, "propuestas")
    session.add(revision)


@router.post("/revisiones/{semana}/propuestas/{indice}/aplicar", response_model=RevisionRead)
def aplicar(semana: str, indice: int, session: SessionDep):
    revision = _obtener(session, semana)
    p = _propuesta(revision, indice)

    if p["tipo"] == "nueva":
        if session.get(Area, p["area_id"]) is None:
            raise HTTPException(422, "El área de la propuesta ya no existe")
        session.add(
            Tarea(
                titulo=p["titulo"],
                area_id=p["area_id"],
                prioridad=p["prioridad"] or 2,
                fecha_limite=datetime.fromisoformat(p["fecha_limite"]).date()
                if p["fecha_limite"]
                else None,
            )
        )
    else:
        tarea = session.get(Tarea, p["tarea_id"])
        if tarea is None or tarea.estado == Estado.hecha:
            raise HTTPException(409, "La tarea ya no existe o ya está hecha")
        if p["tipo"] == "fecha":
            tarea.fecha_limite = datetime.fromisoformat(p["fecha_limite"]).date()
        elif p["tipo"] == "prioridad":
            tarea.prioridad = p["prioridad"]
        session.add(tarea)

    _marcar(session, revision, indice, "aplicada")
    session.commit()
    session.refresh(revision)
    return revision


@router.post("/revisiones/{semana}/propuestas/{indice}/descartar", response_model=RevisionRead)
def descartar(semana: str, indice: int, session: SessionDep):
    revision = _obtener(session, semana)
    _propuesta(revision, indice)
    _marcar(session, revision, indice, "descartada")
    session.commit()
    session.refresh(revision)
    return revision
