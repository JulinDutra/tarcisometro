"""Placar do mandato: contagens desde 1º de janeiro de 2023.

Aqui ficam as que mudam devagar (SSP por trimestre, Infosiga por mês) e saem no resumo.json.
Alagamentos e acidentes nos trilhos mudam a cada ciclo do plantão (sources/plantao.py, plantao.json).
O texto fica no site; aqui só números, datas e fontes.
"""

from __future__ import annotations

import calendar
from datetime import date

import pandas as pd

from .. import config, storage
from ..sources import curated, infosiga, ssp_mulher

POLICIAIS = ["policiais_pm_mortos_servico", "policiais_pm_mortos_folga",
             "policiais_pc_mortos_servico", "policiais_pc_mortos_folga"]
BASE = range(config.BASELINE_INICIO.year, config.MANDATO_INICIO.year)  # 2019–2022
ANO_REF_TRANSITO = 2019  # 2020 e 2021 tiveram menos trânsito na pandemia: compara com o último ano antes dela
SSP_MENSAL = {"url": "https://www.ssp.sp.gov.br/estatistica/dados-mensais", "nome": "SSP-SP, dados mensais"}
SSP_MULHER = {"url": ssp_mulher.PAGINA, "nome": "SSP-SP, violência contra a mulher"}
ROUBOS = [30, 37]  # "total de roubo - outros" (já soma carga e banco) + roubo de veículo
ESTUPRO, ESTUPRO_VULNERAVEL = 36, 131
ANO_REF_ROUBO = 2019  # roubos também caíram na pandemia


def _fim_trimestre(ano: int, tri: int) -> date:
    mes = tri * 3
    return date(ano, mes, calendar.monthrange(ano, mes)[1])


def _policiais(fonte: dict) -> dict | None:
    df = storage.read(
        "SELECT ano, trimestre, sum(valor) AS n, count(DISTINCT indicador) AS ind "
        "FROM silver.ssp_letalidade_trimestral WHERE regiao = 'estado' AND list_contains(?, indicador) "
        "GROUP BY ano, trimestre ORDER BY ano, trimestre", [POLICIAIS])
    df = df[df.ind == len(POLICIAIS)]  # só trimestres com as quatro linhas (PM e PC, serviço e folga)
    anual = df.groupby("ano").agg(n=("n", "sum"), tri=("trimestre", "count"))
    mand = df[df.ano >= config.MANDATO_INICIO.year]
    if mand.empty:
        return None
    completos = [a for a in anual.index if a >= config.MANDATO_INICIO.year and anual.tri[a] == 4]
    ult = mand.iloc[-1]
    return {"total": int(mand.n.sum()), "ate": _fim_trimestre(int(ult.ano), int(ult.trimestre)),
            "media_mandato": round(float(anual.n[completos].mean()), 1) if completos else None,
            "anos_mandato": [completos[0], completos[-1]] if completos else None,
            "media_base": round(float(anual.n[[a for a in BASE if a in anual.index]].mean()), 1),
            "base": [BASE[0], BASE[-1]], "fonte": fonte}


def _transito() -> dict | None:
    if not storage.table_exists("silver", "infosiga_obitos_anuais"):
        return None
    df = storage.read("SELECT * FROM silver.infosiga_obitos_anuais ORDER BY ano")
    mand = df[df.ano >= config.MANDATO_INICIO.year]
    completos = df[df.completo & (df.ano >= config.MANDATO_INICIO.year)]
    ref = df[df.ano == ANO_REF_TRANSITO]
    if mand.empty or completos.empty or ref.empty:
        return None
    ult = completos.iloc[-1]
    return {"total": int(mand.obitos.sum()), "ate": pd.Timestamp(mand.ate.iloc[-1]).date(),
            "ultimo_ano": int(ult.ano), "ultimo_ano_obitos": int(ult.obitos),
            "ref_ano": ANO_REF_TRANSITO, "ref_obitos": int(ref.obitos.iloc[0]),
            "fonte": {"url": f"{infosiga.SITE}#obitos", "nome": "Infosiga, Detran-SP"}}


def _fim_mes(ano: int, mes: int) -> date:
    return date(ano, mes, calendar.monthrange(ano, mes)[1])


def _mandato(df: pd.DataFrame) -> pd.DataFrame | None:
    """Meses do mandato, de janeiro de 2023 ao último publicado, sem buraco. Com buraco, nada."""
    mand = df[df.ano >= config.MANDATO_INICIO.year].sort_values(["ano", "mes"])
    if mand.empty:
        return None
    u = mand.iloc[-1]
    esperado = (int(u.ano) - config.MANDATO_INICIO.year) * 12 + int(u.mes)
    return mand if len(mand) == esperado else None


def _anos_completos(df: pd.DataFrame) -> pd.Series:
    anual = df.groupby("ano").agg(n=("n", "sum"), meses=("mes", "count"))
    return anual.n[anual.meses == 12]


def _mensal(ids: list[int]) -> pd.DataFrame:
    """Uma coluna por delito; só entram os meses em que todos os delitos pedidos têm número."""
    df = storage.read("SELECT ano, mes, delito_id, sum(valor) AS n FROM silver.ssp_ocorrencias_mensais "
                      "WHERE grupo = 'criminal' AND list_contains(?, delito_id) AND valor IS NOT NULL "
                      "GROUP BY ano, mes, delito_id", [ids])
    larga = df.pivot_table(index=["ano", "mes"], columns="delito_id", values="n", aggfunc="sum")
    return larga.reindex(columns=ids).dropna().reset_index()


def _roubos() -> dict | None:
    if not storage.table_exists("silver", "ssp_ocorrencias_mensais"):
        return None
    df = _mensal(ROUBOS)
    df["n"] = df[ROUBOS].sum(axis=1)
    mand, anos = _mandato(df), _anos_completos(df)
    completos = [a for a in anos.index if a >= config.MANDATO_INICIO.year]
    if mand is None or not completos or ANO_REF_ROUBO not in anos.index:
        return None
    u, ult = mand.iloc[-1], completos[-1]
    return {"total": int(mand.n.sum()), "ate": _fim_mes(int(u.ano), int(u.mes)),
            "ultimo_ano": int(ult), "ultimo_ano_n": int(anos[ult]),
            "ref_ano": ANO_REF_ROUBO, "ref_n": int(anos[ANO_REF_ROUBO]), "fonte": SSP_MENSAL}


def _estupros() -> dict | None:
    if not storage.table_exists("silver", "ssp_ocorrencias_mensais"):
        return None
    df = _mensal([ESTUPRO, ESTUPRO_VULNERAVEL])
    df["n"] = df[ESTUPRO]
    mand = _mandato(df)
    if mand is None or not mand.n.sum():
        return None
    u = mand.iloc[-1]
    return {"total": int(mand.n.sum()), "vulneravel": int(mand[ESTUPRO_VULNERAVEL].sum()),
            "ate": _fim_mes(int(u.ano), int(u.mes)), "fonte": SSP_MENSAL}


def _feminicidios() -> dict | None:
    if not storage.table_exists("silver", "ssp_violencia_mulher"):
        return None
    df = storage.read("SELECT ano, mes, total AS n FROM silver.ssp_violencia_mulher "
                      "WHERE delito_id = ? AND total IS NOT NULL ORDER BY ano, mes", [ssp_mulher.FEMINICIDIO])
    mand, anos = _mandato(df), _anos_completos(df)
    completos = [a for a in anos.index if a >= config.MANDATO_INICIO.year]
    if mand is None or not completos:
        return None
    u, ult = mand.iloc[-1], completos[-1]
    outros = anos.drop(ult)
    return {"total": int(mand.n.sum()), "ate": _fim_mes(int(u.ano), int(u.mes)),
            "ultimo_ano": int(ult), "ultimo_ano_n": int(anos[ult]),
            "maior_da_serie": bool(outros.empty or anos[ult] > outros.max()), "serie_desde": int(anos.index.min()),
            "fonte": SSP_MULHER}


def _imprensa() -> dict:
    out = {}
    for i in curated.load("placar_imprensa", registrar=False):
        out[i["id"]] = {**i, "fonte": {"url": i["fonte_url"], "nome": f"{i['veiculo']}, com dados {i['dado_de']}"}}
    return out


def build(seg: dict) -> dict:
    k = seg["kpis"]
    ssp = {"url": seg["fontes"][0]["url"], "nome": "SSP-SP, estatísticas trimestrais"}
    ano, tri = k["ultimo_trimestre"].split("Q")
    return {
        "desde": config.MANDATO_INICIO,
        "policia": {"total": k["mortos_mandato"], "ate": _fim_trimestre(int(ano), int(tri)), "fonte": ssp},
        "policiais": _policiais(ssp),
        "transito": _transito(),
        "feminicidios": _feminicidios(),
        "estupros": _estupros(),
        "roubos": _roubos(),
        "imprensa": _imprensa(),
    }
