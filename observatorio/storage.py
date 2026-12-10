"""Armazém DuckDB com três camadas (bronze/silver/gold) e cópia Parquet de cada tabela."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path

import duckdb
import pandas as pd

from . import config

LAYERS = ("silver", "gold", "quality")


@contextmanager
def connect(read_only: bool = False):
    config.ensure_dirs()
    con = duckdb.connect(str(config.WAREHOUSE), read_only=read_only)
    try:
        if not read_only:
            for layer in LAYERS:
                con.execute(f"CREATE SCHEMA IF NOT EXISTS {layer}")
        yield con
    finally:
        con.close()


def write(df: pd.DataFrame, layer: str, table: str) -> Path:
    """Substitui `layer.table` no DuckDB e grava o Parquet correspondente."""
    assert layer in LAYERS, layer
    out_dir = config.SILVER if layer == "silver" else config.GOLD
    out = out_dir / f"{table}.parquet"
    out.parent.mkdir(parents=True, exist_ok=True)
    with connect() as con:
        con.register("_df", df)
        con.execute(f"CREATE OR REPLACE TABLE {layer}.{table} AS SELECT * FROM _df")
        con.unregister("_df")
        con.execute(f"COPY {layer}.{table} TO '{out.as_posix()}' (FORMAT PARQUET)")
    return out


def read(sql: str, params: list | None = None) -> pd.DataFrame:
    with connect() as con:
        return con.execute(sql, params or []).df()


def table_exists(layer: str, table: str) -> bool:
    with connect() as con:
        n = con.execute(
            "SELECT count(*) FROM information_schema.tables WHERE table_schema=? AND table_name=?",
            [layer, table],
        ).fetchone()[0]
    return n > 0


def log_quality(source: str, check: str, ok: bool, detail: str) -> None:
    """Registra cada verificação de consistência. O site publica essa tabela."""
    with connect() as con:
        con.execute(
            """CREATE TABLE IF NOT EXISTS quality.checks(
                   source VARCHAR, check_name VARCHAR, ok BOOLEAN, detail VARCHAR,
                   checked_at TIMESTAMP DEFAULT current_timestamp)"""
        )
        con.execute(
            "INSERT INTO quality.checks(source, check_name, ok, detail) VALUES (?,?,?,?)",
            [source, check, ok, detail],
        )


def reset_quality(source: str) -> None:
    with connect() as con:
        con.execute(
            """CREATE TABLE IF NOT EXISTS quality.checks(
                   source VARCHAR, check_name VARCHAR, ok BOOLEAN, detail VARCHAR,
                   checked_at TIMESTAMP DEFAULT current_timestamp)"""
        )
        con.execute("DELETE FROM quality.checks WHERE source = ?", [source])
