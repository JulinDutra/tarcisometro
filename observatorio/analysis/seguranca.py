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
        manchete_sub = "É o maior número da série oficial iniciada em 2017."

    def direcao(x: float) -> str:
        return f"{fmt.pct(abs(x))} {'a mais' if x >= 0 else 'a menos'}"

    linhas_texto = [
        f"Nos quatro anos antes do mandato, de 2019 a 2022, a polícia matou em média {fmt.n(base_mortos, 0)} pessoas por ano. "
        f"Em {ultimo_ano}, foram {direcao(var_base)}.",
        f"Na mesma comparação, as vítimas de homicídio doloso foram {direcao(var_hom_base)}.",
        f"Para cada 100 vítimas de homicídio, a polícia matou {fmt.n(base_razao, 1)} pessoas em 2019–2022 "
        f"e {fmt.n(vult.mortos_por_100_homicidios, 1)} em {ultimo_ano}"
        + (", a maior proporção da série." if recorde_razao == ultimo_ano else "."),
    ]
    if cmp_base.veredito == "aumento":
        comparacao = (f"Contando o mandato inteiro, desde 2023: {fmt.n(cmp_base.taxa_a, 0)} mortes por trimestre, contra "
                      f"{fmt.n(cmp_base.taxa_b, 0)} em 2019–2022 ({fmt.pct(cmp_base.variacao_pct, sinal=True)}).")
    elif cmp_base.veredito == "queda":
        comparacao = (f"Na média do mandato, são {fmt.n(cmp_base.taxa_a, 0)} mortes por trimestre, abaixo das "
                      f"{fmt.n(cmp_base.taxa_b, 0)} de 2019–2022. Esse dado é a favor do governo, e fica aqui.")
    else:
        comparacao = (f"Na média do mandato inteiro ({fmt.n(cmp_base.taxa_a, 0)} por trimestre) o número fica "
                      f"perto da média de 2019–2022 ({fmt.n(cmp_base.taxa_b, 0)}). O que mudou foi a direção: "
                      f"a queda que vinha até 2022 virou alta.")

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
            "texto": (f"No pior trimestre ({int(pico.trimestre)}º de {int(pico.ano)}), a Baixada Santista concentrou "
                      f"{fmt.n(pico.mortos_total)} das {fmt.n(pico.estado)} mortes pela polícia do estado "
                      f"({fmt.pct(pico.participacao_pct, 1)}). Em 2019–2022, a região respondia por "
                      f"{fmt.pct(part_base, 1)} do total."),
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
            "Mortos pela polícia = pessoas mortas em confronto com PM e PC em serviço + mortas por policiais de folga.",
            "Homicídio doloso exclui mortes por intervenção policial (nota 8 da SSP); as duas séries não se sobrepõem.",
            (f"Ano {int(anual.ano.max())} parcial: {int(completos.iloc[-1])} "
             f"{'trimestre publicado' if int(completos.iloc[-1]) == 1 else 'trimestres publicados'}."),
        ],
    }
