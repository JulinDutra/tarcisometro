"""Plantão ao vivo: status oficial de todas as linhas + notícias + contador de dias sem falha.

    python -m observatorio plantao                  # um ciclo
    python -m observatorio vigiar --intervalo 300   # um ciclo a cada 5 min, para sempre

Cada ciclo:
  1. lê o status oficial de cada operador (status_linhas.FONTES) e os pontos de alagamento do CGE;
  2. lê o Google Notícias e os feeds dos veículos (noticias.py);
  3. guarda cada resposta em bronze (data/bronze/plantao/<fonte>/<dia>/<hora>.<ext>.gz + .meta).
     Para não encher o disco, uma resposta cujo conteúdo LIDO é igual ao da anterior não é
     copiada de novo: a coleta fica registrada em silver.plantao_coletas apontando para o
     arquivo anterior;
  4. atualiza silver: status_leituras (só acrescenta), status_ocorrencias_oficiais,
     cge_alagamentos, plantao_noticias e plantao_coletas (+ Parquet de cada uma);
  5. calcula episódios, grupos de notícias, confirmação e contador (transform/plantao.py) e
     grava plantao.json em data/gold e web/public/data.

Uma fonte fora do ar não derruba o ciclo: ela aparece com ok=false em "fontes_ativas".
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import sys
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

from .. import config, horario, http, storage
from ..transform import plantao as tp
from . import curated
from . import noticias as nt
from . import status_linhas as sl

BRONZE = config.BRONZE / "plantao"
_INDICE = BRONZE / "_ultimas.json"   # última assinatura gravada por fonte (deduplicação)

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


def _colunas(tabela: str) -> list[tuple[str, str]]:
    return [tuple(c.split()[:2]) for c in " ".join(SCHEMAS[tabela].split()).split(", ")]


# --- download + bronze -------------------------------------------------------------------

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


_indice: dict[str, dict] | None = None


def _ler_indice() -> dict[str, dict]:
    global _indice
    if _indice is None:
        try:
            _indice = json.loads(_INDICE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _indice = {}
    return _indice


def _sem_carimbo(dados):
    """Tira o "atualizado em" que a fonte muda a cada leitura mesmo sem mudar o status."""
    if isinstance(dados, dict):
        return {k: _sem_carimbo(v) for k, v in dados.items() if k != "atualizado_fonte"}
    if isinstance(dados, list):
        return [_sem_carimbo(v) for v in dados]
    return dados


def _assinatura(dados) -> str:
    return hashlib.sha256(json.dumps(_sem_carimbo(dados), default=str, sort_keys=True, ensure_ascii=False)
                          .encode("utf-8")).hexdigest()


def _guardar_bronze(c: Coleta, ext: str, assinatura: str) -> None:
    """Grava a resposta bruta (gzip) + .meta, a menos que o conteúdo lido seja igual ao anterior."""
    chave = c.fonte + (f"|{c.chave}" if c.chave else "")
    idx = _ler_indice()
    ant = idx.get(chave)
    if ant and ant.get("assinatura") == assinatura and (BRONZE / ant["arquivo"]).exists():
        c.arquivo, c.novo = ant["arquivo"], False
        return
    sufixo = f"_{c.chave}" if c.chave else ""
    rel = Path(c.fonte) / f"{c.lido_em:%Y-%m-%d}" / f"{c.lido_em:%H%M%S}{sufixo}.{ext}.gz"
    dest = BRONZE / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(gzip.compress(c.conteudo or b"", compresslevel=6))
    meta = {"url": c.url, "fonte": c.fonte, "chave": c.chave, "status": c.http_status,
            "fetched_at": c.lido_em.replace(tzinfo=config.TZ_SP).astimezone(timezone.utc).isoformat(),
            "sha256": c.sha256, "bytes": len(c.conteudo or b""), "compressao": "gzip",
            "assinatura_conteudo_lido": assinatura}
    dest.with_name(dest.name + ".meta").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    c.arquivo, c.novo = rel.as_posix(), True
    idx[chave] = {"assinatura": assinatura, "arquivo": c.arquivo}
    tmp = _INDICE.with_suffix(".tmp")
    tmp.write_text(json.dumps(idx, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, _INDICE)


def _baixar(fonte: str, nome: str, url: str, ext: str, ler, *, params: dict | None = None,
            chave: str | None = None):
    """Baixa, lê e guarda em bronze. Devolve (Coleta, dados lidos ou None). Nunca levanta."""
    c = Coleta(fonte, nome, url, chave, lido_em=horario.agora())
    dados = None
    try:
        r = http.fetch(url, params=params, retries=2, timeout=25)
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
            _guardar_bronze(c, ext, _assinatura(dados) if c.ok else (c.sha256 or ""))
        except OSError as exc:
            c.erro = (c.erro or "") + f" | bronze: {exc}"
    if c.ok:
        c.itens = len(dados) if isinstance(dados, (list, dict)) else 0
    return c, dados


# --- coleta: status oficial ----------------------------------------------------------------

def _texto(b: bytes) -> str:
    return b.decode("utf-8", errors="replace")


def _ler_status(fonte: str):
    info = sl.FONTES[fonte]
    if fonte == "metro":
        return lambda b: {"agora": sl.parse_metro(_texto(b)), "historico": []}
    if fonte.startswith("motiva"):
        def ler(b):
            agora, hist = sl.parse_motiva(_texto(b), info["linhas"])
            return {"agora": agora, "historico": hist}
        return ler
    if fonte == "cptm":
        return lambda b: {"agora": sl.parse_cptm(b), "historico": []}
    if fonte == "tic":
        return lambda b: {"agora": sl.parse_tic(b), "historico": []}
    if fonte in ("trivia", "linhauni"):
        return lambda b: {"agora": sl.parse_lista(b), "historico": []}
    if fonte == "tic_ocorrencias":
        return lambda b: {"ocorrencias": sl.parse_ocorrencias(b, fonte, ["7"])}
    if fonte == "trivia_ocorrencias":
        return lambda b: {"ocorrencias": sl.parse_ocorrencias(b, fonte, [])}
    raise KeyError(fonte)


def _leitura_row(c: Coleta, info: dict, r: dict, origem: str) -> dict:
    nome, operador = config.LINHAS[r["linha"]]
    normal, tipo = tp.normal_e_tipo(r["situacao"], r.get("mensagem"))
    return {"lido_em": c.lido_em, "momento": r["momento"] if origem == "historico" else c.lido_em,
            "fonte": c.fonte, "origem": origem, "linha": r["linha"], "nome": nome, "operador": operador,
            "situacao": r["situacao"], "mensagem": r.get("mensagem"), "normal": normal, "tipo_msg": tipo,
            "atualizado_fonte": r.get("atualizado_fonte") if origem == "agora" else None,
            "fonte_url": info["url"]}


def coletar_status() -> tuple[list[dict], list[dict], list[Coleta]]:
    leituras, oficiais, coletas = [], [], []
    for fonte, info in sl.FONTES.items():
        c, dados = _baixar(fonte, info["nome"], info["url"], info["ext"], _ler_status(fonte))
        coletas.append(c)
        if not c.ok or not dados:
            continue
        for r in dados.get("agora", []):
            leituras.append(_leitura_row(c, info, r, "agora"))
        for r in dados.get("historico", []):
            leituras.append(_leitura_row(c, info, r, "historico"))
        for o in dados.get("ocorrencias", []):
            oficiais.append({**o, "fonte_url": info["url"], "visto_em": c.lido_em})
        c.itens = len(dados.get("agora", [])) + len(dados.get("historico", [])) + len(dados.get("ocorrencias", []))
    return leituras, oficiais, coletas


def _cge_feitos(con) -> set[str]:
    """Dias do CGE já lidos depois de terminar (a lista do dia não muda mais)."""
    if not _existe(con, "plantao_coletas"):
        return set()
    return {k for (k,) in con.execute(
        """SELECT DISTINCT chave FROM silver.plantao_coletas WHERE fonte = 'cge' AND ok
           AND lido_em >= CAST(try_strptime(chave, '%Y-%m-%d') AS TIMESTAMP) + INTERVAL 1 DAY""").fetchall()}


def _dias_cge_pendentes(con, hoje: date) -> list[date]:
    """Hoje sempre; dias anteriores (até 7) só se ainda não foram lidos depois de terminar."""
    feitos = _cge_feitos(con)
    dias = [hoje]
    for k in range(1, config.PLANTAO_JANELA_DIAS + 1):
        d = hoje - timedelta(days=k)
        if d.isoformat() not in feitos:
            dias.append(d)
    return dias


def dias_cge_historicos(con, hoje: date, n: int) -> list[date]:
    """Até n dias antigos ainda não lidos, do mais recente ao mais antigo: o mandato, depois 2019–2022."""
    feitos = _cge_feitos(con)
    dias, d = [], hoje - timedelta(days=config.PLANTAO_JANELA_DIAS + 1)
    while d >= config.BASELINE_INICIO and len(dias) < n:
        if d.isoformat() not in feitos:
            dias.append(d)
        d -= timedelta(days=1)
    return dias


def _trava_historico() -> bool:
    try:
        return time.time() - config.CGE_HIST_TRAVA.stat().st_mtime < 900
    except OSError:
        return False


def coletar_cge(dias: list[date], historicos: list[date] = ()) -> tuple[dict[date, list[dict]], list[Coleta]]:
    """Dias recentes primeiro. Os antigos vão devagar e param no primeiro erro (bloqueio ou fora do ar)."""
    pontos, coletas = {}, []
    for d in [*dias, *historicos]:
        if d in historicos:
            if any(not c.ok for c in coletas):
                break
            time.sleep(config.CGE_HIST_ESPERA_S)
        c, dados = _baixar("cge", sl.CGE["nome"], sl.CGE["url"], "html",
                           lambda b, d=d: sl.parse_cge(_texto(b), d), params=sl.cge_params(d), chave=d.isoformat())
        coletas.append(c)
        if c.ok:
            pontos[d] = [{**p, "lido_em": c.lido_em, "fonte_url": c.url} for p in dados]
    return pontos, coletas


# --- coleta: notícias -----------------------------------------------------------------------

_ultimo_feed: dict[str, float] = {}
FEED_ESPERA_APOS_ERRO_S = 3600 - config.PLANTAO_FEEDS_INTERVALO_S


def _janela_google(con) -> str:
    """when:7d na primeira carga (ou depois de 36 h sem ler o Google); when:2d no resto."""
    if _existe(con, "plantao_coletas"):
        ult = con.execute("""SELECT max(lido_em) FROM silver.plantao_coletas
                             WHERE fonte LIKE 'gn_%' AND ok""").fetchone()[0]
        if ult is not None and horario.agora() - ult < timedelta(hours=36):
            return "when:2d"
    return "when:7d"


def coletar_noticias(janela: str, feeds_tambem: bool) -> tuple[list[dict], list[Coleta]]:
    itens, coletas = [], []
    for qid, q in config.GOOGLE_NEWS_QUERIES.items():
        params = {"q": q.format(janela=janela), **config.GOOGLE_NEWS_PARAMS}
        c, dados = _baixar(qid, f"Google Notícias: {qid.removeprefix('gn_')}", config.GOOGLE_NEWS_RSS, "xml",
                           lambda b, qid=qid: nt.parse_rss(b, qid, google=True), params=params)
        coletas.append(c)
        if c.ok:
            itens += [dict(i, coletado_em=c.lido_em) for i in dados]
    for fid, (nome, url) in config.NOTICIAS_FEEDS.items():
        if not feeds_tambem and time.monotonic() - _ultimo_feed.get(fid, -1e9) < config.PLANTAO_FEEDS_INTERVALO_S:
            continue
        _ultimo_feed[fid] = time.monotonic()
        c, dados = _baixar(fid, nome, url, "xml", lambda b, fid=fid: nt.parse_rss(b, fid))
        coletas.append(c)
        if c.ok:
            itens += [dict(i, coletado_em=c.lido_em) for i in dados]
        else:  # feed fora do ar ou atrás de verificação anti-robô: tenta de novo só daqui a 1 h
            _ultimo_feed[fid] += FEED_ESPERA_APOS_ERRO_S
    return itens, coletas


def _txt(v) -> str:
    return v if isinstance(v, str) else ""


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


_BASE_NOTICIA = ["id", "titulo", "descricao", "url", "url_google", "veiculo", "veiculo_host", "veiculo_tipo",
                 "confiavel", "publicado", "coletado_em", "feeds"]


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


def _juntar_noticias(con, novos: list[dict]) -> tuple[int, int]:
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
    _inserir(con, "plantao_noticias", juntos)
    return n_novas, len(juntos)


# --- silver ---------------------------------------------------------------------------------

def _existe(con, tabela: str) -> bool:
    return con.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema='silver' "
                       "AND table_name=?", [tabela]).fetchone()[0] > 0


def _criar_tabelas(con) -> None:
    for t, ddl in SCHEMAS.items():
        con.execute(f"CREATE TABLE IF NOT EXISTS silver.{t} ({ddl})")


def _inserir(con, tabela: str, linhas, onde_novo: str | None = None) -> int:
    df = linhas if isinstance(linhas, pd.DataFrame) else pd.DataFrame(linhas)
    if df.empty:
        return 0
    cols = _colunas(tabela)
    df = df.reindex(columns=[c for c, _ in cols])
    df = df.astype(object).where(df.notna(), None)
    con.register("_novos", df)
    sel = ", ".join(f"CAST(n.{c} AS {t}) AS {c}" for c, t in cols)
    sql = f"INSERT INTO silver.{tabela} SELECT {sel} FROM _novos n"
    if onde_novo:
        sql += f" WHERE NOT EXISTS (SELECT 1 FROM silver.{tabela} t WHERE {onde_novo})"
    con.execute(sql)
    con.unregister("_novos")
    return len(df)


def _parquet(con) -> None:
    for t in SCHEMAS:
        out = config.SILVER / f"{t}.parquet"
        tmp = out.with_suffix(".tmp.parquet")
        con.execute(f"COPY silver.{t} TO '{tmp.as_posix()}' (FORMAT PARQUET)")
        os.replace(tmp, out)


def _conectar(tentativas: int = 4):
    """O DuckDB aceita um escritor por vez: espera um pouco se outro processo estiver gravando."""
    for k in range(tentativas):
        try:
            return storage.connect()
        except Exception:
            if k == tentativas - 1:
                raise
            time.sleep(3)


def gravar_silver(con, leituras, oficiais, cge, itens, coletas) -> dict:
    _criar_tabelas(con)
    agora_rows = [r for r in leituras if r["origem"] == "agora"]
    hist_rows = [r for r in leituras if r["origem"] == "historico"]
    _inserir(con, "status_leituras", agora_rows)
    _inserir(con, "status_leituras", hist_rows,
             "t.origem = 'historico' AND t.fonte = n.fonte AND t.linha = n.linha AND t.momento = n.momento "
             "AND t.situacao = n.situacao")
    if oficiais:
        df = pd.DataFrame(oficiais)
        con.register("_of", df.astype(object).where(pd.notna(df), None))
        con.execute("""UPDATE silver.status_ocorrencias_oficiais t SET fim = CAST(o.fim AS TIMESTAMP),
                         linhas = o.linhas, descricao = o.descricao, motivo = o.motivo, documento_url = o.documento_url
                       FROM _of o WHERE t.fonte = o.fonte AND t.id_fonte = o.id_fonte""")
        con.unregister("_of")
        _inserir(con, "status_ocorrencias_oficiais", oficiais, "t.fonte = n.fonte AND t.id_fonte = n.id_fonte")
    for dia, pts in cge.items():
        con.execute("DELETE FROM silver.cge_alagamentos WHERE data = ?", [dia])
        _inserir(con, "cge_alagamentos", pts)
    novas, total = _juntar_noticias(con, itens)
    _inserir(con, "plantao_coletas", [c.registro() for c in coletas])
    _parquet(con)
    return {"noticias_novas": novas, "noticias_janela": total}


# --- cálculo --------------------------------------------------------------------------------

_NOMES_URL = {i["url"]: i["nome"] for i in sl.FONTES.values()}
_NOMES_FONTE = {f: i["nome"] for f, i in sl.FONTES.items()}


def _nulo(v):
    """NaN/NaT do pandas -> None (NaN não é JSON válido)."""
    try:
        return None if pd.isna(v) else v
    except (TypeError, ValueError):  # listas e afins
        return v


def _limpar(o):
    if isinstance(o, dict):
        return {k: _limpar(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_limpar(v) for v in o]
    return None if isinstance(o, float) and o != o else o


def _eventos(con, desde: datetime):
    leituras = con.execute("SELECT * FROM silver.status_leituras WHERE momento >= ?", [desde]).df()
    ev_status = tp.eventos_de_status(tp.log_status(leituras), _NOMES_URL)
    of = con.execute("SELECT * FROM silver.status_ocorrencias_oficiais WHERE inicio >= ?", [desde]).df()
    of_dicts = [{k: (v.to_pydatetime() if isinstance(v, pd.Timestamp) else v)
                 for k, v in ((k, _nulo(v)) for k, v in r.items())} for r in of.to_dict("records")]
    eventos = tp.fundir_oficiais(ev_status, tp.eventos_de_declaracoes(of_dicts, _NOMES_FONTE))
    nts = con.execute("""SELECT * FROM silver.plantao_noticias WHERE aceita AND data_evento >= ?
                         AND publicado IS NOT NULL""", [desde.date()]).df()
    itens = []
    for r in nts.to_dict("records"):
        r = {k: _nulo(v) for k, v in r.items()}
        itens.append({"id": r["id"], "titulo": r["titulo"], "url": r["url"], "url_google": r["url_google"],
                      "veiculo": r["veiculo"], "publicado": pd.Timestamp(r["publicado"]).to_pydatetime(),
                      "data_evento": pd.Timestamp(r["data_evento"]).date(), "dominio": r["dominio"],
                      "linhas": [l for l in (r["linhas"] or "").split(",") if l], "operador": r["operador"],
                      "tipo": r["tipo"]})
    grupos = tp.agrupar(itens)
    cge = con.execute("SELECT * FROM silver.cge_alagamentos WHERE data >= ?", [desde.date()]).df()
    cge_l = [{"data": pd.Timestamp(r["data"]).date(), "inicio": pd.Timestamp(r["inicio"]).to_pydatetime(),
              "transitavel": bool(r["transitavel"])} for r in cge.to_dict("records")]
    tp.vincular(grupos, eventos, {p["data"] for p in cge_l})
    return leituras, eventos, grupos, cge_l


def _fontes_ativas(con) -> list[dict]:
    df = con.execute("""SELECT fonte, nome, url, ok, lido_em, erro FROM silver.plantao_coletas
                        QUALIFY row_number() OVER (PARTITION BY fonte ORDER BY lido_em DESC) = 1""").df()
    ordem = list(sl.FONTES) + ["cge"] + list(config.GOOGLE_NEWS_QUERIES) + list(config.NOTICIAS_FEEDS)
    df["_o"] = df.fonte.map(lambda f: ordem.index(f) if f in ordem else 999)
    def tipo(f: str) -> str:
        if f in config.GOOGLE_NEWS_QUERIES:
            return "busca"
        return "imprensa" if f in config.NOTICIAS_FEEDS else "oficial"
    return [{"nome": r.nome, "url": r.url, "ok": bool(r.ok), "tipo": tipo(r.fonte),
             "lido_em": horario.iso(pd.Timestamp(r.lido_em).to_pydatetime()),
             "erro": r.erro if isinstance(r.erro, str) else None}
            for r in df.sort_values("_o").itertuples(index=False)]


# --- placar do mandato: os contadores que mudam a cada ciclo -----------------------------------

CGE_DIA_URL = "https://www.cgesp.org/v3/alagamentos.jsp?dataBusca={d:%d/%m/%Y}&enviaBusca=Buscar"


def placar_alagamentos(con, hoje: date) -> dict:
    """Pontos de alagamento na capital desde o início do mandato. Só sai completo: dia sem leitura
    não é dia sem alagamento, então com algum dia faltando o número não é publicado."""
    inicio = config.MANDATO_INICIO
    feitos = _cge_feitos(con)
    n_dias = (hoje - inicio).days  # de 1º jan. 2023 até ontem
    lidos = sum((inicio + timedelta(days=k)).isoformat() in feitos for k in range(n_dias))
    out = {"completo": lidos == n_dias, "cobertura": round(lidos / n_dias, 3) if n_dias else 1.0,
           "fonte": {"url": sl.CGE["url"], "nome": "CGE, Prefeitura de São Paulo"}}
    if not out["completo"] or not _existe(con, "cge_alagamentos"):
        return out
    total, dias = con.execute("SELECT count(*), count(DISTINCT data) FROM silver.cge_alagamentos WHERE data >= ?",
                              [inicio]).fetchone()
    pior = con.execute("""SELECT data, count(*) AS n FROM silver.cge_alagamentos WHERE data >= ?
                          GROUP BY data ORDER BY n DESC, data DESC LIMIT 1""", [inicio]).fetchone()
    hoje_n = con.execute("SELECT count(*) FROM silver.cge_alagamentos WHERE data = ?", [hoje]).fetchone()[0]
    out.update(total=int(total), dias=int(dias), hoje=int(hoje_n), ate=hoje.isoformat(),
               pior={"data": pior[0].isoformat(), "pontos": int(pior[1]), "url": CGE_DIA_URL.format(d=pior[0])} if pior else None)
    return out


def _categoria(i: dict) -> str | None:
    if i["tipo"] == "descarrilamento":
        return "descarrilamentos"
    if i["tipo"] == "incendio":
        return "incendios"
    if i["tipo"] == "colisao":
        return "colisoes"
    if (i.get("feridos") or 0) > 0 or (i.get("mortos") or 0) > 0:
        return "vitimas"
    return None


def placar_trilhos(con) -> dict | None:
    """Descarrilamentos, incêndios, colisões e casos com feridos ou mortos em trens e metrô desde 2023.

    Base: a lista curada (cada caso com fonte). Depois da última data curada, entram os
    descarrilamentos do plantão com 2+ veículos na mesma linha, fora dos que a lista já tem
    (mesma linha, até 2 dias de diferença). É contagem de casos noticiados: "pelo menos".
    """
    itens = [i for i in curated.load("incidentes_notaveis", registrar=False) if i["dominio"] == "trilhos"]
    if not itens:
        return None
    inicio = config.MANDATO_INICIO
    horizonte = max(date.fromisoformat(str(i["data"])[:10]) for i in itens)
    eventos = []
    for i in itens:
        d, cat = date.fromisoformat(str(i["data"])[:10]), _categoria(i)
        if d >= inicio and cat:
            f = (i.get("fontes") or [{}])[0]
            eventos.append({"data": d, "linhas": set(i["linhas"]), "cat": cat, "url": f.get("url"),
                            "veiculo": f.get("veiculo"), "titulo": i["titulo"]})
    if _existe(con, "plantao_noticias"):
        nts = con.execute("""SELECT data_evento, linhas, veiculo, url, titulo, publicado FROM silver.plantao_noticias
                             WHERE aceita AND dominio = 'trilhos' AND tipo = 'descarrilamento' AND data_evento > ?
                             ORDER BY publicado""", [horizonte]).fetchall()
        por_linha: dict[tuple[date, str], list] = {}
        for d, linhas, veiculo, url, titulo, _ in nts:
            for l in (linhas or "").split(","):
                if l:
                    por_linha.setdefault((d, l), []).append((veiculo, url, titulo))
        for (d, l), lst in sorted(por_linha.items()):
            if len({v for v, _, _ in lst}) < 2:
                continue
            if any(l in e["linhas"] and abs((e["data"] - d).days) <= 2 for e in eventos):
                continue
            v, url, titulo = lst[0]
            eventos.append({"data": d, "linhas": {l}, "cat": "descarrilamentos", "url": url, "veiculo": v,
                            "titulo": titulo})
    if not eventos:
        return None
    ult = max(eventos, key=lambda e: e["data"])
    conta = {c: sum(e["cat"] == c for e in eventos) for c in ("descarrilamentos", "incendios", "colisoes", "vitimas")}
    return {"total": len(eventos), **conta,
            "ultimo": {"data": ult["data"].isoformat(), "linhas": sorted(ult["linhas"], key=int), "url": ult["url"],
                       "veiculo": ult["veiculo"], "titulo": ult["titulo"]}}


def calcular(con) -> dict:
    agora = horario.agora()
    hoje = agora.date()
    leituras, eventos, grupos, cge = _eventos(con, agora - timedelta(days=10))
    cont = tp.contador(tp.eventos_contados(eventos, grupos), hoje)
    if cont["ultima"] is None:  # nada em 10 dias: procura mais longe só para o "dias sem falha"
        _, ev90, gr90, _ = _eventos(con, agora - timedelta(days=90))
        longe = tp.contador(tp.eventos_contados(ev90, gr90), hoje)
        cont["dias_desde_a_ultima"], cont["ultima"] = longe["dias_desde_a_ultima"], longe["ultima"]
    return {
        "atualizado": horario.iso(agora),
        "contador": cont,
        "status": tp.status_atual(leituras),
        "ocorrencias": tp.ocorrencias(eventos, grupos, cge, hoje),
        "fontes_ativas": _fontes_ativas(con),
        "placar": {"alagamentos": placar_alagamentos(con, hoje), "trilhos": placar_trilhos(con)},
    }


def gravar_json(payload: dict) -> None:
    texto = json.dumps(_limpar(payload), ensure_ascii=False, indent=1, allow_nan=False)
    for pasta in (config.GOLD, config.SITE_DATA):
        pasta.mkdir(parents=True, exist_ok=True)
        tmp = pasta / "plantao.json.tmp"
        tmp.write_text(texto, encoding="utf-8")
        os.replace(tmp, pasta / "plantao.json")


# --- ciclo e laço ---------------------------------------------------------------------------

def ciclo(feeds_sempre: bool = True) -> dict:
    """Um ciclo completo. Só levanta exceção se o armazém estiver inacessível."""
    config.ensure_dirs()
    with _conectar() as con:
        _criar_tabelas(con)
        dias_cge = _dias_cge_pendentes(con, horario.agora().date())
        dias_hist = [] if _trava_historico() else dias_cge_historicos(con, horario.agora().date(),
                                                                       config.CGE_HIST_DIAS)
        janela = _janela_google(con)
    leituras, oficiais, c_status = coletar_status()
    cge, c_cge = coletar_cge(dias_cge, dias_hist)
    itens, c_news = coletar_noticias(janela, feeds_sempre)
    coletas = c_status + c_cge + c_news
    with _conectar() as con:
        info = gravar_silver(con, leituras, oficiais, cge, itens, coletas)
        payload = calcular(con)
    gravar_json(payload)
    erros = sorted({c.fonte for c in coletas if not c.ok})
    return {"payload": payload, "coletas": len(coletas), "erros": erros, "itens_lidos": len(itens),
            "status_fontes_ok": sum(c.ok for c in c_status), "status_fontes": len(c_status), **info}


def historico_cge(max_dias: int, lote: int = 30) -> int:
    """Carga longa do histórico do CGE, em lotes. Para quando acaba ou no primeiro erro."""
    config.ensure_dirs()
    lidos = 0
    try:
        while lidos < max_dias:
            config.CGE_HIST_TRAVA.write_text(str(os.getpid()), encoding="utf-8")
            with _conectar() as con:
                _criar_tabelas(con)
                dias = dias_cge_historicos(con, horario.agora().date(), min(lote, max_dias - lidos))
            if not dias:
                break
            cge, coletas = coletar_cge([], dias)
            with _conectar() as con:
                gravar_silver(con, [], [], cge, [], coletas)
            lidos += len(cge)
            print(f"{horario.agora():%H:%M:%S} CGE: {len(cge)} dias ({dias[-1]} a {dias[0]}), {lidos} no total",
                  flush=True)
            if len(cge) < len(dias):
                erro = next((c.erro for c in coletas if not c.ok), "")
                print(f"CGE parou de responder ({erro}). Tente mais tarde.", file=sys.stderr, flush=True)
                break
    finally:
        config.CGE_HIST_TRAVA.unlink(missing_ok=True)
    return lidos


def resumo_linha(r: dict) -> str:
    p = r["payload"]
    c = p["contador"]
    aceitas = sum(1 for o in p["ocorrencias"] if o["origem"] == "noticia")
    txt = (f"{horario.agora():%H:%M:%S} status {r['status_fontes_ok']}/{r['status_fontes']} fontes, "
           f"{len(p['status'])} linhas | notícias {r['itens_lidos']} lidas, {r['noticias_novas']} novas | "
           f"ocorrências {len(p['ocorrencias'])} ({aceitas} só de notícia) | dias_desde_a_ultima={c['dias_desde_a_ultima']} "
           f"hoje={c['falhas_hoje']} 7d={c['falhas_7d']}")
    if r["erros"]:
        txt += f" | falharam: {', '.join(r['erros'])}"
    return txt


def vigiar(intervalo_s: int = config.PLANTAO_INTERVALO_S) -> None:
    print(f"plantão: um ciclo a cada {intervalo_s} s (Ctrl+C para parar)", flush=True)
    primeiro = True
    while True:
        t0 = time.monotonic()
        try:
            print(resumo_linha(ciclo(feeds_sempre=primeiro)), flush=True)
            primeiro = False
        except KeyboardInterrupt:
            raise
        except Exception as exc:  # nem o armazém travado derruba o laço
            print(f"{horario.agora():%H:%M:%S} ERRO no ciclo: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
        time.sleep(max(5.0, intervalo_s - (time.monotonic() - t0)))
