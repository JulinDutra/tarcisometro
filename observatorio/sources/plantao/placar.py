"""Placar do ano que muda a cada ciclo: alagamentos na capital e acidentes nos trilhos."""

from __future__ import annotations

from collections import Counter
from datetime import date, timedelta

import duckdb

from .. import curated
from .. import status_linhas as sl
from .agenda import cge_feitos
from .silver import existe

CATEGORIAS = ("descarrilamentos", "incendios", "colisoes", "vitimas")
_POR_TIPO = {"descarrilamento": "descarrilamentos", "incendio": "incendios", "colisao": "colisoes"}


def placar_alagamentos(con: duckdb.DuckDBPyConnection, hoje: date) -> dict:
    """Pontos de alagamento na capital no ano, de 1º de janeiro até agora. Só sai completo: dia sem
    leitura não é dia sem alagamento, então com algum dia faltando o número não é publicado."""
    inicio = date(hoje.year, 1, 1)
    feitos = cge_feitos(con)
    n_dias = (hoje - inicio).days  # de 1º de janeiro até ontem
    lidos = sum((inicio + timedelta(days=k)).isoformat() in feitos for k in range(n_dias))
    out = {"ano": hoje.year, "completo": lidos == n_dias, "cobertura": round(lidos / n_dias, 3) if n_dias else 1.0,
           "fonte": {"url": sl.CGE["url"], "nome": "CGE, Prefeitura de São Paulo"}}
    if not out["completo"] or not existe(con, "cge_alagamentos"):
        return out
    total, dias = con.execute("SELECT count(*), count(DISTINCT data) FROM silver.cge_alagamentos WHERE data >= ?",
                              [inicio]).fetchone()
    pior = con.execute("""SELECT data, count(*) AS n FROM silver.cge_alagamentos WHERE data >= ?
                          GROUP BY data ORDER BY n DESC, data DESC LIMIT 1""", [inicio]).fetchone()
    hoje_n = con.execute("SELECT count(*) FROM silver.cge_alagamentos WHERE data = ?", [hoje]).fetchone()[0]
    out.update(total=int(total), dias=int(dias), hoje=int(hoje_n), ate=hoje.isoformat(),
               pior={"data": pior[0].isoformat(), "pontos": int(pior[1]), "url": sl.cge_url_do_dia(pior[0])}
               if pior else None)
    return out


def categoria(i: dict) -> str | None:
    if i["tipo"] in _POR_TIPO:
        return _POR_TIPO[i["tipo"]]
    if (i.get("feridos") or 0) > 0 or (i.get("mortos") or 0) > 0:
        return "vitimas"
    return None


def _data(v) -> date:
    return date.fromisoformat(str(v)[:10])


def _curados(inicio: date) -> tuple[list[dict], date | None]:
    """Casos da lista curada desde `inicio`, e a data mais recente que a lista cobre."""
    itens = [i for i in curated.load("incidentes_notaveis", registrar=False) if i["dominio"] == "trilhos"]
    if not itens:
        return [], None
    eventos = []
    for i in itens:
        d, cat = _data(i["data"]), categoria(i)
        if d >= inicio and cat:
            f = (i.get("fontes") or [{}])[0]
            eventos.append({"data": d, "linhas": set(i["linhas"]), "cat": cat, "url": f.get("url"),
                            "veiculo": f.get("veiculo"), "titulo": i["titulo"]})
    return eventos, max(_data(i["data"]) for i in itens)


def _descarrilamentos_noticiados(con: duckdb.DuckDBPyConnection, depois_de: date,
                                 ja_contados: list[dict]) -> list[dict]:
    """Descarrilamentos do plantão depois da lista curada: 2+ veículos na mesma linha, fora dos já contados."""
    if not existe(con, "plantao_noticias"):
        return []
    nts = con.execute("""SELECT data_evento, linhas, veiculo, url, titulo, publicado FROM silver.plantao_noticias
                         WHERE aceita AND dominio = 'trilhos' AND tipo = 'descarrilamento' AND data_evento > ?
                         ORDER BY publicado""", [depois_de]).fetchall()
    por_linha: dict[tuple[date, str], list] = {}
    for d, linhas, veiculo, url, titulo, _ in nts:
        for l in (linhas or "").split(","):
            if l:
                por_linha.setdefault((d, l), []).append((veiculo, url, titulo))
    novos: list[dict] = []
    for (d, l), lst in sorted(por_linha.items()):
        if len({v for v, _, _ in lst}) < 2:
            continue
        if any(l in e["linhas"] and abs((e["data"] - d).days) <= 2 for e in [*ja_contados, *novos]):
            continue
        v, url, titulo = lst[0]
        novos.append({"data": d, "linhas": {l}, "cat": "descarrilamentos", "url": url, "veiculo": v,
                      "titulo": titulo})
    return novos


def placar_trilhos(con: duckdb.DuckDBPyConnection, ano: int) -> dict | None:
    """Descarrilamentos, incêndios, colisões e casos com feridos ou mortos em trens e metrô no ano.

    Base: a lista curada (cada caso com fonte). Depois da última data curada, entram os
    descarrilamentos do plantão com 2+ veículos na mesma linha, fora dos que a lista já tem
    (mesma linha, até 2 dias de diferença). É contagem de casos noticiados: "pelo menos".
    """
    eventos, horizonte = _curados(date(ano, 1, 1))
    if horizonte is None:
        return None
    eventos = [e for e in eventos if e["data"].year == ano]
    eventos += [e for e in _descarrilamentos_noticiados(con, horizonte, eventos) if e["data"].year == ano]
    if not eventos:
        return None
    ult = max(eventos, key=lambda e: e["data"])
    conta = {c: sum(e["cat"] == c for e in eventos) for c in CATEGORIAS}
    veiculos = [v for v, _ in Counter(e["veiculo"] for e in eventos if e["veiculo"]).most_common()]
    return {"ano": ano, "total": len(eventos), **conta, "veiculos": veiculos,
            "ultimo": {"data": ult["data"].isoformat(), "linhas": sorted(ult["linhas"], key=int), "url": ult["url"],
                       "veiculo": ult["veiculo"], "titulo": ult["titulo"]}}
