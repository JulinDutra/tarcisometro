"""Armazém DuckDB com três camadas (bronze/silver/gold) e cópia Parquet de cada tabela.

Cada função abre a conexão dentro de um `with` e a fecha ao sair, mesmo com erro.
Quem já tem uma conexão aberta passa `con=` e a função usa essa, sem abrir outra.
"""

from __future__ import annotations

import os
import re
import time
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

import duckdb
import pandas as pd

from . import config

LAYERS = ("silver", "gold", "quality")

_IDENT = re.compile(r"^[a-z_][a-z0-9_]*$")

_QUALITY_DDL = """CREATE TABLE IF NOT EXISTS quality.checks(
    source VARCHAR, check_name VARCHAR, ok BOOLEAN, detail VARCHAR,
    checked_at TIMESTAMP DEFAULT current_timestamp)"""


def ident(nome: str) -> str:
    """Nome de schema ou tabela que vai direto no SQL: só letras minúsculas, dígitos e "_"."""
    if not _IDENT.match(nome):
        raise ValueError(f"nome inválido para o banco: {nome!r}")
    return nome


def _camada(layer: str) -> str:
    if layer not in LAYERS:
        raise ValueError(f"camada desconhecida: {layer!r}")
    return layer


@contextmanager
def connect(read_only: bool = False, *, tentativas: int = 1,
            espera_s: float = 3.0) -> Generator[duckdb.DuckDBPyConnection]:
    """Conexão com o armazém, fechada ao sair do `with`.

    O DuckDB aceita um escritor por vez. Com `tentativas` > 1, espera `espera_s` e tenta de
    novo enquanto outro processo segura o arquivo.
    """
    config.ensure_dirs()
    con = _abrir(read_only, max(1, tentativas), espera_s)
    try:
        if not read_only:
            for layer in LAYERS:
                con.execute(f"CREATE SCHEMA IF NOT EXISTS {layer}")
        yield con
    finally:
        con.close()


def _abrir(read_only: bool, tentativas: int, espera_s: float) -> duckdb.DuckDBPyConnection:
    for _ in range(tentativas - 1):
        try:
            return duckdb.connect(str(config.WAREHOUSE), read_only=read_only)
        except duckdb.Error:
            time.sleep(espera_s)
    return duckdb.connect(str(config.WAREHOUSE), read_only=read_only)


@contextmanager
def _usar(con: duckdb.DuckDBPyConnection | None) -> Generator[duckdb.DuckDBPyConnection]:
    """A conexão recebida (sem fechá-la) ou uma nova, fechada ao sair."""
    if con is not None:
        yield con
    else:
        with connect() as nova:
            yield nova


@contextmanager
def registrado(con: duckdb.DuckDBPyConnection, nome: str, df: pd.DataFrame) -> Generator[None]:
    """`df` visível no SQL como `nome` enquanto durar o `with`."""
    con.register(nome, df)
    try:
        yield
    finally:
        con.unregister(nome)


def copiar_parquet(con: duckdb.DuckDBPyConnection, layer: str, table: str, out: Path) -> Path:
    """Copia `layer.table` para `out` em Parquet. Quem lê o arquivo nunca o vê pela metade."""
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.stem + ".tmp" + out.suffix)
    con.execute(f"COPY {_camada(layer)}.{ident(table)} TO '{tmp.as_posix()}' (FORMAT PARQUET)")
    os.replace(tmp, out)
    return out


def write(df: pd.DataFrame, layer: str, table: str) -> Path:
    """Substitui `layer.table` no DuckDB e grava o Parquet correspondente."""
    _camada(layer)
    ident(table)
    out = (config.SILVER if layer == "silver" else config.GOLD) / f"{table}.parquet"
    with connect() as con:
        with registrado(con, "_df", df):
            con.execute(f"CREATE OR REPLACE TABLE {layer}.{table} AS SELECT * FROM _df")
        return copiar_parquet(con, layer, table, out)


def read(sql: str, params: list | None = None) -> pd.DataFrame:
    with connect() as con:
        return con.execute(sql, params or []).df()


def table_exists(layer: str, table: str, con: duckdb.DuckDBPyConnection | None = None) -> bool:
    with _usar(con) as c:
        n = c.execute(
            "SELECT count(*) FROM information_schema.tables WHERE table_schema=? AND table_name=?",
            [layer, table],
        ).fetchone()[0]
    return n > 0


def log_quality(source: str, check: str, ok: bool, detail: str) -> None:
    """Registra cada verificação de consistência. O site publica essa tabela."""
    with connect() as con:
        con.execute(_QUALITY_DDL)
        con.execute(
            "INSERT INTO quality.checks(source, check_name, ok, detail) VALUES (?,?,?,?)",
            [source, check, ok, detail],
        )


def reset_quality(source: str) -> None:
    with connect() as con:
        con.execute(_QUALITY_DDL)
        con.execute("DELETE FROM quality.checks WHERE source = ?", [source])
