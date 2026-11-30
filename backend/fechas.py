"""Fechas en hora local (TZ, por defecto Europe/Madrid) y semanas ISO."""

import os
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo


def zona() -> ZoneInfo:
    return ZoneInfo(os.getenv("TZ") or "Europe/Madrid")


def ahora() -> datetime:
    """Momento actual en UTC. Los tests lo sustituyen con monkeypatch."""
    return datetime.now(UTC)


def a_local(momento: datetime) -> datetime:
    if momento.tzinfo is None:  # por si SQLite devuelve un datetime sin zona: es UTC
        momento = momento.replace(tzinfo=UTC)
    return momento.astimezone(zona())


def hoy_local(momento: datetime | None = None) -> date:
    return a_local(momento or ahora()).date()


def semana_iso(dia: date) -> tuple[date, date]:
    """Lunes y domingo de la semana ISO que contiene `dia`."""
    lunes = dia - timedelta(days=dia.isoweekday() - 1)
    return lunes, lunes + timedelta(days=6)
