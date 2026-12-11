"""Cliente HTTP educado: limite por host, novas tentativas e cópia bruta em bronze.

Toda resposta que entra no pipeline é guardada como veio, com URL, data da coleta
e hash. Assim qualquer número do site pode ser refeito a partir do arquivo original.

`Cliente` é dono de uma conexão httpx (reaproveitada entre pedidos) e a fecha ao sair do
`with`. `fetch()` usa um cliente padrão do processo, fechado quando o processo termina.
"""

from __future__ import annotations

import atexit
import hashlib
import json
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from http.cookiejar import CookieJar, DefaultCookiePolicy
from pathlib import Path
from urllib.parse import urlparse

import httpx

from . import config
from .arquivos import gravar_atomico

_DEFINITIVOS = (400, 401, 403, 404)  # erro que não melhora tentando de novo


@dataclass(frozen=True)
class Fetched:
    url: str
    status: int
    content: bytes
    path: Path | None
    from_cache: bool

    def text(self, encoding: str = "utf-8") -> str:
        return self.content.decode(encoding, errors="replace")

    def json(self):
        return json.loads(self.content.decode("utf-8"))


class Limitador:
    """Intervalo mínimo entre dois pedidos ao mesmo host."""

    def __init__(self, intervalo_s: Callable[[], float] = lambda: config.MIN_INTERVAL_S,
                 relogio: Callable[[], float] = time.monotonic,
                 dormir: Callable[[float], None] = time.sleep) -> None:
        self._intervalo_s, self._relogio, self._dormir = intervalo_s, relogio, dormir
        self._ultimo: dict[str, float] = {}
        self._trava = threading.Lock()

    def esperar(self, host: str) -> None:
        """Reserva a vez do host e dorme fora da trava: um host lento não segura os outros."""
        with self._trava:
            agora = self._relogio()
            vez = max(agora, self._ultimo.get(host, float("-inf")) + self._intervalo_s())
            self._ultimo[host] = vez
        if vez > agora:
            self._dormir(vez - agora)


class Cliente:
    """Baixa URLs com limite por host e novas tentativas. Use com `with`: fecha a conexão ao sair."""

    def __init__(self, *, user_agent: str = config.USER_AGENT, limitador: Limitador | None = None,
                 transporte: httpx.BaseTransport | None = None,
                 dormir: Callable[[float], None] = time.sleep) -> None:
        # sem cookies: cada pedido chega ao site como se fosse o primeiro
        sem_cookies = CookieJar(DefaultCookiePolicy(allowed_domains=[]))
        self._http = httpx.Client(follow_redirects=True, cookies=sem_cookies, transport=transporte)
        self._cabecalhos = {"User-Agent": user_agent, "Accept-Language": "pt-BR,pt;q=0.9"}
        self._limitador = limitador or Limitador()
        self._dormir = dormir

    def __enter__(self) -> Cliente:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def close(self) -> None:
        self._http.close()

    def fetch(
        self,
        url: str,
        dest: Path | None = None,
        *,
        refresh: bool = False,
        params: dict | None = None,
        headers: dict | None = None,
        retries: int = 3,
        timeout: float = 40.0,
        ok_statuses: tuple[int, ...] = (200,),
        json_body: dict | None = None,
    ) -> Fetched:
        """Baixa `url` (POST com corpo JSON se `json_body`). Se `dest` existe e refresh=False, lê do disco."""
        if dest is not None and dest.exists() and not refresh:
            return Fetched(url, 200, dest.read_bytes(), dest, True)

        host = urlparse(url).netloc
        hdrs = {**self._cabecalhos, **(headers or {})}
        last_exc: Exception | None = None
        for attempt in range(retries):
            self._limitador.esperar(host)
            try:
                r = self._http.request("POST" if json_body is not None else "GET", url, params=params,
                                       headers=hdrs, json=json_body, timeout=timeout)
                if r.status_code in ok_statuses:
                    if dest is not None:
                        _store(dest, url, r)
                    return Fetched(str(r.url), r.status_code, r.content, dest, False)
                if r.status_code in _DEFINITIVOS:
                    return Fetched(str(r.url), r.status_code, r.content, None, False)
                last_exc = RuntimeError(f"HTTP {r.status_code} em {url}")
            except httpx.HTTPError as exc:
                last_exc = exc
            self._dormir(2 ** attempt * 2)
        raise RuntimeError(f"Falha ao baixar {url}: {last_exc}")


_padrao: Cliente | None = None
_trava_padrao = threading.Lock()


def cliente_padrao() -> Cliente:
    """Um cliente por processo, criado no primeiro uso e fechado na saída."""
    global _padrao
    with _trava_padrao:
        if _padrao is None:
            _padrao = Cliente()
            atexit.register(_padrao.close)
        return _padrao


def fetch(url: str, dest: Path | None = None, **kwargs) -> Fetched:
    """Atalho para `cliente_padrao().fetch(...)`, com os mesmos argumentos."""
    return cliente_padrao().fetch(url, dest, **kwargs)


def _store(dest: Path, url: str, r: httpx.Response) -> None:
    gravar_atomico(dest, r.content)
    meta = {
        "url": str(r.url),
        "requested_url": url,
        "status": r.status_code,
        "content_type": r.headers.get("content-type", ""),
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "sha256": hashlib.sha256(r.content).hexdigest(),
        "bytes": len(r.content),
    }
    # ".meta" (e não ".json") para não confundir os globs "*.json" das fontes.
    gravar_atomico(dest.with_name(dest.name + ".meta"), json.dumps(meta, ensure_ascii=False, indent=2))
