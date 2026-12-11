"""API somente leitura do Observatório.

Lê os Parquet das camadas silver/gold com um DuckDB em memória por requisição.
Não abre o arquivo do armazém, então o pipeline pode escrever enquanto a API serve.

    uvicorn api.app:app --reload --port 8000

O acesso aos arquivos chega a cada rota por `Depends(dados)`: um teste troca a origem
com `app.dependency_overrides[dados] = ...`, sem mexer em variável global.
"""

from __future__ import annotations

import json
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any, Literal

import duckdb
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from observatorio import __version__, config
from observatorio.analysis.seguranca import COMPONENTES
from observatorio.sources import metro_live

CAPITULOS = ("resumo", "seguranca", "trilhos", "atos", "qualidade")
REGIOES = {"estado", "capital", "grande_sp", "interior", *(f"deinter_{i}" for i in range(1, 11))}
CACHE_CURTO = {"Cache-Control": "public, max-age=60"}


# --- peças com estado, cada uma dona do seu -----------------------------------------------

class LimitePorIP:
    """Janela deslizante: no máximo `limite` requisições por IP em `janela_s` segundos.

    IP sem requisição na janela sai da memória, para a tabela não crescer sem fim.
    """

    def __init__(self, limite: int = 120, janela_s: float = 60.0,
                 relogio: Callable[[], float] = time.monotonic) -> None:
        self.limite, self.janela_s, self._relogio = limite, janela_s, relogio
        self._hits: dict[str, deque[float]] = {}
        self._trava = threading.Lock()
        self._proxima_faxina = 0.0

    def permite(self, ip: str) -> bool:
        agora = self._relogio()
        with self._trava:
            if agora >= self._proxima_faxina:
                self._faxina(agora)
            fila = self._hits.setdefault(ip, deque())
            while fila and agora - fila[0] > self.janela_s:
                fila.popleft()
            if len(fila) >= self.limite:
                return False
            fila.append(agora)
            return True

    def _faxina(self, agora: float) -> None:
        for ip in [ip for ip, fila in self._hits.items() if not fila or agora - fila[-1] > self.janela_s]:
            del self._hits[ip]
        self._proxima_faxina = agora + self.janela_s


class CacheTTL:
    """Guarda um valor por `ttl_s` segundos. Se a fonte falha, serve o último valor bom."""

    def __init__(self, ttl_s: float, relogio: Callable[[], float] = time.monotonic) -> None:
        self.ttl_s, self._relogio = ttl_s, relogio
        self._valor: Any = None
        self._quando = float("-inf")
        self._trava = threading.Lock()

    def obter(self, produzir: Callable[[], Any]) -> Any:
        with self._trava:
            if self._valor is None or self._relogio() - self._quando > self.ttl_s:
                try:
                    self._valor, self._quando = produzir(), self._relogio()
                except Exception:
                    if self._valor is None:
                        raise
            return self._valor


@dataclass(frozen=True)
class Dados:
    """Onde a API lê: JSON da camada gold e Parquet das camadas silver e gold."""

    gold: Path
    silver: Path

    def json(self, nome: str, ausente: str) -> Any:
        path = self.gold / f"{nome}.json"
        if not path.exists():
            raise HTTPException(503, ausente)
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise HTTPException(503, f"{nome} sendo atualizado, tente de novo em instantes") from None

    def capitulo(self, nome: str) -> Any:
        return self.json(nome, f"{nome} ainda não foi gerado. Rode: python -m observatorio tudo")

    def parquet(self, camada: Literal["silver", "gold"], nome: str) -> str:
        p = (self.silver if camada == "silver" else self.gold) / f"{nome}.parquet"
        if not p.exists():
            raise HTTPException(503, f"tabela {nome} indisponível")
        return p.as_posix()

    @staticmethod
    def consulta(sql: str, params: list | None = None) -> list[dict]:
        with duckdb.connect() as con:
            cur = con.execute(sql, params or [])
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]


def dados() -> Dados:
    """Lido a cada requisição: segue `config` mesmo quando ele muda (testes, outro diretório)."""
    return Dados(gold=config.GOLD, silver=config.SILVER)


Fonte = Annotated[Dados, Depends(dados)]


# --- aplicação ----------------------------------------------------------------------------

app = FastAPI(
    title="Observatório SP — API",
    version=__version__,
    description="Dados públicos sobre o governo do Estado de São Paulo (2023–). Somente leitura.",
)
app.add_middleware(GZipMiddleware, minimum_size=1024)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"], allow_headers=["*"])
app.state.limite = LimitePorIP()
app.state.agora = CacheTTL(ttl_s=60)


@app.middleware("http")
async def limite_por_ip(request: Request, call_next):
    ip = request.client.host if request.client else "?"
    if not request.app.state.limite.permite(ip):
        return JSONResponse({"erro": "muitas requisições, tente em um minuto"}, status_code=429)
    resp = await call_next(request)
    if request.url.path.startswith("/api/") and "cache-control" not in resp.headers:
        resp.headers["Cache-Control"] = "public, max-age=300"
    return resp


@app.get("/api/health")
def health(d: Fonte):
    return {"ok": True, "dados": {n: (d.gold / f"{n}.json").exists() for n in CAPITULOS}}


@app.get("/api/capitulos/{nome}")
def capitulo(nome: str, d: Fonte):
    if nome not in CAPITULOS:
        raise HTTPException(404, "capítulo inexistente")
    return d.capitulo(nome)


@app.get("/api/resumo")
def resumo(d: Fonte):
    return d.capitulo("resumo")


@app.get("/api/atos")
def atos(
    d: Fonte,
    categoria: str | None = None,
    tipo: str | None = None,
    ano: int | None = Query(None, ge=2023, le=2030),
    q: str | None = Query(None, max_length=80),
):
    itens = d.capitulo("atos")["itens"]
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
    d: Fonte,
    regiao: str = "estado",
    agregacao: Literal["trimestre", "ano"] = "trimestre",
):
    if regiao not in REGIOES:
        raise HTTPException(400, f"região inválida; use uma de {sorted(REGIOES)}")
    src = d.parquet("silver", "ssp_letalidade_trimestral")
    chave = "periodo" if agregacao == "trimestre" else "CAST(ano AS VARCHAR)"
    return d.consulta(
        f"""SELECT {chave} AS periodo,
                   sum(valor) FILTER (WHERE list_contains(?, indicador)) AS mortos,
                   sum(valor) FILTER (WHERE indicador = 'mortos_pm_servico') AS pm_servico,
                   sum(valor) FILTER (WHERE indicador LIKE 'feridos_%') AS feridos,
                   count(DISTINCT periodo) AS trimestres
            FROM read_parquet(?) WHERE regiao = ? GROUP BY 1 ORDER BY 1""",
        [COMPONENTES, src, regiao],
    )


@app.get("/api/trilhos/episodios")
def episodios(
    d: Fonte,
    linha: str | None = Query(None, pattern=r"^\d{1,2}$"),
    causa: str | None = Query(None, pattern=r"^[a-z_]{3,30}$"),
    desde: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    ate: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    limite: int = Query(200, ge=1, le=2000),
):
    filtros: list[str] = ["1=1"]
    params: list[str | int] = [d.parquet("gold", "episodios_operador")]
    for col, val, op in (("linha", linha, "="), ("causa", causa, "="),
                         ("CAST(inicio AS DATE)", desde, ">="), ("CAST(inicio AS DATE)", ate, "<=")):
        if val:
            filtros.append(f"{col} {op} ?")
            params.append(val)
    params.append(limite)
    return d.consulta(
        f"""SELECT linha, inicio, fim, duracao_min, gravidade, causa, hora_pico, descricao, fonte_url
            FROM read_parquet(?) WHERE {' AND '.join(filtros)} ORDER BY inicio DESC LIMIT ?""",
        params,
    )


@app.get("/api/agora")
def agora(request: Request):
    """Status atual das linhas do Metrô (cache de 60 s; cada consulta vira uma foto em bronze)."""
    try:
        valor = request.app.state.agora.obter(lambda: {"linhas": metro_live.snapshot(), "fonte": metro_live.URL})
    except Exception as exc:
        raise HTTPException(502, f"fonte do Metrô indisponível: {exc}") from None
    return JSONResponse(valor, headers=CACHE_CURTO)


@app.get("/api/plantao")
def plantao(d: Fonte):
    """Último plantao.json (status de todas as linhas, ocorrências e contador). Gerado por
    `python -m observatorio vigiar`."""
    valor = d.json("plantao", "plantão ainda não foi gerado. Rode: python -m observatorio plantao")
    return JSONResponse(valor, headers=CACHE_CURTO)


# Em produção, a mesma aplicação serve o site estático já compilado.
_DIST = config.ROOT / "web" / "dist"
if _DIST.exists():
    app.mount("/", StaticFiles(directory=_DIST, html=True), name="site")
