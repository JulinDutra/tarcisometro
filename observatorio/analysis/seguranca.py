"""Capítulo "Farda": letalidade policial, com linha de base e contexto de homicídios.

Fonte única para as contagens: estatísticas trimestrais oficiais da SSP-SP.
Mortos pela polícia = PM em serviço + PM de folga + PC em serviço + PC de folga.
Conferido com terceiros: 2023 = 504, 2024 = 813, 2025 = 835 (CNN Brasil / FBSP).
"""

from __future__ import annotations

import pandas as pd

from .. import config, storage
from . import fmt
from .stats import compare_rates, horas_por_evento, pct_change

COMPONENTES = ["mortos_pm_servico", "mortos_pm_folga", "mortos_pc_servico", "mortos_pc_folga"]
VITIMAS_HOMICIDIO_ID = 41  # "Nº DE VÍTIMAS EM HOMICÍDIO DOLOSO (3)"


def governo(ano: int) -> str:
    if ano >= 2023:
        return "Tarcísio"
    if ano >= 2019:
        return "Doria / Rodrigo Garcia"
    return "Alckmin / Márcio França"


def _trimestral() -> pd.DataFrame:
    df = storage.read("SELECT * FROM silver.ssp_letalidade_trimestral")
    wide = df.pivot_table(index=["periodo", "ano", "trimestre", "regiao"], columns="indicador",
                          values="valor", aggfunc="sum").reset_index()
    wide["mortos_total"] = wide[COMPONENTES].sum(axis=1)
    return wide.sort_values(["regiao", "ano", "trimestre"])


def _homicidios_anuais() -> pd.DataFrame:
    df = storage.read(
        "SELECT ano, sum(valor) AS vitimas, count(*) AS meses FROM silver.ssp_ocorrencias_mensais "
        "WHERE delito_id = ? GROUP BY ano ORDER BY ano", [VITIMAS_HOMICIDIO_ID])
    return df


def build() -> dict:
    tri = _trimestral()
    est = tri[tri.regiao == "estado"].copy()
    est["governo"] = est.ano.map(governo)

    completos = est.groupby("ano").size()
    anos_completos = sorted(completos[completos == 4].index)
    ultimo_ano = max(anos_completos)
    anual = (est.groupby("ano")[["mortos_total"] + COMPONENTES].sum().reset_index())
    anual["trimestres"] = anual.ano.map(completos)
    anual["completo"] = anual.trimestres == 4
    anual["governo"] = anual.ano.map(governo)

    hom = _homicidios_anuais()
    anual = anual.merge(hom, on="ano", how="left")
    anual["mortos_por_100_homicidios"] = (anual.mortos_total / anual.vitimas * 100).round(1)

    # Mandato x linha de base, em mortes por trimestre (comparável mesmo com o ano em curso).
    base = est[(est.ano >= config.BASELINE_INICIO.year) & (est.ano <= config.BASELINE_FIM.year)]
    mand = est[est.ano >= config.MANDATO_INICIO.year]
    cmp_base = compare_rates(mand.mortos_total.sum(), len(mand), base.mortos_total.sum(), len(base))

    v = anual.set_index("ano")
    vult = v.loc[ultimo_ano]
    # Uma base só em todo o capítulo: a média anual de 2019–2022, os quatro anos antes do mandato.
    anos_base = [a for a in anos_completos if config.BASELINE_INICIO.year <= a <= config.BASELINE_FIM.year]
    vb = v.loc[anos_base]
    base_mortos = float(vb.mortos_total.mean())
    base_hom = float(vb.vitimas.mean())
    base_razao = round(float(vb.mortos_total.sum() / vb.vitimas.sum() * 100), 1)
    var_base = pct_change(vult.mortos_total, base_mortos)
    var_hom_base = pct_change(vult.vitimas, base_hom)
    maior_desde = next((int(a) for a in sorted(anos_completos, reverse=True)
                        if a < ultimo_ano and v.loc[a, "mortos_total"] >= vult.mortos_total), None)
    h_por_morte = horas_por_evento(vult.mortos_total, 365)
    razoes = v.loc[anos_completos, "mortos_por_100_homicidios"]
    recorde_razao = int(razoes.idxmax())

    # Baixada Santista (Deinter 6): pico em operações e participação no total do estado.
    bx = tri[tri.regiao == "deinter_6"][["periodo", "ano", "trimestre", "mortos_total"]].merge(
        est[["periodo", "mortos_total"]].rename(columns={"mortos_total": "estado"}), on="periodo")
    bx["participacao_pct"] = (bx.mortos_total / bx.estado * 100).round(1)
    bx_base = bx[(bx.ano >= 2019) & (bx.ano <= 2022)]
    part_base = round(bx_base.mortos_total.sum() / bx_base.estado.sum() * 100, 1)
    pico = bx.loc[bx.mortos_total.idxmax()]

    manchete = (
        f"Em {ultimo_ano}, a polícia paulista matou {fmt.n(vult.mortos_total)} pessoas. "
        f"Uma a cada {fmt.horas(h_por_morte)}."
    )
    if maior_desde:
        manchete_sub = f"É o maior número desde {maior_desde}."
    else:
        manchete_sub = f"Nenhum ano desde {min(anos_completos)} teve tantas."

    # A comparação das mortes pela polícia com 2019–2022 vira o cartaz do capítulo; aqui só o contexto.
    linhas_texto = [
        f"Em {ultimo_ano}, os assassinatos (homicídios dolosos) ficaram {fmt.pct(abs(var_hom_base))} "
        f"{'acima' if var_hom_base >= 0 else 'abaixo'} da média de 2019 a 2022.",
        f"Para cada 100 pessoas assassinadas, a polícia matou {fmt.n(base_razao, 1)} de 2019 a 2022 "
        f"e {fmt.n(vult.mortos_por_100_homicidios, 1)} em {ultimo_ano}"
        + (f", a maior proporção desde {min(anos_completos)}." if recorde_razao == ultimo_ano else "."),
    ]
    if cmp_base.veredito == "aumento":
        comparacao = (f"No mandato inteiro, desde 2023, a polícia matou em média {fmt.n(cmp_base.taxa_a, 0)} pessoas por trimestre, "
                      f"contra {fmt.n(cmp_base.taxa_b, 0)} de 2019 a 2022 ({fmt.pct(cmp_base.variacao_pct, sinal=True)}).")
    elif cmp_base.veredito == "queda":
        comparacao = (f"No mandato inteiro, desde 2023, a polícia matou em média {fmt.n(cmp_base.taxa_a, 0)} pessoas por trimestre, "
                      f"abaixo das {fmt.n(cmp_base.taxa_b, 0)} de 2019 a 2022.")
    else:
        comparacao = (f"No mandato inteiro, desde 2023, a polícia matou em média {fmt.n(cmp_base.taxa_a, 0)} pessoas por trimestre, "
                      f"perto das {fmt.n(cmp_base.taxa_b, 0)} de 2019 a 2022.")

    return {
        "id": "seguranca",
        "titulo": "Farda",
        "manchete": manchete,
        "manchete_sub": manchete_sub,
        "texto": linhas_texto,
        "comparacao_baseline": {"texto": comparacao, **cmp_base.dict(),
                                "unidade": "mortes por trimestre",
                                "periodo_a": f"{config.MANDATO_INICIO.year}–{mand.periodo.max()}",
                                "periodo_b": "2019–2022"},
        "kpis": {
            "ultimo_ano_completo": int(ultimo_ano),
            "mortos_ultimo_ano": int(vult.mortos_total),
            "horas_por_morte": h_por_morte,
            "media_base_mortos": round(base_mortos, 1),
            "variacao_vs_base_pct": var_base,
            "variacao_homicidios_vs_base_pct": var_hom_base,
            "maior_desde": maior_desde,
            "mortos_mandato": int(mand.mortos_total.sum()),
            "trimestres_mandato": int(len(mand)),
            "ultimo_trimestre": mand.periodo.max(),
        },
        "serie_anual": [
            {"ano": int(r.ano), "mortos": int(r.mortos_total), "pm_servico": int(r.mortos_pm_servico),
             "pm_folga": int(r.mortos_pm_folga), "pc": int(r.mortos_pc_servico + r.mortos_pc_folga),
             "vitimas_homicidio": None if pd.isna(r.vitimas) else int(r.vitimas),
             "mortos_por_100_homicidios": None if pd.isna(r.mortos_por_100_homicidios) else float(r.mortos_por_100_homicidios),
             "completo": bool(r.completo), "trimestres": int(r.trimestres), "governo": r.governo}
            for r in anual.itertuples()
        ],
        "serie_trimestral": [
            {"periodo": r.periodo, "ano": int(r.ano), "trimestre": int(r.trimestre), "mortos": int(r.mortos_total),
             "pm_servico": int(r.mortos_pm_servico), "governo": r.governo}
            for r in est.itertuples()
        ],
        "baixada": {
            "texto": (f"No {int(pico.trimestre)}º trimestre de {int(pico.ano)}, o pior da região, {fmt.n(pico.mortos_total)} das "
                      f"{fmt.n(pico.estado)} mortes pela polícia no estado aconteceram na Baixada Santista "
                      f"({fmt.pct(pico.participacao_pct, 0)}). De 2019 a 2022, a região respondia por "
                      f"{fmt.pct(part_base, 0)}."),
            "participacao_base_pct": part_base,
            "serie": [{"periodo": r.periodo, "mortos": int(r.mortos_total), "estado": int(r.estado),
                       "participacao_pct": float(r.participacao_pct)} for r in bx.itertuples()],
        },
        "fontes": [
            {"nome": "SSP-SP, estatísticas trimestrais",
             "url": "https://www.ssp.sp.gov.br/estatistica/dados-trimestrais"},
            {"nome": "SSP-SP, ocorrências mensais",
             "url": "https://www.ssp.sp.gov.br/estatistica/dados-mensais"},
        ],
        "notas": [
            "Mortes pela polícia: pessoas mortas por policiais militares e civis, em serviço ou de folga.",
        ],
    }
