"""Comprobaciones estáticas del frontend (regla anti-XSS de CLAUDE.md)."""

import re
from pathlib import Path

JS_DIR = Path(__file__).resolve().parent.parent / "frontend" / "js"
PROHIBIDO = re.compile(r"\.(innerHTML|outerHTML|insertAdjacentHTML)\b|document\.write")


def test_sin_innerhtml_en_frontend():
    for archivo in JS_DIR.glob("*.js"):
        for n, linea in enumerate(archivo.read_text().splitlines(), 1):
            if linea.strip().startswith("//"):
                continue
            assert not PROHIBIDO.search(linea), f"{archivo.name}:{n} usa HTML sin escapar"


def test_sirve_js_y_css(client):
    for ruta in ("/js/api.js", "/js/app.js", "/css/styles.css"):
        assert client.get(ruta).status_code == 200
