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
from ..sources import infosiga

POLICIAIS = ["policiais_pm_mortos_servico", "policiais_pm_mortos_folga",
             "policiais_pc_mortos_servico", "policiais_pc_mortos_folga"]
BASE = range(config.BASELINE_INICIO.year, config.MANDATO_INICIO.year)  # 2019–2022
ANO_REF_TRANSITO = 2019  # 2020 e 2021 tiveram menos trânsito na pandemia: compara com o último ano antes dela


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


def build(seg: dict) -> dict:
    k = seg["kpis"]
    ssp = {"url": seg["fontes"][0]["url"], "nome": "SSP-SP, estatísticas trimestrais"}
    ano, tri = k["ultimo_trimestre"].split("Q")
    return {
        "desde": config.MANDATO_INICIO,
        "policia": {"total": k["mortos_mandato"], "ate": _fim_trimestre(int(ano), int(tri)), "fonte": ssp},
        "policiais": _policiais(ssp),
        "transito": _transito(),
    }
