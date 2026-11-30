"""Estadísticas calculadas al momento. Cuentan todas las tareas: padres y subtareas."""

from datetime import date, timedelta

from fastapi import APIRouter
from sqlmodel import Session, SQLModel, select

from backend import fechas
from backend.db import SessionDep
from backend.models import Area, Estado, Tarea

router = APIRouter(prefix="/api", tags=["estadísticas"])


class Contadores(SQLModel):
    pendientes: int = 0
    en_curso: int = 0
    hechas: int = 0
    vencidas: int = 0


class StatsArea(Contadores):
    area_id: int
    nombre: str
    color: str


class Semana(SQLModel):
    numero: int
    inicio: date
    fin: date


class DiaHechas(SQLModel):
    fecha: date
    hechas: int


class Stats(SQLModel):
    hoy: date
    semana: Semana
    totales: Contadores
    hechas_esta_semana: int
    racha_dias: int
    hechas_por_dia: list[DiaHechas]
    por_area: list[StatsArea]


def _sumar(c: Contadores, tarea: Tarea, hoy: date) -> None:
    if tarea.estado == Estado.hecha:
        c.hechas += 1
        return
    if tarea.estado == Estado.en_curso:
        c.en_curso += 1
    else:
        c.pendientes += 1
    if tarea.fecha_limite is not None and tarea.fecha_limite < hoy:
        c.vencidas += 1


def _racha(dias_con_hechas: set[date], hoy: date) -> int:
    """Días seguidos con al menos una tarea hecha, terminando hoy (o ayer si hoy aún no)."""
    dia = hoy if hoy in dias_con_hechas else hoy - timedelta(days=1)
    racha = 0
    while dia in dias_con_hechas:
        racha += 1
        dia -= timedelta(days=1)
    return racha


def calcular_stats(session: Session) -> Stats:
    hoy = fechas.hoy_local()
    lunes, domingo = fechas.semana_iso(hoy)
    areas = session.exec(select(Area).order_by(Area.nombre)).all()
    tareas = session.exec(select(Tarea)).all()

    totales = Contadores()
    por_area = {a.id: StatsArea(area_id=a.id, nombre=a.nombre, color=a.color) for a in areas}
    hechas_por_dia = {lunes + timedelta(days=i): 0 for i in range(7)}
    dias_con_hechas: set[date] = set()

    for tarea in tareas:
        _sumar(totales, tarea, hoy)
        _sumar(por_area[tarea.area_id], tarea, hoy)
        if tarea.estado == Estado.hecha and tarea.completada_en is not None:
            dia = fechas.a_local(tarea.completada_en).date()
            dias_con_hechas.add(dia)
            if dia in hechas_por_dia:
                hechas_por_dia[dia] += 1

    return Stats(
        hoy=hoy,
        semana=Semana(numero=hoy.isocalendar().week, inicio=lunes, fin=domingo),
        totales=totales,
        hechas_esta_semana=sum(hechas_por_dia.values()),
        racha_dias=_racha(dias_con_hechas, hoy),
        hechas_por_dia=[DiaHechas(fecha=d, hechas=n) for d, n in hechas_por_dia.items()],
        por_area=list(por_area.values()),
    )


@router.get("/stats", response_model=Stats)
def stats(session: SessionDep):
    return calcular_stats(session)
