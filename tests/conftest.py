"""Fixtures: los tests usan SQLite en memoria y nunca tocan data/."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from backend import db
from backend.main import app


@pytest.fixture
def engine(monkeypatch):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    monkeypatch.setattr(db, "engine", engine)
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
