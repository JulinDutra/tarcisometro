"""SSP-SP, violência contra a mulher (portal "Números sem Mistério").

Endpoint: /v1/ViolenciaMulher/RecuperaDadosPorAno?ano=AAAA
Vítimas por mês no estado: feminicídio, homicídio, estupro e outros. A série começa em 2018.
"""

from __future__ import annotations

import json
from datetime import date

import pandas as pd

from .. import config, http, storage

SOURCE = "ssp_mulher"
URL = "https://www.ssp.sp.gov.br/v1/ViolenciaMulher/RecuperaDadosPorAno"
PAGINA = "https://www.ssp.sp.gov.br/estatistica/violencia-contra-a-mulher"
PRIMEIRO_ANO = 2018
FEMINICIDIO = 134


def ingest() -> None:
    hoje = date.today()
    for ano in range(PRIMEIRO_ANO, hoje.year + 1):
        http.fetch(URL, config.BRONZE / SOURCE / f"{ano}.json", refresh=ano >= hoje.year - 1,
                   params={"ano": ano}, headers={"Referer": PAGINA})


def parse(raw: bytes, ano: int) -> list[dict]:
    # os nomes dos delitos chegam com a acentuação quebrada: o id basta
    payload = json.loads(raw.decode("utf-8", errors="replace"))
    rows = []
    for m in payload.get("data") or []:
        for x in m.get("dadosMes") or []:
            v = x.get("total")
            rows.append({"ano": ano, "mes": int(m["mes"]), "delito_id": int(x["idDelito"]),
                         "total": None if v is None else int(v)})
    return rows


def transform() -> pd.DataFrame:
    storage.reset_quality(SOURCE)
    rows: list[dict] = []
    for f in sorted((config.BRONZE / SOURCE).glob("*.json")):
        rows += parse(f.read_bytes(), int(f.stem))
    df = pd.DataFrame(rows, columns=["ano", "mes", "delito_id", "total"])
    fem = df[df.delito_id == FEMINICIDIO]
    storage.log_quality(SOURCE, "feminicidio", not fem.empty,
                        f"{len(fem)} meses com feminicídio, {fem.ano.min()}-{fem.ano.max()}" if not fem.empty
                        else "a linha de feminicídio não veio")
    storage.write(df, "silver", "ssp_violencia_mulher")
    return df
