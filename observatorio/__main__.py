"""Linha de comando do pipeline.

    python -m observatorio tudo              # coleta, transforma, analisa, exporta
    python -m observatorio coletar-fontes    # só bronze
    python -m observatorio transformar       # bronze -> silver
    python -m observatorio exportar          # silver -> gold -> web/public/data
    python -m observatorio coletar --intervalo 300   # coletor ao vivo do Metrô
    python -m observatorio plantao                   # um ciclo do plantão (status + notícias)
    python -m observatorio vigiar --intervalo 300    # plantão a cada 5 min, sem parar
    python -m observatorio cge-historico --dias 400  # alagamentos antigos do CGE, devagar
    python -m observatorio estado empacotar|restaurar ARQUIVO   # estado entre execuções na nuvem
    python -m observatorio estado semente|semear     # cópia do bronze da SSP, que não responde ao GitHub
"""

from __future__ import annotations

import argparse
import sys
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Protocol

from . import config, export
from .sources import curated, direto_dos_trens, infosiga, metro_live, operador_log, ssp_mensal, ssp_mulher, ssp_trimestral


class Fonte(Protocol):
    """Uma fonte do pipeline diário: baixa para bronze e transforma bronze em silver."""

    def ingest(self) -> object: ...
    def transform(self) -> object: ...


FONTES: Mapping[str, Fonte] = {
    "ssp_trimestral": ssp_trimestral,
    "ssp_mensal": ssp_mensal,
    "ssp_mulher": ssp_mulher,
    "operador_log": operador_log,
    "direto_dos_trens": direto_dos_trens,
    "infosiga": infosiga,
}


def _etapa(nome: str, fn: Callable[[], object]) -> None:
    t = time.monotonic()
    try:
        fn()
        print(f"  ok   {nome} ({time.monotonic() - t:.1f}s)")
    except Exception as exc:  # uma fonte fora do ar não derruba o resto
        print(f"  ERRO {nome}: {exc}", file=sys.stderr)


def coletar_fontes() -> None:
    print("bronze:")
    for nome, mod in FONTES.items():
        _etapa(nome, mod.ingest)
    _etapa("metro_live (foto)", metro_live.snapshot)


def transformar() -> None:
    print("silver:")
    for nome, mod in FONTES.items():
        _etapa(nome, mod.transform)
    _etapa("metro_live", metro_live.transform)
    _etapa("curated", curated.transform)


def exportar() -> None:
    print("gold + site:")
    resumo = export.run()
    for c in resumo["capitulos"]:
        print(f"  {c['titulo']}: {c['manchete']}")


# --- comandos: cada um recebe os argumentos já lidos -------------------------------------

def _tudo(_: argparse.Namespace) -> None:
    coletar_fontes()
    transformar()
    exportar()


def _plantao(_: argparse.Namespace) -> None:
    from .sources import plantao
    print(plantao.resumo_linha(plantao.ciclo()))


def _cge_historico(a: argparse.Namespace) -> None:
    from .sources import plantao
    print(f"CGE: {plantao.historico_cge(a.dias)} dias lidos")


def _vigiar(a: argparse.Namespace) -> None:
    from .sources import plantao
    try:
        plantao.vigiar(max(60, a.intervalo))
    except KeyboardInterrupt:
        print("plantão encerrado")


def _estado(a: argparse.Namespace) -> None:
    from . import estado
    acoes: dict[str, Callable[[], int]] = {
        "empacotar": lambda: estado.empacotar(a.arquivo), "restaurar": lambda: estado.restaurar(a.arquivo),
        "semente": estado.semente, "semear": estado.semear,
    }
    print(f"estado: {acoes[a.acao]()} arquivos ({a.acao})")


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="observatorio")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("tudo").set_defaults(func=_tudo)
    sub.add_parser("coletar-fontes").set_defaults(func=lambda _: coletar_fontes())
    sub.add_parser("transformar").set_defaults(func=lambda _: transformar())
    sub.add_parser("exportar").set_defaults(func=lambda _: exportar())
    c = sub.add_parser("coletar")
    c.add_argument("--intervalo", type=int, default=300)
    c.set_defaults(func=lambda a: metro_live.loop(a.intervalo))
    sub.add_parser("plantao").set_defaults(func=_plantao)
    h = sub.add_parser("cge-historico")
    h.add_argument("--dias", type=int, default=400)
    h.set_defaults(func=_cge_historico)
    v = sub.add_parser("vigiar")
    v.add_argument("--intervalo", type=int, default=config.PLANTAO_INTERVALO_S)
    v.set_defaults(func=_vigiar)
    e = sub.add_parser("estado")
    e.add_argument("acao", choices=["empacotar", "restaurar", "semente", "semear"])
    e.add_argument("arquivo", type=Path, nargs="?")
    e.set_defaults(func=_estado)
    return p


def main(argv: list[str] | None = None) -> None:
    p = _parser()
    a = p.parse_args(argv)
    if a.cmd == "estado" and a.acao in ("empacotar", "restaurar") and a.arquivo is None:
        p.error(f"estado {a.acao} pede o ARQUIVO")
    config.ensure_dirs()
    a.func(a)


if __name__ == "__main__":
    main()
