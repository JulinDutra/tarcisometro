"""Do silver ao plantao.json: episódios, grupos de notícias, contador, status e fontes ativas."""

from __future__ import annotations

from datetime import datetime, timedelta

import duckdb
import pandas as pd

from ... import config, horario
from ...arquivos import publicar_json
from ...transform import plantao as tp
from .. import status_linhas as sl
from .placar import placar_alagamentos, placar_trilhos

_NOMES_URL = {f.url: f.nome for f in sl.FONTES.values()}
_NOMES_FONTE = {k: f.nome for k, f in sl.FONTES.items()}


def _nulo(v):
    """NaN/NaT do pandas -> None (NaN não é JSON válido)."""
    try:
        return None if pd.isna(v) else v
    except (TypeError, ValueError):  # listas e afins
        return v


def _limpar(o):
    if isinstance(o, dict):
        return {k: _limpar(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_limpar(v) for v in o]
    return None if isinstance(o, float) and o != o else o


def _python(v):
    return v.to_pydatetime() if isinstance(v, pd.Timestamp) else v


def _noticia(r: dict) -> dict:
    r = {k: _nulo(v) for k, v in r.items()}
    return {"id": r["id"], "titulo": r["titulo"], "url": r["url"], "url_google": r["url_google"],
            "veiculo": r["veiculo"], "publicado": pd.Timestamp(r["publicado"]).to_pydatetime(),
            "data_evento": pd.Timestamp(r["data_evento"]).date(), "dominio": r["dominio"],
            "linhas": [l for l in (r["linhas"] or "").split(",") if l], "operador": r["operador"],
            "tipo": r["tipo"]}


def _eventos(con: duckdb.DuckDBPyConnection, desde: datetime):
    leituras = con.execute("SELECT * FROM silver.status_leituras WHERE momento >= ?", [desde]).df()
    ev_status = tp.eventos_de_status(tp.log_status(leituras), _NOMES_URL)
    of = con.execute("SELECT * FROM silver.status_ocorrencias_oficiais WHERE inicio >= ?", [desde]).df()
    of_dicts = [{k: _python(_nulo(v)) for k, v in r.items()} for r in of.to_dict("records")]
    eventos = tp.fundir_oficiais(ev_status, tp.eventos_de_declaracoes(of_dicts, _NOMES_FONTE))
    nts = con.execute("""SELECT * FROM silver.plantao_noticias WHERE aceita AND data_evento >= ?
                         AND publicado IS NOT NULL""", [desde.date()]).df()
    grupos = tp.agrupar([_noticia(r) for r in nts.to_dict("records")])
    cge = con.execute("SELECT * FROM silver.cge_alagamentos WHERE data >= ?", [desde.date()]).df()
    cge_l = [{"data": pd.Timestamp(r["data"]).date(), "inicio": pd.Timestamp(r["inicio"]).to_pydatetime(),
              "transitavel": bool(r["transitavel"])} for r in cge.to_dict("records")]
    tp.vincular(grupos, eventos, {p["data"] for p in cge_l})
    return leituras, eventos, grupos, cge_l


def _tipo_de_fonte(fonte: str) -> str:
    if fonte in config.GOOGLE_NEWS_QUERIES:
        return "busca"
    return "imprensa" if fonte in config.NOTICIAS_FEEDS else "oficial"


def _fontes_ativas(con: duckdb.DuckDBPyConnection) -> list[dict]:
    df = con.execute("""SELECT fonte, nome, url, ok, lido_em, erro FROM silver.plantao_coletas
                        QUALIFY row_number() OVER (PARTITION BY fonte ORDER BY lido_em DESC) = 1""").df()
    ordem: dict[str, int] = {}
    for k, f in enumerate([*sl.FONTES, "cge", *config.GOOGLE_NEWS_QUERIES, *config.NOTICIAS_FEEDS]):
        ordem.setdefault(f, k)
    df["_o"] = df.fonte.map(lambda f: ordem.get(f, 999))
    return [{"nome": r.nome, "url": r.url, "ok": bool(r.ok), "tipo": _tipo_de_fonte(r.fonte),
             "lido_em": horario.iso(pd.Timestamp(r.lido_em).to_pydatetime()),
             "erro": r.erro if isinstance(r.erro, str) else None}
            for r in df.sort_values("_o").itertuples(index=False)]


def calcular(con: duckdb.DuckDBPyConnection) -> dict:
    agora = horario.agora()
    hoje = agora.date()
    leituras, eventos, grupos, cge = _eventos(con, agora - timedelta(days=10))
    cont = tp.contador(tp.eventos_contados(eventos, grupos), hoje)
    if cont["ultima"] is None:  # nada em 10 dias: procura mais longe só para o "dias sem falha"
        _, ev90, gr90, _ = _eventos(con, agora - timedelta(days=90))
        longe = tp.contador(tp.eventos_contados(ev90, gr90), hoje)
        cont["dias_desde_a_ultima"], cont["ultima"] = longe["dias_desde_a_ultima"], longe["ultima"]
    return {
        "atualizado": horario.iso(agora),
        "contador": cont,
        "status": tp.status_atual(leituras),
        "ocorrencias": tp.ocorrencias(eventos, grupos, cge, hoje),
        "fontes_ativas": _fontes_ativas(con),
        "placar": {"alagamentos": placar_alagamentos(con, hoje), "trilhos": placar_trilhos(con, hoje.year)},
    }


def gravar_json(payload: dict) -> None:
    publicar_json("plantao", _limpar(payload), default=None, allow_nan=False)
