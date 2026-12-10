"""Formatação pt-BR para os textos gerados."""

from __future__ import annotations


def n(x: float | int | None, casas: int = 0) -> str:
    if x is None:
        return "—"
    s = f"{x:,.{casas}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def pct(x: float | None, casas: int = 0, sinal: bool = False) -> str:
    if x is None:
        return "—"
    s = n(abs(x) if not sinal else x, casas) + "%"
    return ("+" + s) if sinal and x > 0 else s


def vezes(r: float | None) -> str:
    """1,73 -> '1,7 vez'; 2,6 -> '2,6 vezes'."""
    if r is None:
        return "—"
    v = n(r, 1)
    return f"{v} vez" if round(r, 1) < 2 else f"{v} vezes"


def horas(h: float | None) -> str:
    if h is None:
        return "—"
    if h < 1:
        return f"{n(h * 60)} minutos"
    if h < 48:
        return f"{n(h, 1)} horas"
    return f"{n(h / 24, 1)} dias"
