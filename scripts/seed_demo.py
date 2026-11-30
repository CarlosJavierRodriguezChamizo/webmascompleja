"""Genera datos de demostración SOLO en data/demo.db.

Uso:
    python -m scripts.seed_demo            # crea data/demo.db (falla si ya tiene datos)
    python -m scripts.seed_demo --reset    # la borra y la vuelve a crear

Para ver la app con estos datos:
    DATABASE_URL=sqlite:///data/demo.db uvicorn backend.main:app --reload
"""

import os
import sys
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DEMO_PATH = RAIZ / "data" / "demo.db"
DEMO_URL = f"sqlite:///{DEMO_PATH}"
DEMO_URLS = {DEMO_URL, "sqlite:///data/demo.db", "sqlite:///./data/demo.db"}


def comprobar_destino() -> None:
    """Aborta si la shell apunta DATABASE_URL a otra base de datos."""
    url = os.environ.get("DATABASE_URL")
    if url and url not in DEMO_URLS:
        sys.exit(f"ABORTADO: DATABASE_URL={url}. seed_demo.py solo escribe en data/demo.db.")
    # Fijar antes de importar backend.db (load_dotenv no sobrescribe variables existentes).
    os.environ["DATABASE_URL"] = DEMO_URL


AREAS = [("Trabajo", "#3b6fb6"), ("Casa", "#2f6f4f"), ("Salud", "#b5523b"), ("Personal", "#7a5aa6")]

# (área, título, prioridad, días hasta la fecha límite o None, subtareas)
PENDIENTES = [
    ("Trabajo", "Preparar presentación trimestral", 1, 3, ["Recopilar datos", "Diapositivas"]),
    ("Trabajo", "Responder correos del proveedor", 2, -2, []),
    ("Trabajo", "Revisar contrato de servicios", 1, -1, []),
    ("Trabajo", "Planificar vacaciones del equipo", 3, 20, []),
    ("Casa", "Mudanza al piso nuevo", 1, 12, ["Comprar cajas", "Transporte", "Baja de la luz"]),
    ("Casa", "Arreglar el grifo de la cocina", 2, 5, []),
    ("Casa", "Ordenar el trastero", 3, None, []),
    ("Salud", "Pedir cita con el dentista", 2, -5, []),
    ("Salud", "Correr 5 km", 2, 1, []),
    ("Personal", "Leer «Cien años de soledad»", 3, None, []),
    ("Personal", "Regalo de cumpleaños de Ana", 1, 7, []),
]

# (área, título, hace_n_días, hora local aproximada)
HECHAS = [
    ("Trabajo", "Enviar informe mensual", 0, 10),
    ("Casa", "Hacer la compra", 0, 19),
    ("Salud", "Yoga", 1, 8),
    ("Trabajo", "Reunión con cliente", 1, 12),
    ("Casa", "Poner lavadora", 2, 21),
    ("Personal", "Llamar a mamá", 3, 20),
    ("Trabajo", "Actualizar presupuesto", 4, 11),
    ("Salud", "Revisión médica", 6, 9),
    ("Casa", "Pagar el alquiler", 8, 13),
    ("Trabajo", "Formación interna", 9, 16),
    ("Personal", "Renovar DNI", 12, 10),
]


def poblar(session, hoy: date) -> dict[str, int]:
    from backend import fechas
    from backend.models import Area, Estado, Tarea

    areas = {}
    for nombre, color in AREAS:
        area = Area(nombre=nombre, color=color)
        session.add(area)
        session.flush()
        areas[nombre] = area.id

    n = 0
    for area, titulo, prioridad, dias, subtareas in PENDIENTES:
        limite = hoy + timedelta(days=dias) if dias is not None else None
        padre = Tarea(titulo=titulo, area_id=areas[area], prioridad=prioridad, fecha_limite=limite)
        if titulo.startswith("Preparar"):
            padre.estado = Estado.en_curso
        session.add(padre)
        session.flush()
        n += 1
        for i, sub in enumerate(subtareas):
            hecha = i == 0
            session.add(
                Tarea(
                    titulo=sub,
                    area_id=areas[area],
                    parent_id=padre.id,
                    prioridad=prioridad,
                    estado=Estado.hecha if hecha else Estado.pendiente,
                    completada_en=datetime.now(UTC) if hecha else None,
                )
            )
            n += 1

    for area, titulo, hace, hora in HECHAS:
        local = datetime.combine(hoy - timedelta(days=hace), time(hora), tzinfo=fechas.zona())
        session.add(
            Tarea(
                titulo=titulo,
                area_id=areas[area],
                estado=Estado.hecha,
                creada_en=local.astimezone(UTC) - timedelta(days=2),
                completada_en=local.astimezone(UTC),
            )
        )
        n += 1

    session.commit()
    return {"areas": len(areas), "tareas": n}


def main() -> None:
    comprobar_destino()
    if "--reset" in sys.argv and DEMO_PATH.exists():
        DEMO_PATH.unlink()

    from sqlmodel import Session, select

    from backend import db, fechas
    from backend.models import Area

    assert str(db.engine.url).endswith("demo.db"), "Destino inesperado"
    db.crear_tablas()
    with Session(db.engine) as session:
        if session.exec(select(Area)).first() is not None:
            sys.exit("data/demo.db ya tiene datos. Usa --reset para regenerarla.")
        resultado = poblar(session, fechas.hoy_local())
    print(f"Creadas {resultado['areas']} áreas y {resultado['tareas']} tareas en {DEMO_PATH}")


if __name__ == "__main__":
    main()
