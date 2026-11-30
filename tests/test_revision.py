from datetime import UTC, datetime

import pytest
from sqlmodel import Session

from backend import fechas
from backend.models import Estado, Tarea


@pytest.fixture
def domingo(monkeypatch):
    # Domingo 6 de diciembre de 2026, 20:00 en Madrid (semana ISO 49).
    monkeypatch.setattr(fechas, "ahora", lambda: datetime(2026, 12, 6, 19, tzinfo=UTC))
    monkeypatch.setenv("TZ", "Europe/Madrid")


@pytest.fixture
def escenario(engine, client, area, crear_tarea):
    vencida = crear_tarea(titulo="Vencida", fecha_limite="2026-12-01", prioridad=1)
    normal = crear_tarea(titulo="Normal", prioridad=3)
    with Session(engine) as s:
        for titulo, cuando in [
            ("Hecha esta semana", datetime(2026, 12, 2, 10, tzinfo=UTC)),
            ("Domingo 23:30 Madrid", datetime(2026, 12, 6, 22, 30, tzinfo=UTC)),
            ("Semana anterior", datetime(2026, 11, 29, 10, tzinfo=UTC)),
        ]:
            hecha = Tarea(titulo=titulo, area_id=area["id"], estado=Estado.hecha)
            hecha.completada_en = cuando
            s.add(hecha)
        s.commit()
    return {"vencida": vencida, "normal": normal, "area": area}


def _respuesta(esc):
    return {
        "resumen": "Semana productiva.",
        "propuestas": [
            {"tipo": "fecha", "tarea_id": esc["vencida"]["id"], "fecha_limite": "2026-12-08",
             "prioridad": None, "titulo": None, "area": None, "motivo": "Está vencida"},
            {"tipo": "prioridad", "tarea_id": esc["normal"]["id"], "fecha_limite": None,
             "prioridad": 1, "titulo": None, "area": None, "motivo": "Es importante"},
            {"tipo": "nueva", "tarea_id": None, "fecha_limite": "2026-12-10", "prioridad": 2,
             "titulo": "Planificar la semana", "area": "Casa", "motivo": "Falta"},
            # Inválidas: se descartan
            {"tipo": "fecha", "tarea_id": 999, "fecha_limite": "2026-12-08",
             "prioridad": None, "titulo": None, "area": None, "motivo": "Id inventado"},
            {"tipo": "fecha", "tarea_id": esc["normal"]["id"], "fecha_limite": "2026-11-01",
             "prioridad": None, "titulo": None, "area": None, "motivo": "Fecha pasada"},
            {"tipo": "nueva", "tarea_id": None, "fecha_limite": None, "prioridad": 2,
             "titulo": "Sin área", "area": "Inventada", "motivo": "Área inexistente"},
        ],
    }  # fmt: skip


def test_genera_guarda_y_no_regenera(client, escenario, ia_falsa, domingo):
    ia_falsa["respuesta"] = _respuesta(escenario)
    datos = client.post("/api/ia/revision").json()

    assert datos["semana"] == "2026-W49"
    assert datos["cifras"] == {"hechas": 2, "abiertas": 2, "vencidas": 1, "enviadas": 2}
    assert [p["tipo"] for p in datos["propuestas"]] == ["fecha", "prioridad", "nueva"]
    assert all(p["estado"] == "pendiente" for p in datos["propuestas"])

    prompt = ia_falsa["llamadas"][0]["prompt"]
    assert "Hoy es domingo 6 de diciembre" in prompt
    assert "Domingo 23:30 Madrid" in prompt and "Semana anterior" not in prompt

    # Segundo clic: devuelve la guardada sin llamar a la IA.
    assert client.post("/api/ia/revision").json() == datos
    assert len(ia_falsa["llamadas"]) == 1
    assert client.get("/api/revisiones/actual").json() == datos
    assert client.get("/api/revisiones/2026-W49").json() == datos

    # Regenerar solo si se pide explícitamente.
    client.post("/api/ia/revision?regenerar=true")
    assert len(ia_falsa["llamadas"]) == 2
    assert len(client.get("/api/revisiones").json()) == 1


def test_nada_cambia_hasta_aplicar(client, escenario, ia_falsa, domingo):
    ia_falsa["respuesta"] = _respuesta(escenario)
    client.post("/api/ia/revision")
    vencida = client.get(f"/api/tareas/{escenario['vencida']['id']}").json()
    assert vencida["fecha_limite"] == "2026-12-01"
    assert len(client.get("/api/tareas").json()) == 5


def test_aplicar_y_descartar_de_una_en_una(client, escenario, ia_falsa, domingo):
    ia_falsa["respuesta"] = _respuesta(escenario)
    client.post("/api/ia/revision")
    base = "/api/revisiones/2026-W49/propuestas"

    r = client.post(f"{base}/0/aplicar").json()
    assert r["propuestas"][0]["estado"] == "aplicada"
    assert client.get(f"/api/tareas/{escenario['vencida']['id']}").json()["fecha_limite"] == (
        "2026-12-08"
    )

    r = client.post(f"{base}/1/descartar").json()
    assert r["propuestas"][1]["estado"] == "descartada"
    assert client.get(f"/api/tareas/{escenario['normal']['id']}").json()["prioridad"] == 3

    client.post(f"{base}/2/aplicar")
    nuevas = [t for t in client.get("/api/tareas").json() if t["titulo"] == "Planificar la semana"]
    assert nuevas[0]["area_id"] == escenario["area"]["id"]
    assert nuevas[0]["fecha_limite"] == "2026-12-10"

    # No se aplica dos veces; índices fuera de rango.
    assert client.post(f"{base}/0/aplicar").status_code == 409
    assert client.post(f"{base}/9/aplicar").status_code == 404
    assert client.get("/api/revisiones/actual").json()["propuestas"][0]["estado"] == "aplicada"


def test_aplicar_sobre_tarea_ya_hecha(client, escenario, ia_falsa, domingo):
    ia_falsa["respuesta"] = _respuesta(escenario)
    client.post("/api/ia/revision")
    client.patch(f"/api/tareas/{escenario['vencida']['id']}", json={"estado": "hecha"})
    assert client.post("/api/revisiones/2026-W49/propuestas/0/aplicar").status_code == 409


def test_envia_como_maximo_50_abiertas(client, crear_tarea, ia_falsa, domingo):
    for i in range(55):
        crear_tarea(titulo=f"T{i}")
    ia_falsa["respuesta"] = {"resumen": "x", "propuestas": []}
    datos = client.post("/api/ia/revision").json()
    assert datos["cifras"]["enviadas"] == 50
    lineas = [x for x in ia_falsa["llamadas"][0]["prompt"].splitlines() if x.startswith("[")]
    assert len(lineas) == 50


def test_sin_revision(client, domingo):
    assert client.get("/api/revisiones/actual").json() is None
    assert client.get("/api/revisiones/2026-W01").status_code == 404
    assert client.post("/api/ia/revision").status_code == 503  # sin clave


def test_backup_incluye_revisiones(client, escenario, ia_falsa, domingo):
    ia_falsa["respuesta"] = _respuesta(escenario)
    client.post("/api/ia/revision")
    client.post("/api/revisiones/2026-W49/propuestas/0/aplicar")
    exportado = client.get("/api/export").json()
    assert client.post("/api/import", json=exportado).status_code == 200
    assert client.get("/api/export").json()["revisiones"] == exportado["revisiones"]
