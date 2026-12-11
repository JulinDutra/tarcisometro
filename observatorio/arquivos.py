"""Gravação de arquivos sem estado intermediário: quem lê vê o arquivo antigo ou o novo, nunca metade."""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Any

from . import config


def gravar_atomico(caminho: Path, conteudo: str | bytes) -> Path:
    """Grava num arquivo temporário ao lado e troca de uma vez (os.replace é atômico)."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    tmp = caminho.with_name(caminho.name + ".tmp")
    if isinstance(conteudo, bytes):
        tmp.write_bytes(conteudo)
    else:
        tmp.write_text(conteudo, encoding="utf-8")
    os.replace(tmp, caminho)
    return caminho


def json_padrao(o: Any) -> Any:
    """Datas em ISO 8601 e escalares do numpy/pandas como tipos do Python."""
    if isinstance(o, (date, datetime)):
        return o.isoformat()
    if hasattr(o, "item"):
        return o.item()
    raise TypeError(type(o))


def ler_json(caminho: Path) -> Any:
    return json.loads(caminho.read_text(encoding="utf-8"))


def publicar_json(nome: str, payload: Any, *, default: Callable[[Any], Any] | None = json_padrao,
                  allow_nan: bool = True) -> None:
    """Grava `<nome>.json` na camada gold e na pasta de dados do site, com o mesmo conteúdo."""
    texto = json.dumps(payload, ensure_ascii=False, indent=1, default=default, allow_nan=allow_nan)
    for pasta in (config.GOLD, config.SITE_DATA):
        gravar_atomico(pasta / f"{nome}.json", texto)
