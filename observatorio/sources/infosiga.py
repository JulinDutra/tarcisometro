"""Infosiga (Detran-SP): mortes no trânsito no estado de São Paulo, por ano.

O painel público responde por período. Para cada ano, o gráfico de mortes por município
(graf6) é somado. As datas vão em DD/MM/AAAA: em outro formato o painel ignora o filtro
e devolve o ano corrente inteiro, sem avisar. E o painel soma os 12 meses que terminam no mês
da data final: só com a data final em 31/12 sai o ano civil (no ano corrente, até o último
mês publicado). Testado em 10/12/2026: 01/01 a 31/10/2026 deu 5.995 (nov. 2025 a out. 2026),
01/01 a 31/12/2026 deu 4.945, igual ao acumulado do resumo do painel.

O ano corrente vai até a última data publicada (minMaxDates), com cerca de 40 dias de atraso.
Os anos anteriores são relidos a cada coleta, porque o Detran-SP inclui mortes tardias.
"""

from __future__ import annotations

import json
from datetime import date, datetime

import pandas as pd

from .. import config, http, storage

SOURCE = "infosiga"
BASE = "https://infosiga.detran.sp.gov.br/painel"
SITE = "https://infosiga.detran.sp.gov.br/"
PRIMEIRO_ANO = 2019


def _filtro(ini: date, fim: date) -> dict:
    return {"regioes": [], "municipios": [], "dtIni": f"{ini:%d/%m/%Y}", "dtFim": f"{fim:%d/%m/%Y}",
            "tiposSinistro": [], "tiposVia": [], "tiposVeiculo": []}


def _ultima_data(raw: bytes) -> date:
    return datetime.strptime(str(json.loads(raw.decode("utf-8"))["max"]), "%Y%m%d").date()


def ingest() -> list[int]:
    pasta = config.BRONZE / SOURCE
    datas = http.fetch(f"{BASE}/minMaxDates", pasta / "minMaxDates.json", refresh=True)
    if datas.status != 200:
        raise RuntimeError(f"minMaxDates: HTTP {datas.status}")
    ultimo = _ultima_data(datas.content)
    http.fetch(f"{BASE}/resumo", pasta / "resumo.json", refresh=True)
    anos = []
    for ano in range(PRIMEIRO_ANO, ultimo.year + 1):
        r = http.fetch(f"{BASE}/graf6", pasta / f"obitos_municipio_{ano}.json", refresh=True,
                       json_body=_filtro(date(ano, 1, 1), date(ano, 12, 31)))
        if r.status == 200:
            anos.append(ano)
    return anos


def parse_obitos(raw: bytes) -> dict:
    """graf6: [[população, mortes, município], ...] -> total do estado e da capital."""
    linhas = json.loads(raw.decode("utf-8"))["dados"]
    return {"obitos": sum(int(r[1]) for r in linhas),
            "obitos_capital": next((int(r[1]) for r in linhas if r[2] == "SAO PAULO"), None),
            "municipios": len(linhas)}


def transform() -> pd.DataFrame:
    storage.reset_quality(SOURCE)
    pasta = config.BRONZE / SOURCE
    ultimo = _ultima_data((pasta / "minMaxDates.json").read_bytes())
    rows = []
    for f in sorted(pasta.glob("obitos_municipio_*.json")):
        ano = int(f.stem.rsplit("_", 1)[1])
        if ano > ultimo.year:
            continue
        fim = min(date(ano, 12, 31), ultimo)
        rows.append({"ano": ano, **parse_obitos(f.read_bytes()), "ate": fim,
                     "completo": fim == date(ano, 12, 31), "fonte_url": SITE})
    df = pd.DataFrame(rows).sort_values("ano")
    _check(df, pasta)
    storage.write(df, "silver", "infosiga_obitos_anuais")
    return df


def _check(df: pd.DataFrame, pasta) -> None:
    anos = list(df.ano)
    seguidos = anos == list(range(PRIMEIRO_ANO, PRIMEIRO_ANO + len(anos)))
    storage.log_quality(SOURCE, "anos_seguidos", seguidos, f"{anos[0]}–{anos[-1]}" if anos else "nenhum ano")
    # o resumo do painel traz o acumulado do ano corrente: tem que bater com a soma por município
    try:
        resumo = json.loads((pasta / "resumo.json").read_bytes().decode("utf-8"))
        ano_resumo, total_resumo = int(resumo["refAno"]), int(resumo["anoAtual"]["obitos"])
    except (OSError, ValueError, KeyError):
        storage.log_quality(SOURCE, "resumo_confere", False, "resumo ilegível")
        return
    linha = df[df.ano == ano_resumo]
    if not linha.empty:
        soma = int(linha.obitos.iloc[0])
        storage.log_quality(SOURCE, "resumo_confere", soma == total_resumo,
                            f"{ano_resumo}: soma por município {soma}, resumo {total_resumo}")
