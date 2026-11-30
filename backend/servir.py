"""Arranque de la app, con la regla 14 de CLAUDE.md aplicada.

python -m backend.servir          # solo este ordenador (127.0.0.1)
python -m backend.servir --red    # accesible desde el móvil; exige APP_PIN en .env
"""

import argparse
import os
import socket
import sys

import uvicorn
from dotenv import load_dotenv


def ip_local() -> str:
    """IP de este ordenador en la red de casa (sin enviar nada: UDP no conecta)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 80))
            return s.getsockname()[0]
        except OSError:
            return "<IP-de-este-ordenador>"


def main(argv: list[str] | None = None) -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Arranca el Gestor de Vida")
    parser.add_argument("--red", action="store_true", help="escuchar en la red local (0.0.0.0)")
    parser.add_argument("--puerto", type=int, default=8000)
    parser.add_argument("--recargar", action="store_true", help="recarga al cambiar el código")
    args = parser.parse_args(argv)

    host = "127.0.0.1"
    if args.red:
        if not os.getenv("APP_PIN"):
            sys.exit(
                "ABORTADO: para abrir la app en la red define APP_PIN en .env "
                "(cualquiera en tu wifi podría ver y borrar tus tareas)."
            )
        host = "0.0.0.0"
        print(f"Desde el móvil (misma wifi): http://{ip_local()}:{args.puerto}")
    uvicorn.run("backend.main:app", host=host, port=args.puerto, reload=args.recargar)


if __name__ == "__main__":
    main()
