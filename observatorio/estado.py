"""Estado do pipeline entre execuções na nuvem.

No GitHub Actions cada execução começa do zero. O que precisa passar de uma para a outra
(bronze das fontes diárias, silver, gold, o DuckDB e os JSON do site) vai num .tar.gz.
O bronze do plantão fica de fora: muda a cada ciclo e o pipeline não o lê de volta.

    python -m observatorio estado empacotar estado.tar.gz
    python -m observatorio estado restaurar estado.tar.gz
"""

from __future__ import annotations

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
