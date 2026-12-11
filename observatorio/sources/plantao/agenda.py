"""O que ler em cada ciclo: dias do CGE ainda abertos e a janela da busca do Google Notícias."""

from __future__ import annotations

import os
import time
from datetime import date, timedelta

import duckdb

from ... import config, horario
from .silver import existe


def cge_feitos(con: duckdb.DuckDBPyConnection) -> set[str]:
    """Dias do CGE já lidos depois de terminar (a lista do dia não muda mais)."""
    if not existe(con, "plantao_coletas"):
        return set()
    return {k for (k,) in con.execute(
        """SELECT DISTINCT chave FROM silver.plantao_coletas WHERE fonte = 'cge' AND ok
           AND lido_em >= CAST(try_strptime(chave, '%Y-%m-%d') AS TIMESTAMP) + INTERVAL 1 DAY""").fetchall()}


def dias_cge_pendentes(con: duckdb.DuckDBPyConnection, hoje: date) -> list[date]:
    """Hoje sempre; dias anteriores (até 7) só se ainda não foram lidos depois de terminar."""
    feitos = cge_feitos(con)
    dias = [hoje]
    for k in range(1, config.PLANTAO_JANELA_DIAS + 1):
        d = hoje - timedelta(days=k)
        if d.isoformat() not in feitos:
            dias.append(d)
    return dias


def dias_cge_historicos(con: duckdb.DuckDBPyConnection, hoje: date, n: int) -> list[date]:
    """Até n dias antigos ainda não lidos, do mais recente ao mais antigo: o mandato, depois 2019–2022."""
    feitos = cge_feitos(con)
    dias, d = [], hoje - timedelta(days=config.PLANTAO_JANELA_DIAS + 1)
    while d >= config.BASELINE_INICIO and len(dias) < n:
        if d.isoformat() not in feitos:
            dias.append(d)
        d -= timedelta(days=1)
    return dias


def janela_google(con: duckdb.DuckDBPyConnection) -> str:
    """when:7d na primeira carga (ou depois de 36 h sem ler o Google); when:2d no resto."""
    if existe(con, "plantao_coletas"):
        ult = con.execute("""SELECT max(lido_em) FROM silver.plantao_coletas
                             WHERE fonte LIKE 'gn_%' AND ok""").fetchone()[0]
        if ult is not None and horario.agora() - ult < timedelta(hours=36):
            return "when:2d"
    return "when:7d"


# --- carga longa do histórico do CGE ----------------------------------------------------------
# Enquanto ela roda, o plantão não lê dias antigos: os dois juntos passariam do limite do CGE.

_TRAVA_VALIDA_S = 900


def historico_em_andamento() -> bool:
    try:
        return time.time() - config.CGE_HIST_TRAVA.stat().st_mtime < _TRAVA_VALIDA_S
    except OSError:
        return False


class TravaDoHistorico:
    """Arquivo-trava da carga longa: criado ao entrar no `with`, renovado a cada lote, apagado ao sair."""

    def __enter__(self) -> TravaDoHistorico:
        self.renovar()
        return self

    def __exit__(self, *_: object) -> None:
        config.CGE_HIST_TRAVA.unlink(missing_ok=True)

    def renovar(self) -> None:
        config.CGE_HIST_TRAVA.write_text(str(os.getpid()), encoding="utf-8")
