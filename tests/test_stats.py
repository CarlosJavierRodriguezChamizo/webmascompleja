from datetime import UTC, datetime

import pytest
from sqlmodel import Session

from backend import fechas
from backend.models import Estado, Tarea


@pytest.fixture
def reloj(monkeypatch):
    """Fija el «ahora» (en UTC) para los cálculos de fechas."""

    def fijar(momento: datetime):
        monkeypatch.setattr(fechas, "ahora", lambda: momento)

    monkeypatch.setenv("TZ", "Europe/Madrid")
    return fijar


def _hecha(engine, area_id, completada_utc, **campos):
    with Session(engine) as s:
        t = Tarea(
            titulo="t", area_id=area_id, estado=Estado.hecha, completada_en=completada_utc, **campos
        )
        s.add(t)
        s.commit()
        return t.id


def test_contadores_y_vencidas(client, area, crear_tarea, reloj):
    reloj(datetime(2026, 12, 2, 10, tzinfo=UTC))  # miércoles
    crear_tarea(titulo="Vencida", fecha_limite="2026-12-01")
    crear_tarea(titulo="Hoy no vence", fecha_limite="2026-12-02")
    crear_tarea(titulo="En curso vencida", estado="en_curso", fecha_limite="2026-11-01")
    crear_tarea(titulo="Hecha vencida no cuenta", estado="hecha", fecha_limite="2026-11-01")

    datos = client.get("/api/stats").json()
    assert datos["hoy"] == "2026-12-02"
    assert datos["totales"] == {"pendientes": 2, "en_curso": 1, "hechas": 1, "vencidas": 2}
    assert datos["por_area"][0]["nombre"] == "Casa"
    assert datos["por_area"][0]["vencidas"] == 2


def test_cuenta_padres_y_subtareas(client, crear_tarea, reloj):
    reloj(datetime(2026, 12, 2, 10, tzinfo=UTC))
    padre = crear_tarea(titulo="Mudanza")
    for i in range(4):
        crear_tarea(titulo=f"Sub {i}", parent_id=padre["id"])
    assert client.get("/api/stats").json()["totales"]["pendientes"] == 5


def test_semana_iso_domingo_noche_madrid(client, engine, area, reloj):
    # Domingo 6 de diciembre de 2026, 23:30 en Madrid = 22:30 UTC.
    reloj(datetime(2026, 12, 6, 22, 45, tzinfo=UTC))
    _hecha(engine, area["id"], datetime(2026, 12, 6, 22, 30, tzinfo=UTC))
    # Lunes 7 a las 00:30 en Madrid (23:30 UTC del domingo): semana siguiente.
    _hecha(engine, area["id"], datetime(2026, 12, 6, 23, 30, tzinfo=UTC))

    datos = client.get("/api/stats").json()
    assert datos["semana"] == {"numero": 49, "inicio": "2026-11-30", "fin": "2026-12-06"}
    assert datos["hechas_esta_semana"] == 1
    assert datos["hechas_por_dia"][-1] == {"fecha": "2026-12-06", "hechas": 1}

    # Ya en el lunes local: la otra tarea cuenta en la semana 50.
    reloj(datetime(2026, 12, 7, 8, tzinfo=UTC))
    datos = client.get("/api/stats").json()
    assert datos["semana"]["numero"] == 50
    assert datos["hechas_esta_semana"] == 1
    assert datos["hechas_por_dia"][0] == {"fecha": "2026-12-07", "hechas": 1}


def test_racha(client, engine, area, reloj):
    reloj(datetime(2026, 12, 10, 12, tzinfo=UTC))
    for dia in (7, 8, 9):  # tres días seguidos hasta ayer
        _hecha(engine, area["id"], datetime(2026, 12, dia, 12, tzinfo=UTC))
    _hecha(engine, area["id"], datetime(2026, 12, 5, 12, tzinfo=UTC))  # hueco el 6
    assert client.get("/api/stats").json()["racha_dias"] == 3

    _hecha(engine, area["id"], datetime(2026, 12, 10, 9, tzinfo=UTC))  # y hoy
    assert client.get("/api/stats").json()["racha_dias"] == 4

    reloj(datetime(2026, 12, 12, 12, tzinfo=UTC))  # dos días sin hacer nada
    assert client.get("/api/stats").json()["racha_dias"] == 0


def test_sin_datos(client, reloj):
    reloj(datetime(2026, 12, 2, 10, tzinfo=UTC))
    datos = client.get("/api/stats").json()
    assert datos["hechas_esta_semana"] == 0
    assert datos["racha_dias"] == 0
    assert len(datos["hechas_por_dia"]) == 7
    assert datos["por_area"] == []
