"""Plantão ao vivo: status oficial de todas as linhas + notícias + contador de falhas.

    python -m observatorio plantao                  # um ciclo
    python -m observatorio vigiar --intervalo 300   # um ciclo a cada 5 min, para sempre

Cada ciclo:
  1. lê o status oficial de cada operador (status_linhas.FONTES) e os pontos de alagamento do CGE;
  2. lê o Google Notícias e os feeds dos veículos (noticias.py);
  3. guarda cada resposta em bronze (coleta.py);
  4. atualiza silver: status_leituras (só acrescenta), status_ocorrencias_oficiais,
     cge_alagamentos, plantao_noticias e plantao_coletas (+ Parquet de cada uma) (silver.py);
  5. calcula episódios, grupos de notícias, confirmação e contador (calculo.py, transform/plantao.py)
     e grava plantao.json em data/gold e web/public/data.

Uma fonte fora do ar não derruba o ciclo: ela aparece com ok=false em "fontes_ativas".
"""

from __future__ import annotations

import sys
import time

from ... import config, horario, storage
from .. import curated  # noqa: F401  (os testes trocam curated.load por aqui)
from .agenda import (TravaDoHistorico, dias_cge_historicos, dias_cge_pendentes, historico_em_andamento,
                     janela_google)
from .calculo import calcular, gravar_json
from .coleta import Bronze, Coleta, Coletor
from .placar import categoria, placar_alagamentos, placar_trilhos
from .silver import SCHEMAS, criar_tabelas, existe, gravar_silver, inserir

__all__ = ["SCHEMAS", "Bronze", "Coleta", "Coletor", "calcular", "categoria", "ciclo", "criar_tabelas",
           "dias_cge_historicos", "dias_cge_pendentes", "existe", "gravar_json", "gravar_silver",
           "historico_cge", "inserir", "placar_alagamentos", "placar_trilhos", "resumo_linha", "vigiar"]

_TENTATIVAS_DE_CONEXAO = 4  # o DuckDB aceita um escritor por vez: espera se outro processo estiver gravando


def _conectar():
    return storage.connect(tentativas=_TENTATIVAS_DE_CONEXAO)


def ciclo(feeds_sempre: bool = True, coletor: Coletor | None = None) -> dict:
    """Um ciclo completo. Só levanta exceção se o armazém estiver inacessível."""
    coletor = coletor or Coletor()
    config.ensure_dirs()
    hoje = horario.agora().date()
    with _conectar() as con:
        criar_tabelas(con)
        dias_cge = dias_cge_pendentes(con, hoje)
        dias_hist = [] if historico_em_andamento() else dias_cge_historicos(con, hoje, config.CGE_HIST_DIAS)
        janela = janela_google(con)
    leituras, oficiais, c_status = coletor.status()
    cge, c_cge = coletor.cge(dias_cge, dias_hist)
    itens, c_news = coletor.noticias(janela, feeds_sempre)
    coletas = c_status + c_cge + c_news
    with _conectar() as con:
        info = gravar_silver(con, leituras, oficiais, cge, itens, coletas)
        payload = calcular(con)
    gravar_json(payload)
    erros = sorted({c.fonte for c in coletas if not c.ok})
    return {"payload": payload, "coletas": len(coletas), "erros": erros, "itens_lidos": len(itens),
            "status_fontes_ok": sum(c.ok for c in c_status), "status_fontes": len(c_status), **info}


def historico_cge(max_dias: int, lote: int = 30, coletor: Coletor | None = None) -> int:
    """Carga longa do histórico do CGE, em lotes. Para quando acaba ou no primeiro erro."""
    coletor = coletor or Coletor()
    config.ensure_dirs()
    lidos = 0
    with TravaDoHistorico() as trava:
        while lidos < max_dias:
            trava.renovar()
            with _conectar() as con:
                criar_tabelas(con)
                dias = dias_cge_historicos(con, horario.agora().date(), min(lote, max_dias - lidos))
            if not dias:
                break
            cge, coletas = coletor.cge([], dias)
            with _conectar() as con:
                gravar_silver(con, [], [], cge, [], coletas)
            lidos += len(cge)
            print(f"{horario.agora():%H:%M:%S} CGE: {len(cge)} dias ({dias[-1]} a {dias[0]}), {lidos} no total",
                  flush=True)
            if len(cge) < len(dias):
                erro = next((c.erro for c in coletas if not c.ok), "")
                print(f"CGE parou de responder ({erro}). Tente mais tarde.", file=sys.stderr, flush=True)
                break
    return lidos


def resumo_linha(r: dict) -> str:
    p = r["payload"]
    c = p["contador"]
    aceitas = sum(1 for o in p["ocorrencias"] if o["origem"] == "noticia")
    txt = (f"{horario.agora():%H:%M:%S} status {r['status_fontes_ok']}/{r['status_fontes']} fontes, "
           f"{len(p['status'])} linhas | notícias {r['itens_lidos']} lidas, {r['noticias_novas']} novas | "
           f"ocorrências {len(p['ocorrencias'])} ({aceitas} só de notícia) | dias_desde_a_ultima={c['dias_desde_a_ultima']} "
           f"hoje={c['falhas_hoje']} 7d={c['falhas_7d']}")
    if r["erros"]:
        txt += f" | falharam: {', '.join(r['erros'])}"
    return txt


def vigiar(intervalo_s: int = config.PLANTAO_INTERVALO_S) -> None:
    print(f"plantão: um ciclo a cada {intervalo_s} s (Ctrl+C para parar)", flush=True)
    coletor = Coletor()  # o mesmo entre ciclos: lembra quando cada feed foi lido
    primeiro = True
    while True:
        t0 = time.monotonic()
        try:
            print(resumo_linha(ciclo(feeds_sempre=primeiro, coletor=coletor)), flush=True)
            primeiro = False
        except KeyboardInterrupt:
            raise
        except Exception as exc:  # nem o armazém travado derruba o laço
            print(f"{horario.agora():%H:%M:%S} ERRO no ciclo: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
        time.sleep(max(5.0, intervalo_s - (time.monotonic() - t0)))
