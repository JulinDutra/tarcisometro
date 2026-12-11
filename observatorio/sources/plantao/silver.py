"""Camada silver do plantão: tabelas, inserção sem duplicar e cópia Parquet."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import timedelta

import duckdb
import pandas as pd

from ... import config, horario, storage
from .. import noticias as nt
from .coleta import Coleta

SCHEMAS: dict[str, str] = {
    "status_leituras": """lido_em TIMESTAMP, momento TIMESTAMP, fonte VARCHAR, origem VARCHAR, linha VARCHAR,
        nome VARCHAR, operador VARCHAR, situacao VARCHAR, mensagem VARCHAR, normal BOOLEAN, tipo_msg VARCHAR,
        atualizado_fonte TIMESTAMP, fonte_url VARCHAR""",
    "status_ocorrencias_oficiais": """fonte VARCHAR, id_fonte VARCHAR, linhas VARCHAR, inicio TIMESTAMP,
        fim TIMESTAMP, hora_conhecida BOOLEAN, descricao VARCHAR, motivo VARCHAR, documento_url VARCHAR,
        fonte_url VARCHAR, visto_em TIMESTAMP""",
    "cge_alagamentos": """data DATE, zona VARCHAR, bairro VARCHAR, local VARCHAR, sentido VARCHAR,
        referencia VARCHAR, inicio TIMESTAMP, fim TIMESTAMP, ativo BOOLEAN, transitavel BOOLEAN,
        lido_em TIMESTAMP, fonte_url VARCHAR""",
    "plantao_noticias": """id VARCHAR, titulo VARCHAR, descricao VARCHAR, url VARCHAR, url_google VARCHAR,
        veiculo VARCHAR, veiculo_host VARCHAR, veiculo_tipo VARCHAR, confiavel BOOLEAN, publicado TIMESTAMP,
        data_evento DATE, coletado_em TIMESTAMP, feeds VARCHAR, dominio VARCHAR, linhas VARCHAR,
        operador VARCHAR, tipo VARCHAR, aceita BOOLEAN, motivo VARCHAR""",
    "plantao_coletas": """lido_em TIMESTAMP, fonte VARCHAR, nome VARCHAR, url VARCHAR, chave VARCHAR, ok BOOLEAN,
        http_status INTEGER, erro VARCHAR, itens INTEGER, bytes INTEGER, sha256 VARCHAR, arquivo VARCHAR,
        novo BOOLEAN""",
}

_BASE_NOTICIA = ["id", "titulo", "descricao", "url", "url_google", "veiculo", "veiculo_host", "veiculo_tipo",
                 "confiavel", "publicado", "coletado_em", "feeds"]


def _colunas(tabela: str) -> list[tuple[str, str]]:
    return [(c.split()[0], c.split()[1]) for c in " ".join(SCHEMAS[tabela].split()).split(", ")]


def _sem_nan(df: pd.DataFrame) -> pd.DataFrame:
    return df.astype(object).where(df.notna(), None)


def _txt(v) -> str:
    return v if isinstance(v, str) else ""


def existe(con: duckdb.DuckDBPyConnection, tabela: str) -> bool:
    return storage.table_exists("silver", tabela, con)


def criar_tabelas(con: duckdb.DuckDBPyConnection) -> None:
    for t, ddl in SCHEMAS.items():
        con.execute(f"CREATE TABLE IF NOT EXISTS silver.{t} ({ddl})")


def inserir(con: duckdb.DuckDBPyConnection, tabela: str, linhas: pd.DataFrame | Iterable[dict],
            onde_novo: str | None = None) -> int:
    """Acrescenta linhas a `silver.tabela`. Com `onde_novo`, só as que ainda não estão lá."""
    df = linhas if isinstance(linhas, pd.DataFrame) else pd.DataFrame(list(linhas))
    if df.empty:
        return 0
    cols = _colunas(tabela)
    df = _sem_nan(df.reindex(columns=[c for c, _ in cols]))
    sel = ", ".join(f"CAST(n.{c} AS {t}) AS {c}" for c, t in cols)
    sql = f"INSERT INTO silver.{storage.ident(tabela)} SELECT {sel} FROM _novos n"
    if onde_novo:
        sql += f" WHERE NOT EXISTS (SELECT 1 FROM silver.{tabela} t WHERE {onde_novo})"
    with storage.registrado(con, "_novos", df):
        con.execute(sql)
    return len(df)


def gravar_parquet(con: duckdb.DuckDBPyConnection) -> None:
    for t in SCHEMAS:
        storage.copiar_parquet(con, "silver", t, config.SILVER / f"{t}.parquet")


# --- notícias -------------------------------------------------------------------------------

def _classificar(df: pd.DataFrame) -> pd.DataFrame:
    """(Re)aplica as regras de relevância. Notícia de veículo fora da lista é recusada."""
    out = []
    for r in df.itertuples(index=False):
        c = nt.classificar_noticia(r.titulo, _txt(r.descricao))
        if not r.confiavel:
            c["aceita"], c["motivo"] = False, "veiculo_fora_da_lista"
        pub = None if pd.isna(r.publicado) else pd.Timestamp(r.publicado).to_pydatetime()
        out.append({"dominio": c["dominio"], "linhas": ",".join(c["linhas"]), "operador": c["operador"],
                    "tipo": c["tipo"], "aceita": c["aceita"], "motivo": c["motivo"],
                    "data_evento": nt.data_evento(r.titulo, pub)})
    cls = pd.DataFrame(out, index=df.index)
    return pd.concat([df.drop(columns=[c for c in cls.columns if c in df.columns]), cls], axis=1)


def _consolidar(df: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por notícia (mesmo veículo e título). Prefere o link direto do veículo ao do Google."""
    df = df.reindex(columns=_BASE_NOTICIA).copy()
    df["publicado"] = pd.to_datetime(df["publicado"])
    df["coletado_em"] = pd.to_datetime(df["coletado_em"])
    df["_tem_url"] = df["url"].map(lambda u: isinstance(u, str) and u != "")
    df = df.sort_values(["_tem_url", "publicado"], ascending=[False, True])
    return df.groupby("id", as_index=False, sort=False).agg({
        "titulo": "first", "descricao": lambda s: max(map(_txt, s), key=len),
        "url": lambda s: next((u for u in s if _txt(u)), None),
        "url_google": lambda s: next((u for u in s if _txt(u)), None),
        "veiculo": "first", "veiculo_host": "first", "veiculo_tipo": "first", "confiavel": "max",
        "publicado": "min", "coletado_em": "min",
        "feeds": lambda s: ",".join(sorted({f for v in s for f in _txt(v).split(",") if f})),
    })


def _juntar_noticias(con: duckdb.DuckDBPyConnection, novos: list[dict]) -> tuple[int, int]:
    """Upsert em silver.plantao_noticias e reclassificação dos últimos 10 dias. (novas, na janela)."""
    df = _consolidar(pd.DataFrame(novos)) if novos else pd.DataFrame(columns=_BASE_NOTICIA)
    if not df.empty:
        # guarda o que veio da busca do Google (já temática) ou o que toca em trilhos/chuva
        dom = [nt.classificar_noticia(t, _txt(d))["dominio"] for t, d in zip(df.titulo, df.descricao)]
        df = df[[f.startswith("gn_") or d is not None for f, d in zip(df.feeds, dom)]]
    ids = [str(i) for i in df["id"]]
    antigos = con.execute("""SELECT * FROM silver.plantao_noticias
                             WHERE publicado >= ? OR list_contains(?::VARCHAR[], id)""",
                          [horario.agora() - timedelta(days=10), ids]).df()
    n_novas = len(set(ids) - set(antigos["id"]))
    partes = [p for p in (antigos.reindex(columns=_BASE_NOTICIA), df) if not p.empty]
    if not partes:
        return 0, 0
    juntos = _classificar(_consolidar(pd.concat(partes, ignore_index=True)).reset_index(drop=True))
    con.execute("DELETE FROM silver.plantao_noticias WHERE list_contains(?::VARCHAR[], id)",
                [[str(i) for i in juntos["id"]]])
    inserir(con, "plantao_noticias", juntos)
    return n_novas, len(juntos)


# --- gravação de um ciclo ---------------------------------------------------------------------

def _atualizar_declaracoes(con: duckdb.DuckDBPyConnection, oficiais: list[dict]) -> None:
    """Declaração já vista ganha o fim e o texto mais recentes; declaração nova entra."""
    with storage.registrado(con, "_of", _sem_nan(pd.DataFrame(oficiais))):
        con.execute("""UPDATE silver.status_ocorrencias_oficiais t SET fim = CAST(o.fim AS TIMESTAMP),
                         linhas = o.linhas, descricao = o.descricao, motivo = o.motivo, documento_url = o.documento_url
                       FROM _of o WHERE t.fonte = o.fonte AND t.id_fonte = o.id_fonte""")
    inserir(con, "status_ocorrencias_oficiais", oficiais, "t.fonte = n.fonte AND t.id_fonte = n.id_fonte")


def gravar_silver(con: duckdb.DuckDBPyConnection, leituras: list[dict], oficiais: list[dict],
                  cge: dict, itens: list[dict], coletas: list[Coleta]) -> dict:
    criar_tabelas(con)
    inserir(con, "status_leituras", [r for r in leituras if r["origem"] == "agora"])
    inserir(con, "status_leituras", [r for r in leituras if r["origem"] == "historico"],
            "t.origem = 'historico' AND t.fonte = n.fonte AND t.linha = n.linha AND t.momento = n.momento "
            "AND t.situacao = n.situacao")
    if oficiais:
        _atualizar_declaracoes(con, oficiais)
    for dia, pts in cge.items():
        con.execute("DELETE FROM silver.cge_alagamentos WHERE data = ?", [dia])
        inserir(con, "cge_alagamentos", pts)
    novas, total = _juntar_noticias(con, itens)
    inserir(con, "plantao_coletas", [c.registro() for c in coletas])
    gravar_parquet(con)
    return {"noticias_novas": novas, "noticias_janela": total}
