"""SSP-SP, ocorrências mensais (API pública do portal "Números sem Mistério").

Endpoint: /v1/OcorrenciasMensais/RecuperaDadosMensaisAgrupados
  grupoDelito=6 -> ocorrências criminais (homicídios, latrocínios, roubos...)
  grupoDelito=9 -> produtividade policial (prisões, apreensões...)
Serve de contexto: a letalidade policial subiu enquanto o crime caía, subia ou ficava parado?
"""

from __future__ import annotations

from datetime import date

import pandas as pd

from .. import config, http, storage

SOURCE = "ssp_mensal"
URL = "https://www.ssp.sp.gov.br/v1/OcorrenciasMensais/RecuperaDadosMensaisAgrupados"
GRUPOS = {6: "criminal", 9: "produtividade"}
MESES = ["janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]
PRIMEIRO_ANO = 2017


def ingest() -> None:
    hoje = date.today()
    for ano in range(PRIMEIRO_ANO, hoje.year + 1):
        for g in GRUPOS:
            dest = config.BRONZE / SOURCE / f"{ano}_g{g}.json"
            http.fetch(
                URL, dest,
                refresh=ano >= hoje.year - 1,
                params={"ano": ano, "grupoDelito": g, "tipoGrupo": "ESTADO", "idGrupo": 0},
                headers={"Referer": "https://www.ssp.sp.gov.br/estatistica/dados-mensais"},
            )


def transform() -> pd.DataFrame:
    storage.reset_quality(SOURCE)
    rows = []
    for f in sorted((config.BRONZE / SOURCE).glob("*.json")):
        payload = http.Fetched("", 200, f.read_bytes(), f, True).json()
        grupo = GRUPOS[int(f.stem.split("_g")[1])]
        for bloco in payload.get("data", []):
            for item in bloco.get("listaDados", []):
                publicados = int(item.get("publicado") or 12)
                for i, mes in enumerate(MESES, start=1):
                    if i > publicados:
                        break
                    v = item.get(mes)
                    rows.append({
                        "ano": int(item["ano"]), "mes": i, "grupo": grupo,
                        "delito_id": int(item["delito"]["idDelito"]),
                        "delito": item["delito"]["delito"].strip(),
                        "valor": None if v is None else int(v),
                    })
    df = pd.DataFrame(rows)
    df["data"] = pd.to_datetime(dict(year=df.ano, month=df.mes, day=1)).dt.date
    df["fonte_url"] = "https://www.ssp.sp.gov.br/estatistica/dados-mensais"
    storage.log_quality(SOURCE, "linhas", len(df) > 0, f"{len(df)} linhas, {df.ano.min()}-{df.ano.max()}")
    storage.write(df, "silver", "ssp_ocorrencias_mensais")
    return df
