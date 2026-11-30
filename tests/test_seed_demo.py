import os
import subprocess
import sys
from datetime import date
from pathlib import Path

from sqlmodel import Session, select

from backend.models import Tarea
from scripts.seed_demo import poblar

RAIZ = Path(__file__).resolve().parent.parent


def test_aborta_si_database_url_apunta_a_otra_bd():
    entorno = {**os.environ, "DATABASE_URL": "sqlite:///data/gestor.db"}
    resultado = subprocess.run(
        [sys.executable, "-m", "scripts.seed_demo"],
        cwd=RAIZ,
        env=entorno,
        capture_output=True,
        text=True,
    )
    assert resultado.returncode != 0
    assert "ABORTADO" in resultado.stderr


def test_poblar_respeta_reglas(engine):
    with Session(engine) as session:
        resultado = poblar(session, date(2026, 12, 2))
        tareas = session.exec(select(Tarea)).all()
    assert resultado["tareas"] == len(tareas)
    ids_sub = {t.id for t in tareas if t.parent_id is not None}
    assert ids_sub, "hay subtareas"
    assert not any(t.parent_id in ids_sub for t in tareas), "máximo 1 nivel"
