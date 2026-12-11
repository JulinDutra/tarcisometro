"""Estado do pipeline entre execuções na nuvem.

No GitHub Actions cada execução começa do zero. O que precisa passar de uma para a outra
(bronze das fontes diárias, silver, gold, o DuckDB e os JSON do site) vai num .tar.gz.
O bronze do plantão fica de fora: muda a cada ciclo e o pipeline não o lê de volta.

    python -m observatorio estado empacotar estado.tar.gz
    python -m observatorio estado restaurar estado.tar.gz

A SSP-SP não responde aos servidores do GitHub. Uma cópia do bronze dessas fontes fica no
repositório (data/semente) e entra no bronze da nuvem a cada execução:

    python -m observatorio estado semente   # no computador: bronze da SSP -> data/semente
    python -m observatorio estado semear    # na nuvem: data/semente -> bronze, se for mais nova
"""

from __future__ import annotations

import json
import shutil
import tarfile
from pathlib import Path, PurePosixPath

from . import config


def _raizes() -> list[Path]:
    return [config.BRONZE, config.SILVER, config.GOLD, config.WAREHOUSE, config.SITE_DATA]


def _excluidas() -> list[Path]:
    return [config.BRONZE / "plantao"]


def _fora(p: Path) -> bool:
    return any(p == e or e in p.parents for e in _excluidas())


def _prefixos() -> list[PurePosixPath]:
    return [PurePosixPath(r.relative_to(config.ROOT).as_posix()) for r in _raizes()]


def _permitido(nome: str) -> bool:
    """Só restaura caminhos que o próprio empacotar gera."""
    p = PurePosixPath(nome)
    if p.is_absolute() or ".." in p.parts:
        return False
    return any(p == r or r in p.parents for r in _prefixos())


def empacotar(destino: Path) -> int:
    """Grava o estado em `destino` (.tar.gz). Devolve o número de arquivos."""
    n = 0
    destino.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(destino, "w:gz") as tar:
        for raiz in _raizes():
            if not raiz.exists():
                continue
            arquivos = [raiz] if raiz.is_file() else sorted(p for p in raiz.rglob("*") if p.is_file())
            for p in arquivos:
                if _fora(p):
                    continue
                tar.add(p, arcname=p.relative_to(config.ROOT).as_posix(), recursive=False)
                n += 1
    return n


def restaurar(origem: Path) -> int:
    """Extrai o estado de `origem` sobre o projeto. Devolve o número de arquivos."""
    with tarfile.open(origem, "r:gz") as tar:
        membros = [m for m in tar.getmembers() if m.isfile() and _permitido(m.name)]
        tar.extractall(config.ROOT, members=membros, filter="data")
    return len(membros)


def _lido_em(meta: Path) -> str:
    try:
        return json.loads(meta.read_text(encoding="utf-8")).get("fetched_at") or ""
    except (OSError, ValueError):
        return ""


def _copiar(de: Path, para: Path, so_mais_novo: bool) -> int:
    """Copia cada arquivo bruto com o seu .meta. Com so_mais_novo, só onde a leitura de `de` é mais recente."""
    n = 0
    for fonte in config.SEMENTE_FONTES:
        origem = de / fonte
        if not origem.is_dir():
            continue
        for meta in sorted(origem.glob("*.meta")):
            bruto = meta.with_suffix("")
            if not bruto.is_file():
                continue
            alvo = para / fonte / bruto.name
            alvo_meta = para / fonte / meta.name
            if so_mais_novo and alvo.is_file() and _lido_em(meta) <= _lido_em(alvo_meta):
                continue
            alvo.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(bruto, alvo)
            shutil.copy2(meta, alvo_meta)
            n += 1
    return n


def semear() -> int:
    """data/semente -> bronze, arquivo a arquivo, só onde a cópia do repositório é mais nova."""
    return _copiar(config.SEMENTE, config.BRONZE, so_mais_novo=True)


def semente() -> int:
    """Bronze das fontes da SSP -> data/semente, para ir junto com o código."""
    return _copiar(config.BRONZE, config.SEMENTE, so_mais_novo=False)
