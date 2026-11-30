"""Fixtures: los tests usan SQLite en memoria y nunca tocan data/."""

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel

from backend import ai, db, models  # noqa: F401
from backend.main import app


@pytest.fixture
def engine(monkeypatch):
    engine = db.crear_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    monkeypatch.setattr(db, "engine", engine)
    monkeypatch.delenv("APP_PIN", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)  # los tests nunca llaman a la API real
    yield engine
    engine.dispose()


@pytest.fixture
def client(engine):
    def session_de_test():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[db.get_session] = session_de_test
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def area(client):
    return client.post("/api/areas", json={"nombre": "Casa"}).json()


@pytest.fixture
def crear_tarea(client, area):
    def _crear(**campos):
        datos = {"titulo": "Tarea", "area_id": area["id"], **campos}
        respuesta = client.post("/api/tareas", json=datos)
        assert respuesta.status_code == 201, respuesta.text
        return respuesta.json()

    return _crear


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
