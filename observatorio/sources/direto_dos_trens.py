"""API Direto dos Trens: histórico de status de todas as linhas (Metrô, CPTM e concessões).

É a fonte mais completa para contar falhas por linha e por ano, com linha de base
antes de 2023. Os endpoints de lista exigem token. O token é gratuito para uso não
comercial e se pede por e-mail ao mantenedor (ver https://static.diretodostrens.com.br/swagger/).
Coloque-o na variável de ambiente DIRETO_DOS_TRENS_TOKEN.

Respeitamos o cabeçalho Cache-Control e o intervalo mínimo entre chamadas.
Sem token, esta fonte é pulada e o site mostra que a série está pendente.
"""

from __future__ import annotations

import json
from datetime import date

import pandas as pd

from .. import config, http, storage

SOURCE = "direto_dos_trens"
API = "https://www.diretodostrens.com.br/api"
LINHAS = [1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13, 15]
PRIMEIRO_ANO = 2019


def disponivel() -> bool:
    return bool(config.DIRETO_DOS_TRENS_TOKEN)


def ingest() -> None:
    if not disponivel():
        print("direto_dos_trens: sem token (DIRETO_DOS_TRENS_TOKEN). Pulando.")
        return
    tok = {"token": config.DIRETO_DOS_TRENS_TOKEN}
    hoje = date.today()
    for linha in LINHAS:
        for ano in range(PRIMEIRO_ANO, hoje.year + 1):
            ids_dest = config.BRONZE / SOURCE / "ids" / f"{linha}_{ano}.json"
            res = http.fetch(f"{API}/status/codigo/{linha}/{ano}", ids_dest,
                             refresh=ano == hoje.year, params=tok)
            if res.status != 200:
                continue
            for item in res.json():
                sid = item["id"]
                http.fetch(f"{API}/status/id/{sid}", config.BRONZE / SOURCE / "status" / f"{sid}.json")


def transform() -> pd.DataFrame:
    pasta = config.BRONZE / SOURCE / "status"
    if not pasta.exists():
        return pd.DataFrame()
    rows = []
    for f in pasta.glob("*.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        if not d:
            continue
        rows.append({
            "id": d["id"], "linha": str(d["codigo"]), "momento": d["criado"],
            "situacao": (d.get("situacao") or "").strip(),
            "descricao": (d.get("descricao") or "").strip(),
        })
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["momento"] = pd.to_datetime(df["momento"], utc=True).dt.tz_convert("America/Sao_Paulo").dt.tz_localize(None)
    df["fonte_url"] = API + "/status/id/" + df["id"].astype(str)
    df = df.sort_values(["linha", "momento"]).reset_index(drop=True)
    storage.write(df, "silver", "ddt_status_log")
    storage.log_quality(SOURCE, "registros", True, f"{len(df)} status, {df.momento.min()} a {df.momento.max()}")
    return df
