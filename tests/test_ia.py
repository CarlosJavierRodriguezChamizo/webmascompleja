"""Tests de IA con la llamada simulada: nunca se usa la API real."""

from datetime import date

import pytest

from backend import ai


@pytest.fixture
def ia_falsa(monkeypatch):
    """Sustituye ai._llamar; guarda lo enviado y devuelve la respuesta configurada."""
    estado = {"llamadas": [], "respuesta": None}

    def falsa(funcion, system, prompt, esquema):
        estado["llamadas"].append({"funcion": funcion, "prompt": prompt, "esquema": esquema})
        if isinstance(estado["respuesta"], Exception):
            raise estado["respuesta"]
        return esquema.model_validate(estado["respuesta"])

    monkeypatch.setattr(ai, "_llamar", falsa)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    return estado


# ---------- Configuración y límites ----------


def test_cliente_con_limites(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    ai.crear_cliente.cache_clear()
    cliente = ai.crear_cliente()
    assert cliente.timeout == 30
    assert cliente.max_retries == 2
    ai.crear_cliente.cache_clear()


def test_max_tokens_por_funcion():
    assert set(ai.MAX_TOKENS) == {"captura", "descomponer", "hoy"}


def test_contexto_fecha_incluye_dia_semana():
    assert ai.contexto_fecha(date(2026, 12, 5)).startswith("Hoy es sábado 5 de diciembre de 2026")


def test_sin_clave_responde_503(client):
    assert client.get("/api/ia/estado").json()["disponible"] is False
    assert client.post("/api/ia/captura", json={"texto": "algo"}).status_code == 503


def test_error_de_la_api_responde_502(client, ia_falsa):
    ia_falsa["respuesta"] = ai.IAError("La IA tardó demasiado")
    respuesta = client.post("/api/ia/captura", json={"texto": "algo"})
    assert respuesta.status_code == 502
    assert "tardó" in respuesta.json()["detail"]


# ---------- Captura ----------


def test_captura_propone_sin_guardar(client, area, ia_falsa):
    ia_falsa["respuesta"] = {
        "titulo": "Llamar al fontanero",
        "descripcion": "",
        "area": "casa",  # sin distinguir mayúsculas
        "fecha_limite": "2026-12-05",
        "prioridad": 7,  # fuera de rango: se acota
    }
    datos = client.post("/api/ia/captura", json={"texto": "fontanero el sábado"}).json()
    assert datos == {
        "titulo": "Llamar al fontanero",
        "descripcion": "",
        "area_id": area["id"],
        "fecha_limite": "2026-12-05",
        "prioridad": 3,
    }
    assert client.get("/api/tareas").json() == []  # nada se guarda sin confirmar

    prompt = ia_falsa["llamadas"][0]["prompt"]
    assert "Hoy es" in prompt and "Casa" in prompt
    assert "<texto>fontanero el sábado</texto>" in prompt


def test_captura_area_desconocida(client, area, ia_falsa):
    ia_falsa["respuesta"] = {
        "titulo": "X",
        "descripcion": "",
        "area": "Inventada",
        "fecha_limite": None,
        "prioridad": 2,
    }
    assert client.post("/api/ia/captura", json={"texto": "x"}).json()["area_id"] is None


def test_captura_limite_500_caracteres(client, ia_falsa):
    assert client.post("/api/ia/captura", json={"texto": "a" * 501}).status_code == 422
    assert client.post("/api/ia/captura", json={"texto": ""}).status_code == 422
    assert ia_falsa["llamadas"] == []


# ---------- Descomponer ----------


def test_descomponer(client, crear_tarea, ia_falsa):
    padre = crear_tarea(titulo="Mudanza")
    ia_falsa["respuesta"] = {
        "subtareas": [{"titulo": f"Paso {i}", "prioridad": 2} for i in range(9)]
        + [{"titulo": "   ", "prioridad": 2}]
    }
    datos = client.post(f"/api/ia/descomponer/{padre['id']}").json()
    assert len(datos["subtareas"]) == 7
    assert len(client.get("/api/tareas").json()) == 1  # sin guardar


def test_no_descompone_subtareas(client, crear_tarea, ia_falsa):
    padre = crear_tarea(titulo="Mudanza")
    hija = crear_tarea(titulo="Cajas", parent_id=padre["id"])
    assert client.post(f"/api/ia/descomponer/{hija['id']}").status_code == 422
    assert client.post("/api/ia/descomponer/999").status_code == 404
    assert ia_falsa["llamadas"] == []


# ---------- ¿Qué hago hoy? ----------


def test_hoy_envia_como_maximo_50_ordenadas(client, crear_tarea, ia_falsa):
    urgente = crear_tarea(titulo="Urgente", fecha_limite="2026-01-01", prioridad=1)
    for i in range(60):
        crear_tarea(titulo=f"Sin fecha {i}", prioridad=3)
    crear_tarea(titulo="Hecha", estado="hecha")
    ia_falsa["respuesta"] = {
        "resumen": "Empieza por lo urgente.",
        "tareas": [
            {"tarea_id": urgente["id"], "motivo": "Vencida"},
            {"tarea_id": 9999, "motivo": "Id inventado: se descarta"},
        ],
    }
    datos = client.post("/api/ia/hoy").json()
    assert datos["enviadas"] == 50
    esperada = {"tarea_id": urgente["id"], "titulo": "Urgente", "motivo": "Vencida"}
    assert datos["tareas"] == [esperada]

    lineas = [x for x in ia_falsa["llamadas"][0]["prompt"].splitlines() if x.startswith("[")]
    assert len(lineas) == 50
    assert lineas[0].startswith(f"[{urgente['id']}] Urgente")
    assert not any("Hecha" in x for x in lineas)


def test_hoy_sin_tareas_no_llama_a_la_ia(client, ia_falsa):
    assert client.post("/api/ia/hoy").json()["tareas"] == []
    assert ia_falsa["llamadas"] == []
