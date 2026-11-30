"""Evaluación MANUAL de la captura rápida con la API real (no forma parte de pytest).

Ejecútalo al cambiar prompts o modelo. Gasta créditos de API (12 llamadas pequeñas).

    python -m scripts.eval_ia

«Hoy» se fija en el miércoles 2 de diciembre de 2026 para que los resultados sean comparables.
Objetivo de la Fase 4: al menos 10 aciertos de 12.
"""

import sys
import time
from dataclasses import dataclass
from datetime import date

from dotenv import load_dotenv

load_dotenv()

from backend import ai  # noqa: E402

HOY = date(2026, 12, 2)  # miércoles
AREAS = ["Trabajo", "Casa", "Salud", "Personal"]


@dataclass
class Caso:
    frase: str
    area: str
    fecha: tuple[date, date] | None  # rango aceptado (incluido) o None si no debe haber fecha
    prioridad: int | None = None  # None = cualquiera


def d(dia: int, hasta: int | None = None) -> tuple[date, date]:
    """Rango de días de diciembre de 2026 (un solo día si no se da `hasta`)."""
    return (date(2026, 12, dia), date(2026, 12, hasta or dia))


CASOS = [
    Caso("llamar al fontanero el sábado para lo del grifo", "Casa", d(5)),
    Caso("entregar el informe trimestral al jefe mañana, es urgente", "Trabajo", d(3), 1),
    Caso("pedir cita con el dermatólogo", "Salud", None),
    Caso("comprar regalo de cumpleaños para Ana antes del viernes", "Personal", d(3, 4)),
    Caso("pagar la factura de la luz el día 10", "Casa", d(10)),
    Caso("preparar la reunión con el cliente del lunes", "Trabajo", d(4, 7)),
    Caso("ir a correr 30 minutos hoy", "Salud", d(2)),
    Caso("renovar el pasaporte antes de fin de mes, importante", "Personal", d(30, 31), 1),
    Caso("revisar los contratos pendientes la semana que viene", "Trabajo", d(7, 11)),
    Caso("limpiar el trastero algún día", "Casa", None, 3),
    Caso("tomar la medicación de la tensión esta noche", "Salud", d(2)),
    Caso("leer el libro del club de lectura para el 15 de diciembre", "Personal", d(15)),
]


def evaluar(caso: Caso, p: ai.PropuestaCaptura) -> list[str]:
    fallos = []
    if p.area != caso.area:
        fallos.append(f"área {p.area!r} ≠ {caso.area!r}")
    if caso.fecha is None and p.fecha_limite is not None:
        fallos.append(f"fecha {p.fecha_limite} ≠ sin fecha")
    if caso.fecha is not None and not (
        p.fecha_limite and caso.fecha[0] <= p.fecha_limite <= caso.fecha[1]
    ):
        fallos.append(f"fecha {p.fecha_limite} fuera de {caso.fecha[0]}…{caso.fecha[1]}")
    if caso.prioridad is not None and p.prioridad != caso.prioridad:
        fallos.append(f"prioridad {p.prioridad} ≠ {caso.prioridad}")
    if not p.titulo.strip():
        fallos.append("título vacío")
    return fallos


def main() -> None:
    if not ai.disponible():
        sys.exit("Falta ANTHROPIC_API_KEY en .env")
    print(f"Modelo: {ai.modelo()} · hoy fijado: {HOY} ({ai.contexto_fecha(HOY)})\n")
    aciertos, tiempos = 0, []
    for i, caso in enumerate(CASOS, 1):
        inicio = time.perf_counter()
        try:
            propuesta = ai.capturar(caso.frase, AREAS, HOY)
            fallos = evaluar(caso, propuesta)
            p = propuesta
            resumen = f"{p.titulo} · {p.area} · {p.fecha_limite} · p{p.prioridad}"
        except ai.IAError as e:
            fallos, resumen = [str(e)], "ERROR"
        tiempos.append(time.perf_counter() - inicio)
        aciertos += not fallos
        marca = "✓" if not fallos else "✗"
        print(f"{marca} {i:2}. {caso.frase}\n      → {resumen} ({tiempos[-1]:.1f} s)")
        for fallo in fallos:
            print(f"      ! {fallo}")
    print(f"\nAciertos: {aciertos}/{len(CASOS)} · tiempo máx. {max(tiempos):.1f} s")
    print("OK (objetivo ≥ 10/12)" if aciertos >= 10 else "POR DEBAJO DEL OBJETIVO (≥ 10/12)")


if __name__ == "__main__":
    main()
