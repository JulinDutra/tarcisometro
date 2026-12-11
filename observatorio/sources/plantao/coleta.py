"""Download das fontes do plantão e cópia bruta em bronze.

Cada resposta vai para data/bronze/plantao/<fonte>/<dia>/<hora>.<ext>.gz + .meta. Para não
encher o disco, uma resposta cujo conteúdo LIDO é igual ao da anterior não é copiada de novo:
a coleta fica registrada em silver.plantao_coletas apontando para o arquivo anterior.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from ... import config, horario, http
from ...arquivos import gravar_atomico
from ...transform import plantao as tp
from .. import noticias as nt
from .. import status_linhas as sl

FEED_ESPERA_APOS_ERRO_S = 3600 - config.PLANTAO_FEEDS_INTERVALO_S


@dataclass
class Coleta:
    fonte: str
    nome: str
    url: str
    chave: str | None = None
    lido_em: datetime | None = None
    ok: bool = False
    erro: str | None = None
    http_status: int | None = None
    conteudo: bytes | None = None
    itens: int = 0
    sha256: str | None = None
    arquivo: str | None = None
    novo: bool = False

    def registro(self) -> dict:
        return {"lido_em": self.lido_em, "fonte": self.fonte, "nome": self.nome, "url": self.url,
                "chave": self.chave, "ok": self.ok, "http_status": self.http_status, "erro": self.erro,
                "itens": self.itens, "bytes": len(self.conteudo) if self.conteudo else 0,
                "sha256": self.sha256, "arquivo": self.arquivo, "novo": self.novo}


def _sem_carimbo(dados):
    """Tira o "atualizado em" que a fonte muda a cada leitura mesmo sem mudar o status."""
    if isinstance(dados, dict):
        return {k: _sem_carimbo(v) for k, v in dados.items() if k != "atualizado_fonte"}
    if isinstance(dados, list):
        return [_sem_carimbo(v) for v in dados]
    return dados


def assinatura(dados) -> str:
    return hashlib.sha256(json.dumps(_sem_carimbo(dados), default=str, sort_keys=True, ensure_ascii=False)
                          .encode("utf-8")).hexdigest()


class Bronze:
    """Pasta bronze do plantão e o índice da última resposta gravada por fonte."""

    def __init__(self, pasta: Path) -> None:
        self.pasta = pasta
        self._arquivo_indice = pasta / "_ultimas.json"
        self._indice: dict[str, dict] | None = None

    def _ler_indice(self) -> dict[str, dict]:
        indice = self._indice
        if indice is None:
            try:
                indice = dict(json.loads(self._arquivo_indice.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                indice = {}
            self._indice = indice
        return indice

    def guardar(self, c: Coleta, ext: str, assinatura_lida: str) -> None:
        """Grava a resposta bruta (gzip) + .meta, a menos que o conteúdo lido seja igual ao anterior."""
        assert c.lido_em is not None
        chave = c.fonte + (f"|{c.chave}" if c.chave else "")
        idx = self._ler_indice()
        ant = idx.get(chave)
        if ant and ant.get("assinatura") == assinatura_lida and (self.pasta / ant["arquivo"]).exists():
            c.arquivo, c.novo = ant["arquivo"], False
            return
        sufixo = f"_{c.chave}" if c.chave else ""
        rel = Path(c.fonte) / f"{c.lido_em:%Y-%m-%d}" / f"{c.lido_em:%H%M%S}{sufixo}.{ext}.gz"
        dest = self.pasta / rel
        bruto = c.conteudo or b""
        gravar_atomico(dest, gzip.compress(bruto, compresslevel=6))
        meta = {"url": c.url, "fonte": c.fonte, "chave": c.chave, "status": c.http_status,
                "fetched_at": c.lido_em.replace(tzinfo=config.TZ_SP).astimezone(timezone.utc).isoformat(),
                "sha256": c.sha256, "bytes": len(bruto), "compressao": "gzip",
                "assinatura_conteudo_lido": assinatura_lida}
        gravar_atomico(dest.with_name(dest.name + ".meta"), json.dumps(meta, ensure_ascii=False, indent=2))
        c.arquivo, c.novo = rel.as_posix(), True
        idx[chave] = {"assinatura": assinatura_lida, "arquivo": c.arquivo}
        gravar_atomico(self._arquivo_indice, json.dumps(idx, ensure_ascii=False))


class Coletor:
    """Baixa, lê e guarda em bronze cada fonte do plantão. Uma fonte com erro não derruba as outras.

    Vive entre ciclos: lembra quando cada feed de veículo foi lido, para ler os feeds com menos
    frequência que o Google Notícias.
    """

    def __init__(self, cliente: http.Cliente | None = None, bronze: Bronze | None = None, *,
                 relogio: Callable[[], float] = time.monotonic,
                 dormir: Callable[[float], None] = time.sleep) -> None:
        self._cliente = cliente or http.cliente_padrao()
        self._bronze = bronze or Bronze(config.BRONZE / "plantao")
        self._relogio, self._dormir = relogio, dormir
        self._ultimo_feed: dict[str, float] = {}

    def baixar(self, fonte: str, nome: str, url: str, ext: str, ler: Callable[[bytes], Any], *,
               params: dict | None = None, chave: str | None = None) -> tuple[Coleta, Any]:
        """Devolve (Coleta, dados lidos ou None). Nunca levanta."""
        c = Coleta(fonte, nome, url, chave, lido_em=horario.agora())
        dados = None
        try:
            r = self._cliente.fetch(url, params=params, retries=2, timeout=25)
            c.url, c.http_status, c.conteudo = r.url, r.status, r.content
            c.sha256 = hashlib.sha256(r.content).hexdigest()
            if r.status != 200:
                c.erro = f"HTTP {r.status}"
            else:
                dados = ler(r.content)
                c.ok = True
        except Exception as exc:  # rede, HTTP ou leitura: a fonte falha sozinha
            c.erro = f"{type(exc).__name__}: {exc}"[:300]
            dados = None
        if c.conteudo is not None:
            try:
                self._bronze.guardar(c, ext, assinatura(dados) if c.ok else (c.sha256 or ""))
            except OSError as exc:
                c.erro = (c.erro or "") + f" | bronze: {exc}"
        if c.ok:
            c.itens = len(dados) if isinstance(dados, (list, dict)) else 0
        return c, dados

    # --- status oficial ---------------------------------------------------------------------

    def status(self) -> tuple[list[dict], list[dict], list[Coleta]]:
        """(leituras de status, declarações de ocorrência, coletas) de todas as fontes oficiais."""
        leituras, oficiais, coletas = [], [], []
        for fonte, info in sl.FONTES.items():
            c, dados = self.baixar(fonte, info.nome, info.url, info.ext, info.ler)
            coletas.append(c)
            if not c.ok or not dados:
                continue
            for origem in ("agora", "historico"):
                leituras += [_leitura_row(c, info, r, origem) for r in dados.get(origem, [])]
            oficiais += [{**o, "fonte_url": info.url, "visto_em": c.lido_em} for o in dados.get("ocorrencias", [])]
            c.itens = sum(len(dados.get(k, [])) for k in ("agora", "historico", "ocorrencias"))
        return leituras, oficiais, coletas

    def cge(self, dias: Sequence[date],
            historicos: Sequence[date] = ()) -> tuple[dict[date, list[dict]], list[Coleta]]:
        """Dias recentes primeiro. Os antigos vão devagar e param no primeiro erro (bloqueio ou fora do ar)."""
        pontos, coletas = {}, []
        for d in [*dias, *historicos]:
            if d in historicos:
                if any(not c.ok for c in coletas):
                    break
                self._dormir(config.CGE_HIST_ESPERA_S)
            c, dados = self.baixar("cge", sl.CGE["nome"], sl.CGE["url"], "html",
                                   lambda b, d=d: sl.parse_cge(b.decode("utf-8", errors="replace"), d),
                                   params=sl.cge_params(d), chave=d.isoformat())
            coletas.append(c)
            if c.ok:
                pontos[d] = [{**p, "lido_em": c.lido_em, "fonte_url": c.url} for p in dados]
        return pontos, coletas

    # --- notícias ---------------------------------------------------------------------------

    def noticias(self, janela: str, feeds_tambem: bool) -> tuple[list[dict], list[Coleta]]:
        itens, coletas = [], []
        for qid, q in config.GOOGLE_NEWS_QUERIES.items():
            params = {"q": q.format(janela=janela), **config.GOOGLE_NEWS_PARAMS}
            c, dados = self.baixar(qid, f"Google Notícias: {qid.removeprefix('gn_')}", config.GOOGLE_NEWS_RSS,
                                   "xml", lambda b, qid=qid: nt.parse_rss(b, qid, google=True), params=params)
            coletas.append(c)
            if c.ok:
                itens += [dict(i, coletado_em=c.lido_em) for i in dados]
        for fid, (nome, url) in config.NOTICIAS_FEEDS.items():
            agora = self._relogio()
            if not feeds_tambem and agora - self._ultimo_feed.get(fid, -1e9) < config.PLANTAO_FEEDS_INTERVALO_S:
                continue
            self._ultimo_feed[fid] = agora
            c, dados = self.baixar(fid, nome, url, "xml", lambda b, fid=fid: nt.parse_rss(b, fid))
            coletas.append(c)
            if c.ok:
                itens += [dict(i, coletado_em=c.lido_em) for i in dados]
            else:  # feed fora do ar ou atrás de verificação anti-robô: tenta de novo só daqui a 1 h
                self._ultimo_feed[fid] += FEED_ESPERA_APOS_ERRO_S
        return itens, coletas


def _leitura_row(c: Coleta, info: sl.FonteStatus, r: dict, origem: str) -> dict:
    nome, operador = config.LINHAS[r["linha"]]
    normal, tipo = tp.normal_e_tipo(r["situacao"], r.get("mensagem"))
    return {"lido_em": c.lido_em, "momento": r["momento"] if origem == "historico" else c.lido_em,
            "fonte": c.fonte, "origem": origem, "linha": r["linha"], "nome": nome, "operador": operador,
            "situacao": r["situacao"], "mensagem": r.get("mensagem"), "normal": normal, "tipo_msg": tipo,
            "atualizado_fonte": r.get("atualizado_fonte") if origem == "agora" else None,
            "fonte_url": info.url}
