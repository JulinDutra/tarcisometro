"""Placar do ano: o que aconteceu do 1º de janeiro até o último dado publicado.

O ano é o do último dado de cada fonte (em janeiro, a SSP ainda mostra o ano anterior), e cada
número vem com o mesmo trecho do ano antes, para comparar meses iguais com meses iguais.
Aqui ficam as fontes que mudam devagar (SSP por mês ou trimestre, Infosiga por mês) e saem no resumo.json.
Alagamentos e acidentes nos trilhos mudam a cada ciclo do plantão (sources/plantao.py, plantao.json).
O texto fica no site; aqui só números, datas e fontes.
"""

from __future__ import annotations

import calendar
from datetime import date
from typing import Callable

import pandas as pd

from .. import horario, storage
from ..sources import curated, infosiga, ssp_mensal, ssp_mulher

POLICIA = ["mortos_pm_servico", "mortos_pm_folga", "mortos_pc_servico", "mortos_pc_folga"]
POLICIAIS = ["policiais_pm_mortos_servico", "policiais_pm_mortos_folga",
             "policiais_pc_mortos_servico", "policiais_pc_mortos_folga"]
SSP_MENSAL = {"url": ssp_mensal.PAGINA, "nome": "SSP-SP, dados mensais"}
SSP_MULHER = {"url": ssp_mulher.PAGINA, "nome": "SSP-SP, violência contra a mulher"}
ROUBOS = [30, 37]  # "total de roubo - outros" (já soma carga e banco) + roubo de veículo
ESTUPRO, ESTUPRO_VULNERAVEL = 36, 131
HOMICIDIO_VITIMAS, LATROCINIO_VITIMAS = 41, 53
ANTES_DO_MANDATO = [2019, 2020, 2021, 2022]  # MANUAL_DE_REDACAO.md: a comparação é com os quatro anos antes de Tarcísio


def _fim_trimestre(ano: int, tri: int) -> date:
    mes = tri * 3
    return date(ano, mes, calendar.monthrange(ano, mes)[1])


def _fim_mes(ano: int, mes: int) -> date:
    return date(ano, mes, calendar.monthrange(ano, mes)[1])


def _no_ano(df: pd.DataFrame, passo: str, fim: Callable[[int, int], date]) -> dict | None:
    """df: ano, passo (mes ou trimestre), n. Soma do começo do ano do último período publicado até ele,
    o mesmo trecho do ano anterior e a média do mesmo trecho de 2019 a 2022. Ano com período faltando no trecho não entra; o ano atual
    com buraco não sai."""
    if df.empty:
        return None
    df = df.sort_values(["ano", passo])
    u = df.iloc[-1]
    ano, ult = int(u.ano), int(u[passo])
    trecho = df[df[passo] <= ult].groupby("ano").agg(n=("n", "sum"), k=(passo, "nunique"))
    trecho = trecho.n[trecho.k == ult]
    if ano not in trecho.index:
        return None
    antes = trecho.drop(ano)
    mandato_antes = [a for a in ANTES_DO_MANDATO if a in trecho.index]
    return {"ano": ano, "total": int(trecho[ano]), "ate": fim(ano, ult),
            "anterior": int(trecho[ano - 1]) if ano - 1 in trecho.index else None,
            "antes_mandato": round(float(trecho[mandato_antes].mean()), 2) if len(mandato_antes) == len(ANTES_DO_MANDATO) else None,
            "maior_desde": int(trecho.index.min()) if len(antes) >= 3 and trecho[ano] > antes.max() else None}


def _trimestral(indicadores: list[str]) -> pd.DataFrame:
    """Só os trimestres em que o estado tem todas as linhas pedidas (PM e PC, serviço e folga)."""
    df = storage.read(
        "SELECT ano, trimestre, sum(valor) AS n, count(DISTINCT indicador) AS ind "
        "FROM silver.ssp_letalidade_trimestral WHERE regiao = 'estado' AND list_contains(?, indicador) "
        "GROUP BY ano, trimestre", [indicadores])
    return df[df.ind == len(indicadores)][["ano", "trimestre", "n"]]


def _policia(fonte: dict) -> dict | None:
    if not storage.table_exists("silver", "ssp_letalidade_trimestral"):
        return None
    r = _no_ano(_trimestral(POLICIA), "trimestre", _fim_trimestre)
    return {**r, "fonte": fonte} if r else None


def _policiais(fonte: dict) -> dict | None:
    if not storage.table_exists("silver", "ssp_letalidade_trimestral"):
        return None
    r = _no_ano(_trimestral(POLICIAIS), "trimestre", _fim_trimestre)
    return {**r, "fonte": fonte} if r else None


def _transito() -> dict | None:
    """O Infosiga só responde por ano civil (ver sources/infosiga.py): o ano corrente até o último mês
    publicado. O ano anterior inteiro vai junto, mas o site não compara ano incompleto com ano inteiro."""
    if not storage.table_exists("silver", "infosiga_obitos_anuais"):
        return None
    df = storage.read("SELECT * FROM silver.infosiga_obitos_anuais ORDER BY ano")
    if df.empty:
        return None
    u = df.iloc[-1]
    ant = df[(df.ano == u.ano - 1) & df.completo]
    return {"ano": int(u.ano), "total": int(u.obitos), "ate": pd.Timestamp(u.ate).date(), "completo": bool(u.completo),
            "ano_anterior_inteiro": int(ant.obitos.iloc[0]) if not ant.empty else None,
            "fonte": {"url": f"{infosiga.SITE}#obitos", "nome": "Infosiga, Detran-SP"}}


def _mensal(ids: list[int]) -> pd.DataFrame:
    """Uma coluna por delito; só entram os meses em que todos os delitos pedidos têm número."""
    df = storage.read("SELECT ano, mes, delito_id, sum(valor) AS n FROM silver.ssp_ocorrencias_mensais "
                      "WHERE grupo = 'criminal' AND list_contains(?, delito_id) AND valor IS NOT NULL "
                      "GROUP BY ano, mes, delito_id", [ids])
    larga = df.pivot_table(index=["ano", "mes"], columns="delito_id", values="n", aggfunc="sum")
    return larga.reindex(columns=ids).dropna().reset_index()


def _crime(ids: list[int]) -> dict | None:
    if not storage.table_exists("silver", "ssp_ocorrencias_mensais"):
        return None
    df = _mensal(ids)
    df["n"] = df[ids].sum(axis=1)
    r = _no_ano(df, "mes", _fim_mes)
    return {**r, "fonte": SSP_MENSAL} if r else None


def _estupros() -> dict | None:
    if not storage.table_exists("silver", "ssp_ocorrencias_mensais"):
        return None
    df = _mensal([ESTUPRO, ESTUPRO_VULNERAVEL])
    df["n"] = df[ESTUPRO]
    r = _no_ano(df, "mes", _fim_mes)
    if not r or not r["total"]:
        return None
    vul = df[(df.ano == r["ano"]) & (df.mes <= r["ate"].month)][ESTUPRO_VULNERAVEL].sum()
    return {**r, "vulneravel": int(vul), "fonte": SSP_MENSAL}


def _feminicidios() -> dict | None:
    if not storage.table_exists("silver", "ssp_violencia_mulher"):
        return None
    df = storage.read("SELECT ano, mes, total AS n FROM silver.ssp_violencia_mulher "
                      "WHERE delito_id = ? AND total IS NOT NULL", [ssp_mulher.FEMINICIDIO])
    r = _no_ano(df, "mes", _fim_mes)
    return {**r, "fonte": SSP_MULHER} if r else None


def _imprensa() -> dict:
    out = {}
    for i in curated.load("placar_imprensa", registrar=False):
        nome = f"{i['veiculo']}, com números {i['dado_de']}" if i["dado_de"] else i["veiculo"]
        out[i["id"]] = {**i, "fonte": {"url": i["fonte_url"], "nome": nome}}
    return out


def build(seg: dict) -> dict:
    ssp = {"url": seg["fontes"][0]["url"], "nome": "SSP-SP, estatísticas trimestrais"}
    return {
        "ano": horario.agora().year,
        "policia": _policia(ssp),
        "policiais": _policiais(ssp),
        "transito": _transito(),
        "feminicidios": _feminicidios(),
        "estupros": _estupros(),
        "homicidios": _crime([HOMICIDIO_VITIMAS]),
        "latrocinios": _crime([LATROCINIO_VITIMAS]),
        "roubos": _crime(ROUBOS),
        "imprensa": _imprensa(),
    }
