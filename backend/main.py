"""Aplicación FastAPI: API en /api y frontend estático en /."""

import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.db import crear_tablas
from backend.routers import areas, backup, ia, revision, stats, tareas

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    crear_tablas()
    yield


app = FastAPI(title="Gestor de Vida", lifespan=lifespan)


@app.middleware("http")
async def exigir_pin(request: Request, call_next):
    """Si APP_PIN está definido, todas las rutas /api exigen la cabecera X-App-Pin."""
    pin = os.getenv("APP_PIN", "")
    if pin and request.url.path.startswith("/api"):
        enviado = request.headers.get("X-App-Pin", "")
        if not secrets.compare_digest(enviado.encode(), pin.encode()):
            return JSONResponse({"detail": "PIN incorrecto o ausente"}, status_code=401)
    return await call_next(request)


@app.get("/api/health")
def health() -> dict[str, bool]:
    return {"ok": True}


app.include_router(areas.router)
app.include_router(tareas.router)
app.include_router(backup.router)
app.include_router(stats.router)
app.include_router(ia.router)
app.include_router(revision.router)

app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
