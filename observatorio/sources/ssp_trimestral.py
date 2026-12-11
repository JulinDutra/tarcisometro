"""SSP-SP, estatísticas trimestrais (Res. SSP 516/2000).

Fonte primária oficial. Cada trimestre é um HTML estático publicado em
https://www.ssp.sp.gov.br/assets/estatistica/trimestral/arquivos/AAAA-T.htm

Extraímos as linhas de letalidade e vitimização ligadas à ação policial:
  - pessoas mortas em confronto com a PM / PC em serviço
  - pessoas mortas por policiais de folga
  - pessoas feridas em confronto em serviço
por região: Capital, Grande SP, Interior, Deinter 1..10 e Estado.

Checagens: Capital + Grande SP + Interior = Estado, e soma dos Deinters = Interior.
"""

from __future__ import annotations

import re
from datetime import date

import lxml.html
import pandas as pd

from .. import config, http, storage

SOURCE = "ssp_trimestral"
BASE = "https://www.ssp.sp.gov.br/assets/estatistica/trimestral/arquivos/{ano}-{tri:02d}.htm"
PRIMEIRO_ANO = 2017

# Divisão regional usada pela SSP (Departamentos de Polícia Judiciária do Interior).
DEINTER = {
    1: "São José dos Campos",
    2: "Campinas",
    3: "Ribeirão Preto",
    4: "Bauru",
    5: "São José do Rio Preto",
    6: "Santos (Baixada Santista)",
    7: "Sorocaba",
    8: "Presidente Prudente",
    9: "Piracicaba",
    10: "Araçatuba",
}
REGIOES = (
    ["capital", "grande_sp", "interior"] + [f"deinter_{i}" for i in range(1, 11)] + ["estado"]
)

# Rótulo da SSP (normalizado) -> indicador canônico
INDICADORES = {
    "pessoas mortas em confronto com a policia militar em servico": "mortos_pm_servico",
    "pessoas mortas por policiais militares de folga": "mortos_pm_folga",
    "pessoas mortas em confronto com a policia civil em servico": "mortos_pc_servico",
    "pessoas mortas por policiais civis de folga": "mortos_pc_folga",
    "pessoas feridas em confronto com a policia militar em servico": "feridos_pm_servico",
    "pessoas feridas em confronto com a policia civil em servico": "feridos_pc_servico",
    "policiais militares mortos em servico": "policiais_pm_mortos_servico",
    "policiais civis mortos em servico": "policiais_pc_mortos_servico",
    "policiais militares mortos de folga": "policiais_pm_mortos_folga",
    "policiais civis mortos de folga": "policiais_pc_mortos_folga",
}

_ACCENTS = str.maketrans("áàâãéêíóôõúçÁÀÂÃÉÊÍÓÔÕÚÇ", "aaaaeeiooouc" + "AAAAEEIOOOUC")


def _norm(label: str) -> str:
    label = re.sub(r"\(\s*\d+[A-Z]?\s*\)", " ", label)  # remove notas "(8)", "(8A)"
    label = label.translate(_ACCENTS).lower()
    return re.sub(r"\s+", " ", label).strip()


def _num(cell: str) -> int | None:
    cell = cell.strip().replace(".", "").replace("\xa0", "")
    if cell in ("", "-", "--", "...", "x"):
        return None
    try:
        return int(cell)
    except ValueError:
        return None


def ingest(refresh_recent: bool = True) -> list[tuple[int, int]]:
    """Baixa todos os trimestres publicados. Refaz os 4 mais recentes (a SSP retifica)."""
    hoje = date.today()
    got: list[tuple[int, int]] = []
    recentes = {(y, q) for y in (hoje.year, hoje.year - 1) for q in range(1, 5)}
    for ano in range(PRIMEIRO_ANO, hoje.year + 1):
        for tri in range(1, 5):
            if ano == hoje.year and (tri - 1) * 3 + 1 > hoje.month:
                break
            dest = config.BRONZE / SOURCE / f"{ano}-{tri:02d}.htm"
            res = http.fetch(
                BASE.format(ano=ano, tri=tri),
                dest,
                refresh=refresh_recent and (ano, tri) in recentes,
            )
            if res.status == 200 and b"Deinter" in res.content:
                got.append((ano, tri))
            elif dest.exists() and b"Deinter" not in dest.read_bytes():
                dest.unlink()  # página de "não publicado"; não guardar como dado
    return got


def parse_file(raw: bytes, ano: int, tri: int) -> pd.DataFrame:
    doc = lxml.html.fromstring(raw.decode("cp1252", errors="replace"))
    rows = []
    for tr in doc.xpath("//tr"):
        cells = [re.sub(r"\s+", " ", c.text_content()).strip() for c in tr.xpath("./td|./th")]
        if len(cells) != 16:
            continue
        ind = INDICADORES.get(_norm(cells[1]))
        if not ind:
            continue
        valores = [_num(c) for c in cells[2:]]
        for regiao, v in zip(REGIOES, valores):
            rows.append({"ano": ano, "trimestre": tri, "indicador": ind, "regiao": regiao, "valor": v})
    return pd.DataFrame(rows)


def transform() -> pd.DataFrame:
    storage.reset_quality(SOURCE)
    frames = []
    for f in sorted((config.BRONZE / SOURCE).glob("*.htm")):
        ano, tri = (int(x) for x in f.stem.split("-"))
        df = parse_file(f.read_bytes(), ano, tri)
        if df.empty:
            storage.log_quality(SOURCE, "linhas_encontradas", False, f"{f.name}: nenhuma linha de letalidade")
            continue
        frames.append(df)
    df = pd.concat(frames, ignore_index=True)
    df["periodo"] = pd.PeriodIndex.from_fields(year=df["ano"], quarter=df["trimestre"], freq="Q").astype(str)
    df["data_inicio"] = pd.PeriodIndex(df["periodo"], freq="Q").start_time.date
    df["fonte_url"] = [BASE.format(ano=a, tri=t) for a, t in zip(df["ano"], df["trimestre"])]
    _check(df)
    storage.write(df, "silver", "ssp_letalidade_trimestral")
    return df


def _check(df: pd.DataFrame) -> None:
    wide = df.pivot_table(
        index=["periodo", "indicador"], columns="regiao", values="valor", aggfunc="first"
    )
    falhas = 0
    for (periodo, ind), r in wide.iterrows():
        soma = (r.get("capital") or 0) + (r.get("grande_sp") or 0) + (r.get("interior") or 0)
        deint = sum((r.get(f"deinter_{i}") or 0) for i in range(1, 11))
        if r.get("estado") is not None and soma != r["estado"]:
            falhas += 1
            storage.log_quality(SOURCE, "soma_regioes", False, f"{periodo} {ind}: {soma} != estado {r['estado']}")
        if r.get("interior") is not None and deint != r["interior"]:
            falhas += 1
            storage.log_quality(SOURCE, "soma_deinters", False, f"{periodo} {ind}: {deint} != interior {r['interior']}")
    storage.log_quality(
        SOURCE, "consistencia_geral", falhas == 0,
        f"{len(wide)} combinações período×indicador verificadas, {falhas} divergências",
    )
