"""Histórico de status publicado pelas próprias concessionárias (Motiva / ViaMobilidade).

A página "Situação das linhas" das Linhas 8-Diamante e 9-Esmeralda lista as últimas
~300 mudanças de status de cada linha, com data, hora, título e descrição. Isso cobre
uns 3 meses. Para ir mais longe no passado, lemos cópias arquivadas da mesma página
no Internet Archive (Wayback Machine) e juntamos tudo, sem duplicar.

Cada cópia cobre só uma janela de tempo. Guardamos essa janela (cobertura) para que
a análise conte incidentes por dia COBERTO, e não invente dias sem dado como dias calmos.
"""

from __future__ import annotations

import re
from datetime import datetime

import lxml.html
import pandas as pd

from .. import config, http, storage

SOURCE = "operador_log"

MOTIVA_8_9 = "https://trilhos.motiva.com.br/viamobilidade8e9/situacao-das-linhas/"
PAGINAS = {
    # url atual -> (linhas na ordem dos blocos da página, operador)
    MOTIVA_8_9: (["8", "9"], "ViaMobilidade"),
}
# O endereço antigo (www.viamobilidade.com.br/nos/historico-status/...) só mostrava
# as 3 últimas mudanças, então as cópias de 2024 não acrescentam histórico útil.
PAGINAS_ANTIGAS: dict[str, tuple[list[str], str]] = {}
CDX = "http://web.archive.org/cdx/search/cdx"

_DT = re.compile(r"(\d{2}/\d{2}/\d{4})\s*(?:às|as|-)?\s*(\d{2}:\d{2}(?::\d{2})?)")


def _slug(url: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", url.lower()).strip("_")[-80:]


def ingest(wayback: bool = True) -> None:
    agora = datetime.now().strftime("%Y%m%d%H%M")
    for url in PAGINAS:
        http.fetch(url, config.BRONZE / SOURCE / "live" / f"{_slug(url)}__{agora}.html")
    if not wayback:
        return
    for url in list(PAGINAS) + list(PAGINAS_ANTIGAS):
        res = http.fetch(
            CDX,
            params={"url": url, "output": "json", "fl": "timestamp,original",
                    "filter": "statuscode:200", "collapse": "timestamp:8"},
            timeout=90,
        )
        if res.status != 200:
            continue
        for ts, original in res.json()[1:]:
            dest = config.BRONZE / SOURCE / "wayback" / f"{_slug(url)}__{ts}.html"
            # "id_" pede a cópia sem a barra de navegação do arquivo.
            http.fetch(f"http://web.archive.org/web/{ts}id_/{original}", dest, timeout=90)


def parse_page(html: str, linhas: list[str]) -> list[dict]:
    """Extrai (linha, momento, situação, descrição) de uma cópia da página."""
    doc = lxml.html.fromstring(html)
    blocos = doc.xpath('//*[contains(@class,"block_post_lineUpdates")]')
    if not blocos:  # layout antigo: um bloco por página, itens genéricos
        blocos = [doc]
    out = []
    for linha, bloco in zip(linhas, blocos):
        itens = bloco.xpath('.//*[contains(@class,"post-item")]') or bloco.xpath(".//li|.//tr")
        for it in itens:
            t = it.xpath('.//*[contains(@class,"post-time")]')
            title = it.xpath('.//*[contains(@class,"post-title")]')
            desc = it.xpath('.//*[contains(@class,"post-description")]')
            texto_tempo = t[0].text_content() if t else it.text_content()
            m = _DT.search(texto_tempo)
            if not m:
                continue
            hora = m.group(2) if len(m.group(2)) == 8 else m.group(2) + ":00"
            momento = datetime.strptime(f"{m.group(1)} {hora}", "%d/%m/%Y %H:%M:%S")
            situacao = (title[0].text_content() if title else "").strip()
            descricao = re.sub(r"\s+", " ", desc[0].text_content()).strip() if desc else ""
            if not situacao:
                continue
            out.append({"linha": linha, "momento": momento, "situacao": situacao, "descricao": descricao})
    return out


def transform() -> pd.DataFrame:
    storage.reset_quality(SOURCE)
    registros, cobertura = [], []
    todas = {**PAGINAS, **PAGINAS_ANTIGAS}
    for f in sorted((config.BRONZE / SOURCE).rglob("*.html")):
        slug, ts = f.stem.split("__")
        url = next((u for u in todas if _slug(u) == slug), None)
        if url is None:
            continue
        linhas, operador = todas[url]
        itens = parse_page(f.read_text(encoding="utf-8", errors="replace"), linhas)
        storage.log_quality(SOURCE, "itens_por_copia", bool(itens), f"{f.name}: {len(itens)} itens")
        if not itens:
            continue
        df = pd.DataFrame(itens)
        for linha, g in df.groupby("linha"):
            cobertura.append({
                "linha": linha, "operador": operador, "copia": f.name,
                "inicio": g.momento.min(), "fim": g.momento.max(), "itens": len(g),
            })
        df["operador"] = operador
        df["copia"] = f.name
        df["fonte_url"] = url if "live" in f.parts else f"https://web.archive.org/web/{ts}/{url}"
        registros.append(df)

    if not registros:
        storage.log_quality(SOURCE, "registros", False, "nenhuma cópia com itens")
        return pd.DataFrame()

    log = pd.concat(registros, ignore_index=True)
    log = (log.sort_values(["linha", "momento", "copia"])
              .drop_duplicates(["linha", "momento", "situacao"], keep="first")
              .reset_index(drop=True))
    cob = pd.DataFrame(cobertura)
    storage.write(log, "silver", "operador_status_log")
    storage.write(cob, "silver", "operador_status_cobertura")
    storage.log_quality(SOURCE, "registros", True,
                        f"{len(log)} mudanças de status, {log.momento.min()} a {log.momento.max()}")
    return log
