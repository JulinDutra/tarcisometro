"""Hora de São Paulo (UTC-3 fixo). Internamente tudo é datetime ingênuo no horário de SP;
o fuso só aparece na saída, em ISO-8601 com "-03:00"."""

from __future__ import annotations

import re
from datetime import date, datetime, timezone

from . import config


def agora() -> datetime:
    """Agora em SP, sem fuso (segundos inteiros)."""
    return datetime.now(config.TZ_SP).replace(tzinfo=None, microsecond=0)


def para_sp(dt: datetime | None) -> datetime | None:
    """Converte para horário de SP ingênuo. Datetime ingênuo já é tratado como SP."""
    if dt is None:
        return None
    if dt.tzinfo is not None:
        dt = dt.astimezone(config.TZ_SP).replace(tzinfo=None)
    return dt


def utc_para_sp(dt: datetime) -> datetime:
    """Datetime ingênuo em UTC -> SP ingênuo."""
    return dt.replace(tzinfo=timezone.utc).astimezone(config.TZ_SP).replace(tzinfo=None)


def iso(dt: datetime | date | None) -> str | None:
    """ISO-8601 com -03:00. Data pura sai como "AAAA-MM-DD" (hora desconhecida)."""
    if dt is None:
        return None
    if isinstance(dt, datetime):
        return dt.replace(tzinfo=config.TZ_SP, microsecond=0).isoformat()
    return dt.isoformat()


_FRACAO = re.compile(r"(\.\d{6})\d+")


def ler_iso(texto: str | None) -> datetime | None:
    """Lê ISO-8601 com ou sem fuso e com até 7 casas decimais (formato .NET)."""
    if not texto:
        return None
    try:
        return para_sp(datetime.fromisoformat(_FRACAO.sub(r"\1", texto.strip())))
    except ValueError:
        return None
