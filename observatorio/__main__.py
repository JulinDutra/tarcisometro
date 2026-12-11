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
from pathlib import Path

from . import config, export
from .sources import curated, direto_dos_trens, infosiga, metro_live, operador_log, ssp_mensal, ssp_mulher, ssp_trimestral

FONTES = {
    "ssp_trimestral": ssp_trimestral,
    "ssp_mensal": ssp_mensal,
    "ssp_mulher": ssp_mulher,
    "operador_log": operador_log,
    "direto_dos_trens": direto_dos_trens,
    "infosiga": infosiga,
}


def _etapa(nome: str, fn) -> None:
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


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="observatorio")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("tudo")
    sub.add_parser("coletar-fontes")
    sub.add_parser("transformar")
    sub.add_parser("exportar")
    c = sub.add_parser("coletar")
    c.add_argument("--intervalo", type=int, default=300)
    sub.add_parser("plantao")
    h = sub.add_parser("cge-historico")
    h.add_argument("--dias", type=int, default=400)
    v = sub.add_parser("vigiar")
    v.add_argument("--intervalo", type=int, default=config.PLANTAO_INTERVALO_S)
    e = sub.add_parser("estado")
    e.add_argument("acao", choices=["empacotar", "restaurar", "semente", "semear"])
    e.add_argument("arquivo", type=Path, nargs="?")
    a = p.parse_args(argv)

    config.ensure_dirs()
    if a.cmd == "tudo":
        coletar_fontes(); transformar(); exportar()
    elif a.cmd == "coletar-fontes":
        coletar_fontes()
    elif a.cmd == "transformar":
        transformar()
    elif a.cmd == "exportar":
        exportar()
    elif a.cmd == "coletar":
        metro_live.loop(a.intervalo)
    elif a.cmd == "plantao":
        from .sources import plantao
        print(plantao.resumo_linha(plantao.ciclo()))
    elif a.cmd == "cge-historico":
        from .sources import plantao
        print(f"CGE: {plantao.historico_cge(a.dias)} dias lidos")
    elif a.cmd == "vigiar":
        from .sources import plantao
        try:
            plantao.vigiar(max(60, a.intervalo))
        except KeyboardInterrupt:
            print("plantão encerrado")
    elif a.cmd == "estado":
        from . import estado
        if a.acao in ("empacotar", "restaurar") and a.arquivo is None:
            p.error(f"estado {a.acao} pede o ARQUIVO")
        if a.acao == "empacotar":
            n = estado.empacotar(a.arquivo)
        elif a.acao == "restaurar":
            n = estado.restaurar(a.arquivo)
        elif a.acao == "semente":
            n = estado.semente()
        else:
            n = estado.semear()
        print(f"estado: {n} arquivos ({a.acao})")


if __name__ == "__main__":
    main()
