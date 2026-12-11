"""Cliente HTTP educado: limite por host, novas tentativas e cópia bruta em bronze.

Toda resposta que entra no pipeline é guardada como veio, com URL, data da coleta
e hash. Assim qualquer número do site pode ser refeito a partir do arquivo original.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import httpx

from . import config

_last_hit: dict[str, float] = {}


@dataclass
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


def _wait_turn(host: str) -> None:
    gap = time.monotonic() - _last_hit.get(host, 0.0)
    if gap < config.MIN_INTERVAL_S:
        time.sleep(config.MIN_INTERVAL_S - gap)
    _last_hit[host] = time.monotonic()


def fetch(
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
    hdrs = {"User-Agent": config.USER_AGENT, "Accept-Language": "pt-BR,pt;q=0.9"}
    if headers:
        hdrs.update(headers)

    last_exc: Exception | None = None
    for attempt in range(retries):
        _wait_turn(host)
        try:
            with httpx.Client(follow_redirects=True, timeout=timeout) as client:
                if json_body is not None:
                    r = client.post(url, params=params, headers=hdrs, json=json_body)
                else:
                    r = client.get(url, params=params, headers=hdrs)
            if r.status_code in ok_statuses:
                if dest is not None:
                    _store(dest, url, r)
                return Fetched(str(r.url), r.status_code, r.content, dest, False)
            if r.status_code in (404, 400, 401, 403):
                return Fetched(str(r.url), r.status_code, r.content, None, False)
            last_exc = RuntimeError(f"HTTP {r.status_code} em {url}")
        except httpx.HTTPError as exc:
            last_exc = exc
        time.sleep(2 ** attempt * 2)
    raise RuntimeError(f"Falha ao baixar {url}: {last_exc}")


def _store(dest: Path, url: str, r: httpx.Response) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(r.content)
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
    dest.with_name(dest.name + ".meta").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
