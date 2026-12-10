"""Coletor ao vivo do "Direto do Metrô" (linhas 1, 2, 3, 4, 5, 15 e 17).

A página oficial só mostra o status de agora, sem histórico. Para construir uma
série própria, este coletor tira uma foto a cada N minutos e grava em bronze
(uma linha JSON por linha de metrô por foto). Rode em segundo plano:

    python -m observatorio coletar --intervalo 300
"""

from __future__ import annotations

import json
import re
import time
from datetime import datetime

import lxml.html
import pandas as pd

from .. import config, http, storage

SOURCE = "metro_live"
URL = "https://www.metro.sp.gov.br/wp-content/themes/metrosp/direto-metro.php"
_ATUALIZADO = re.compile(r"(\d{2}/\d{2}/\d{4})\s+(\d{2}:\d{2}(?::\d{2})?)")


def parse(html: str) -> list[dict]:
    doc = lxml.html.fromstring(html)
    out = []
    for li in doc.xpath('//*[contains(concat(" ", normalize-space(@class), " "), " linha ")]'):
        def txt(cls: str) -> str:
            el = li.xpath(f'.//*[contains(@class,"{cls}")]')
            return re.sub(r"\s+", " ", el[0].text_content()).strip() if el else ""
        numero = txt("linha-numero")
        if not numero:
            continue
        titulo = li.xpath('.//*[contains(@class,"linha-info")]/@title')
        detalhe = titulo[0] if titulo else ""
        m = _ATUALIZADO.search(detalhe)
        atualizado = None
        if m:
            hora = m.group(2) if len(m.group(2)) == 8 else m.group(2) + ":00"
            atualizado = datetime.strptime(f"{m.group(1)} {hora}", "%d/%m/%Y %H:%M:%S").isoformat()
        operador = re.match(r"\[([^\]]+)\]", detalhe)
        out.append({
            "linha": numero,
            "nome": txt("linha-nome"),
            "situacao": txt("linha-situacao"),
            "operador": operador.group(1) if operador else "",
            "detalhe": re.sub(r"^\[[^\]]+\]\s*", "", detalhe),
            "atualizado": atualizado,
        })
    return out


def snapshot() -> list[dict]:
    res = http.fetch(URL)
    linhas = parse(res.text())
    agora = datetime.now().isoformat(timespec="seconds")
    dest = config.BRONZE / SOURCE / f"{agora[:10]}.jsonl"
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("a", encoding="utf-8") as fh:
        for item in linhas:
            fh.write(json.dumps({"coletado": agora, **item}, ensure_ascii=False) + "\n")
    return linhas


def loop(intervalo_s: int = 300) -> None:
    while True:
        try:
            n = len(snapshot())
            print(f"{datetime.now():%H:%M:%S} {n} linhas")
        except Exception as exc:  # um erro de rede não pode matar o coletor
            print(f"{datetime.now():%H:%M:%S} erro: {exc}")
        time.sleep(intervalo_s)


def transform() -> pd.DataFrame:
    files = sorted((config.BRONZE / SOURCE).glob("*.jsonl"))
    rows = [json.loads(l) for f in files for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["coletado"] = pd.to_datetime(df["coletado"])
    storage.write(df, "silver", "metro_live_snapshots")
    return df
