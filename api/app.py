"""API somente leitura do Observatório.

Lê os Parquet das camadas silver/gold com um DuckDB em memória por requisição.
Não abre o arquivo do armazém, então o pipeline pode escrever enquanto a API serve.

    uvicorn api.app:app --reload --port 8000
"""

from __future__ import annotations

import json
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Literal

import duckdb
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from observatorio import config
from observatorio.sources import metro_live

app = FastAPI(
    title="Observatório SP — API",
    version="0.1.0",
    description="Dados públicos sobre o governo do Estado de São Paulo (2023–). Somente leitura.",
)
app.add_middleware(GZipMiddleware, minimum_size=1024)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"], allow_headers=["*"])

CAPITULOS = ("resumo", "seguranca", "trilhos", "atos", "qualidade")
REGIOES = {"estado", "capital", "grande_sp", "interior", *(f"deinter_{i}" for i in range(1, 11))}

# --- limite simples por IP: 120 requisições por minuto -------------------------------
_JANELA_S, _LIMITE = 60, 120
_hits: dict[str, deque] = defaultdict(deque)


@app.middleware("http")
async def limite_por_ip(request: Request, call_next):
    ip = request.client.host if request.client else "?"
    agora = time.monotonic()
    fila = _hits[ip]
    while fila and agora - fila[0] > _JANELA_S:
        fila.popleft()
    if len(fila) >= _LIMITE:
        return JSONResponse({"erro": "muitas requisições, tente em um minuto"}, status_code=429)
    fila.append(agora)
    resp = await call_next(request)
    if request.url.path.startswith("/api/") and "cache-control" not in resp.headers:
        resp.headers["Cache-Control"] = "public, max-age=300"
    return resp


def _gold_json(nome: str) -> dict:
    path = config.GOLD / f"{nome}.json"
    if not path.exists():
        raise HTTPException(503, f"{nome} ainda não foi gerado. Rode: python -m observatorio tudo")
    return json.loads(path.read_text(encoding="utf-8"))


def _q(sql: str, params: list | None = None) -> list[dict]:
    con = duckdb.connect()
    try:
        cur = con.execute(sql, params or [])
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]
    finally:
        con.close()


def _parquet(layer: Path, nome: str) -> str:
    p = layer / f"{nome}.parquet"
    if not p.exists():
        raise HTTPException(503, f"tabela {nome} indisponível")
    return p.as_posix()


@app.get("/api/health")
def health():
    return {"ok": True, "dados": {n: (config.GOLD / f"{n}.json").exists() for n in CAPITULOS}}


@app.get("/api/capitulos/{nome}")
def capitulo(nome: str):
    if nome not in CAPITULOS:
        raise HTTPException(404, "capítulo inexistente")
    return _gold_json(nome)


@app.get("/api/resumo")
def resumo():
    return _gold_json("resumo")


@app.get("/api/atos")
def atos(
    categoria: str | None = None,
    tipo: str | None = None,
    ano: int | None = Query(None, ge=2023, le=2030),
    q: str | None = Query(None, max_length=80),
):
    itens = _gold_json("atos")["itens"]
    if categoria:
        itens = [a for a in itens if a["categoria"] == categoria]
    if tipo:
        itens = [a for a in itens if a["tipo"] == tipo]
    if ano:
        itens = [a for a in itens if a["data"].startswith(str(ano))]
    if q:
        t = q.lower()
        itens = [a for a in itens if t in (a["titulo"] + " " + a["resumo"]).lower()]
    return {"total": len(itens), "itens": itens}


@app.get("/api/seguranca/serie")
def serie_seguranca(
    regiao: str = "estado",
    agregacao: Literal["trimestre", "ano"] = "trimestre",
):
    if regiao not in REGIOES:
        raise HTTPException(400, f"região inválida; use uma de {sorted(REGIOES)}")
    src = _parquet(config.SILVER, "ssp_letalidade_trimestral")
    chave = "periodo" if agregacao == "trimestre" else "CAST(ano AS VARCHAR)"
    return _q(
        f"""SELECT {chave} AS periodo,
                   sum(valor) FILTER (WHERE indicador IN ('mortos_pm_servico','mortos_pm_folga',
                                                          'mortos_pc_servico','mortos_pc_folga')) AS mortos,
                   sum(valor) FILTER (WHERE indicador = 'mortos_pm_servico') AS pm_servico,
                   sum(valor) FILTER (WHERE indicador LIKE 'feridos_%') AS feridos,
                   count(DISTINCT periodo) AS trimestres
            FROM read_parquet(?) WHERE regiao = ? GROUP BY 1 ORDER BY 1""",
        [src, regiao],
    )


@app.get("/api/trilhos/episodios")
def episodios(
    linha: str | None = Query(None, pattern=r"^\d{1,2}$"),
    causa: str | None = Query(None, pattern=r"^[a-z_]{3,30}$"),
    desde: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    ate: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    limite: int = Query(200, ge=1, le=2000),
):
    src = _parquet(config.GOLD, "episodios_operador")
    filtros: list[str] = ["1=1"]
    params: list[str | int] = [src]
    for col, val, op in (("linha", linha, "="), ("causa", causa, "="),
                         ("CAST(inicio AS DATE)", desde, ">="), ("CAST(inicio AS DATE)", ate, "<=")):
        if val:
            filtros.append(f"{col} {op} ?")
            params.append(val)
    params.append(limite)
    return _q(
        f"""SELECT linha, inicio, fim, duracao_min, gravidade, causa, hora_pico, descricao, fonte_url
            FROM read_parquet(?) WHERE {' AND '.join(filtros)} ORDER BY inicio DESC LIMIT ?""",
        params,
    )


_agora_cache: dict = {"t": 0.0, "dados": None}


@app.get("/api/agora")
def agora():
    """Status atual das linhas do Metrô (cache de 60 s; cada consulta vira uma foto em bronze)."""
    if time.monotonic() - _agora_cache["t"] > 60 or _agora_cache["dados"] is None:
        try:
            _agora_cache["dados"] = {"linhas": metro_live.snapshot(), "fonte": metro_live.URL}
            _agora_cache["t"] = time.monotonic()
        except Exception as exc:
            if _agora_cache["dados"] is None:
                raise HTTPException(502, f"fonte do Metrô indisponível: {exc}")
    return JSONResponse(_agora_cache["dados"], headers={"Cache-Control": "public, max-age=60"})


@app.get("/api/plantao")
def plantao():
    """Último plantao.json (status de todas as linhas, ocorrências e contador). Gerado por
    `python -m observatorio vigiar`."""
    path = config.GOLD / "plantao.json"
    if not path.exists():
        raise HTTPException(503, "plantão ainda não foi gerado. Rode: python -m observatorio plantao")
    try:
        dados = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise HTTPException(503, "plantão sendo atualizado, tente de novo em instantes")
    return JSONResponse(dados, headers={"Cache-Control": "public, max-age=60"})


# Em produção, a mesma aplicação serve o site estático já compilado.
_DIST = config.ROOT / "web" / "dist"
if _DIST.exists():
    app.mount("/", StaticFiles(directory=_DIST, html=True), name="site")
