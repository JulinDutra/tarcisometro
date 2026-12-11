"""Plantão: de leituras de status + notícias a ocorrências, confirmação e contador.

Regras (todas aqui, todas testadas em tests/test_plantao.py):

1. Episódio oficial = falha no status publicado pelo operador. As mensagens são classificadas e
   agrupadas por transform.incidentes (mesmas regras do capítulo de trilhos). Para as linhas com
   histórico publicado (4, 5, 8, 9) o episódio vem do histórico; para as outras, das nossas
   leituras a cada ciclo. Declarações de ocorrência da TIC e da Trivia também são oficiais; se
   coincidem com um episódio da mesma linha, viram fonte extra dele (não contam duas vezes).
2. Notícias aceitas são agrupadas por evento: mesma linha, mesmo dia do fato e títulos
   parecidos ou publicados a até 3 h um do outro. Notícia que cita várias linhas entra no grupo
   de cada uma; grupos de linhas diferentes com as mesmas notícias viram um só.
3. Um grupo de trilhos é ligado a um episódio oficial da mesma linha quando a primeira notícia
   sai a até ±3 h do episódio, ou no mesmo dia depois do início dele. Ligado = confirmado, e
   as notícias viram fontes do episódio. Grupo solto é "confirmada" com 2+ veículos distintos.
   Alagamento é confirmado com 2+ veículos ou com ponto do CGE no mesmo dia.
4. Contador (só trilhos): eventos = episódios oficiais + grupos de notícias confirmados, com
   linha citada e não ligados a episódio. dias_desde_a_ultima = dias inteiros (horário de SP) desde o evento mais
   recente; 0 se foi hoje. "7 dias" = hoje e os 6 dias anteriores.
"""

from __future__ import annotations

import hashlib
import re
from datetime import date, datetime, timedelta

import pandas as pd

from .. import config, horario
from ..sources import noticias as nt
from ..sources import status_linhas as sl
from .incidentes import classificar, episodios

JANELA_PROXIMIDADE = timedelta(hours=3)
_ORDEM_TIPO = {"descarrilamento": 4, "acidente": 3, "paralisacao": 2, "falha": 1, "alagamento": 1, "outro": 0}


def nome_linha(l: str) -> str:
    return f"Linha {l}-{config.LINHAS[l][0]}" if l in config.LINHAS else f"Linha {l}"


def _ordem_linha(l: str) -> int:
    return int(l) if str(l).isdigit() else 99


# --- 1. episódios oficiais ---------------------------------------------------------------

def normal_e_tipo(situacao: str, mensagem: str | None) -> tuple[bool, str]:
    """(normal, tipo_msg). "normal" = sem falha: operação normal, encerrada ou programada."""
    tipo = classificar(situacao or "", mensagem or "")["tipo_msg"]
    return tipo != "falha", tipo


def log_status(leituras: pd.DataFrame) -> pd.DataFrame:
    """Log [linha, momento, situacao, descricao, fonte_url, fonte] para incidentes.episodios.

    Linhas com histórico do operador: o histórico + leituras da fonte principal depois da
    última mudança publicada (o histórico vem de cache e atrasa). Demais: leituras da fonte
    principal, só as mudanças.
    """
    cols = ["linha", "momento", "situacao", "descricao", "fonte_url", "fonte"]
    if leituras is None or leituras.empty:
        return pd.DataFrame(columns=cols)
    df = leituras.copy()
    df["descricao"] = df["mensagem"].fillna("").astype(str)
    partes = []
    for linha, g in df.groupby("linha", sort=False):
        principal = sl.PRIORIDADE.get(linha, [None])[0]
        hist_fonte = sl.HISTORICO.get(linha)
        agora = g[(g.origem == "agora") & (g.fonte == principal)]
        if hist_fonte:
            h = g[(g.origem == "historico") & (g.fonte == hist_fonte)]
            if not h.empty:
                partes.append(h[cols])
                agora = agora[agora.momento > h.momento.max()]
        agora = agora.sort_values("momento")
        chave = agora.situacao.astype(str) + "|" + agora.descricao
        partes.append(agora[chave.ne(chave.shift())][cols])
    partes = [p for p in partes if not p.empty]
    if not partes:
        return pd.DataFrame(columns=cols)
    return pd.concat(partes, ignore_index=True).sort_values(["linha", "momento"]).reset_index(drop=True)


def _tipo_status(causa: str | None, gravidade: str | None) -> str:
    if causa == "descarrilamento":
        return "descarrilamento"
    if causa == "pessoa_na_via":
        return "acidente"
    if gravidade == "interrupcao":
        return "paralisacao"
    return "falha"


def eventos_de_status(log: pd.DataFrame, nomes_fonte: dict[str, str] | None = None) -> list[dict]:
    """Episódios de falha (incidentes.episodios) como eventos oficiais."""
    if log is None or log.empty:
        return []
    # incidentes.episodios não aceita uma coluna "fim" só com episódios em aberto; um episódio
    # fechado de mentira, numa linha que não existe, garante o tipo da coluna e sai logo depois.
    t0 = pd.Timestamp("2000-01-01")
    sentinela = pd.DataFrame({"linha": ["_"] * 2, "momento": [t0, t0 + pd.Timedelta(minutes=1)],
                              "situacao": ["Paralisada", "Operação Normal"], "descricao": ["", ""],
                              "fonte_url": ["", ""]})
    entrada = pd.concat([log[["linha", "momento", "situacao", "descricao", "fonte_url"]], sentinela],
                        ignore_index=True)
    entrada["momento"] = pd.to_datetime(entrada["momento"])
    ep = episodios(entrada, "status")
    ep = ep[ep.linha != "_"] if not ep.empty else ep
    if ep.empty:
        return []
    nomes_fonte = nomes_fonte or {}
    primeira = {(r.linha, r.momento): r.situacao for r in log.itertuples(index=False)}
    out = []
    for r in ep.itertuples(index=False):
        inicio = pd.Timestamp(r.inicio).to_pydatetime()
        fim = None if pd.isna(r.fim) else pd.Timestamp(r.fim).to_pydatetime()
        situacao = primeira.get((r.linha, r.inicio)) or "falha"
        titulo = f"{nome_linha(r.linha)}: {situacao.lower()}"
        if r.descricao:
            titulo += f". {r.descricao}"
        out.append({
            "id": f"st-{r.linha}-{inicio:%Y%m%d%H%M}", "linhas": [r.linha], "inicio": inicio, "fim": fim,
            "hora_conhecida": True, "operador": config.LINHAS.get(r.linha, ("", None))[1],
            "titulo": titulo[:300], "tipo": _tipo_status(r.causa, r.gravidade), "dominio": "trilhos",
            "fontes": [{"veiculo": nomes_fonte.get(r.fonte_url, "status oficial do operador"),
                        "url": r.fonte_url, "publicado": inicio}],
            "noticias": [],
        })
    return out


def eventos_de_declaracoes(oficiais: list[dict], nomes_fonte: dict[str, str] | None = None) -> list[dict]:
    """Declarações de ocorrência (TIC, Trivia) como eventos oficiais."""
    nomes_fonte = nomes_fonte or {}
    out = []
    for d in oficiais:
        linhas = [l for l in str(d.get("linhas") or "").split(",") if l in config.LINHAS]
        if not linhas:
            continue
        operador = config.LINHAS[linhas[0]][1]
        motivo = d.get("motivo")
        inicio = d["inicio"]
        hora = bool(d.get("hora_conhecida"))
        quando = ""
        if hora:
            hm = lambda t: f"{t.hour}h{t:%M}"
            quando = f" das {hm(inicio)} às {hm(d['fim'])}" if d.get("fim") else f" às {hm(inicio)}"
        titulo = (", ".join(nome_linha(l) for l in linhas) + f": {motivo or 'problema na circulação'}{quando}"
                  f", segundo a {operador}")
        t = nt.norm(motivo or "")
        tipo = "descarrilamento" if "descarril" in t else "acidente" if re.search(r"pessoa|atropel", t) \
            else "falha"
        out.append({
            "id": f"oc-{d['fonte']}-{d['id_fonte']}", "linhas": linhas, "inicio": inicio, "fim": d.get("fim"),
            "hora_conhecida": hora, "operador": operador, "titulo": titulo, "tipo": tipo, "dominio": "trilhos",
            "fontes": [{"veiculo": nomes_fonte.get(d["fonte"], f"{operador}, declaração de ocorrência"),
                        "url": d.get("documento_url"), "publicado": inicio if hora else inicio.date()}],
            "noticias": [],
        })
    return out


def _intervalo(e: dict) -> tuple[datetime, datetime]:
    return e["inicio"], e["fim"] or e["inicio"]


def fundir_oficiais(status: list[dict], declaracoes: list[dict]) -> list[dict]:
    """Declaração que coincide com episódio da mesma linha vira fonte extra dele."""
    eventos = [dict(e, fontes=list(e["fontes"])) for e in status]
    usados: set[str] = set()
    soltos = []
    for d in sorted(declaracoes, key=lambda x: x["inicio"]):
        alvo = None
        for e in eventos:
            if not set(e["linhas"]) & set(d["linhas"]):
                continue
            if d["hora_conhecida"]:
                a0, a1 = _intervalo(d)
                b0, b1 = _intervalo(e)
                if a0 - timedelta(hours=1) <= b1 and b0 <= a1 + timedelta(hours=1):
                    alvo = e
                    break
            elif e["inicio"].date() == d["inicio"].date() and e["id"] not in usados:
                alvo = e
                break
        if alvo is None:
            soltos.append(d)
        else:
            usados.add(alvo["id"])
            alvo["fontes"].extend(d["fontes"])
    return eventos + soltos


# --- 2. agrupamento de notícias ----------------------------------------------------------

_PARADAS = set("""a o as os e de da do das dos em na no nas nos para por com sem apos ate que se um uma ao aos
sua seu mais menos nesta neste desta deste nessa nesse hoje ontem feira segunda terca quarta quinta sexta
sabado domingo sp sao paulo linha linhas trem trens metro cptm via tem ter fica ficam diz dizem video veja
apos durante entre sobre manha tarde noite madrugada""".split())
_GENERICAS_CHUVA = {"chuva", "chuvas", "temporal", "alagamento", "alagamentos", "forte", "fortes", "capital",
                    "cidade", "regiao", "tempestade", "provoca", "causa", "deixa"}


def tokens(titulo: str, dominio: str | None = None) -> set[str]:
    nomes = set(nt.NOMES_LINHA)
    ops = {"tic", "trivia", "viamobilidade", "viaquatro", "uni", "mobilidade", "quatro"}
    out = set()
    for w in nt.norm(titulo).split():
        if w in _PARADAS or w in nomes or w in ops or w.isdigit() or len(w) < 4:
            continue
        if dominio == "chuva" and w in _GENERICAS_CHUVA:
            continue
        out.add(w[:5])
    return out


def similaridade(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def _novo_grupo(item: dict, dominio: str, linhas: list[str]) -> dict:
    return {"dominio": dominio, "linhas": list(linhas), "data": item["data_evento"], "itens": [item]}


def _perto(g: dict, item: dict, limiar: float) -> bool:
    for m in g["itens"]:
        if abs(m["publicado"] - item["publicado"]) <= JANELA_PROXIMIDADE:
            return True
        if similaridade(m["_tok"], item["_tok"]) >= limiar:
            return True
    return False


def agrupar(itens: list[dict]) -> list[dict]:
    """Agrupa notícias aceitas (dicts com titulo, publicado, data_evento, dominio, linhas...)."""
    itens = [dict(i, _tok=tokens(i["titulo"], i["dominio"])) for i in itens
             if i.get("publicado") is not None and i.get("data_evento") is not None]
    itens.sort(key=lambda i: i["publicado"])
    grupos: list[dict] = []

    # trilhos com linha: um grupo por linha e dia
    por_linha: dict[str, list[dict]] = {}
    for it in (i for i in itens if i["dominio"] == "trilhos" and i["linhas"]):
        varias = len(it["linhas"]) > 1
        for l in it["linhas"]:
            cands = [g for g in por_linha.get(l, []) if g["data"] == it["data_evento"]
                     and (varias or _perto(g, it, 0.2))]
            if cands:
                if it not in cands[-1]["itens"]:
                    cands[-1]["itens"].append(it)
            else:
                g = _novo_grupo(it, "trilhos", [l])
                por_linha.setdefault(l, []).append(g)
                grupos.append(g)
    # grupos do mesmo dia que dividem uma notícia são o mesmo evento: a notícia de várias linhas
    # confirma um evento só, não um por linha. Fora isso a contagem é por linha.
    fundidos: list[dict] = []
    for g in grupos:
        ids = {i["id"] for i in g["itens"]}
        juntar = [f for f in fundidos if f["data"] == g["data"] and ids & {i["id"] for i in f["itens"]}]
        if not juntar:
            fundidos.append(g)
            continue
        alvo = juntar[0]
        vistos = {i["id"] for i in alvo["itens"]}
        for f in juntar[1:] + [g]:
            for i in f["itens"]:
                if i["id"] not in vistos:
                    alvo["itens"].append(i)
                    vistos.add(i["id"])
            alvo["linhas"] = sorted(set(alvo["linhas"]) | set(f["linhas"]), key=_ordem_linha)
            if f is not g:
                fundidos.remove(f)
    grupos = fundidos

    # trilhos sem linha: junta ao grupo do mesmo dia com título parecido; senão, grupo próprio
    for it in (i for i in itens if i["dominio"] == "trilhos" and not i["linhas"]):
        melhor, nota = None, 0.0
        for g in grupos:
            if g["dominio"] != "trilhos" or g["data"] != it["data_evento"]:
                continue
            s = max(similaridade(m["_tok"], it["_tok"]) for m in g["itens"])
            if s > nota:
                melhor, nota = g, s
        if melhor is not None and nota >= 0.3:
            melhor["itens"].append(it)
        else:
            grupos.append(_novo_grupo(it, "trilhos", []))

    # chuva: mesmo dia e título parecido
    for it in (i for i in itens if i["dominio"] == "chuva"):
        alvo = next((g for g in grupos if g["dominio"] == "chuva" and g["data"] == it["data_evento"]
                     and any(similaridade(m["_tok"], it["_tok"]) >= 0.25 for m in g["itens"])), None)
        if alvo:
            alvo["itens"].append(it)
        else:
            grupos.append(_novo_grupo(it, "chuva", []))

    for g in grupos:
        g["itens"].sort(key=lambda i: i["publicado"])
        g["inicio"] = g["itens"][0]["publicado"]
        # notícia do dia seguinte sobre o fato da véspera: só a data do fato é conhecida
        g["hora_conhecida"] = g["data"] == g["inicio"].date()
        g["momento"] = g["inicio"] if g["hora_conhecida"] else datetime.combine(g["data"], datetime.min.time())
        g["veiculos"] = sorted({i["veiculo"] for i in g["itens"]})
        g["id"] = "nt-" + hashlib.sha1(
            f"{g['dominio']}|{','.join(g['linhas'])}|{g['itens'][0]['id']}".encode()).hexdigest()[:12]
        g["evento"] = None
        g["confirmada"] = len(g["veiculos"]) >= 2
        for i in g["itens"]:
            i.pop("_tok", None)
    return grupos


# --- 3. confirmação ----------------------------------------------------------------------

def _distancia(g: dict, e: dict) -> timedelta | None:
    """Distância entre o grupo e o episódio, ou None se não casam (mesma linha já checada)."""
    t = g["inicio"]
    if e["hora_conhecida"]:
        a, b = _intervalo(e)
        if a - JANELA_PROXIMIDADE <= t <= b + JANELA_PROXIMIDADE:
            return timedelta(0) if a <= t <= b else min(abs(t - a), abs(t - b))
        if g["data"] == a.date() and t >= a:
            return t - b if t > b else timedelta(0)
        return None
    return abs(t - e["inicio"]) if g["data"] == e["inicio"].date() else None


def vincular(grupos: list[dict], eventos: list[dict], cge_dias: set[date] | None = None) -> None:
    """Liga grupos de trilhos a episódios oficiais e marca "confirmada" (altera no lugar)."""
    cge_dias = cge_dias or set()
    for g in grupos:
        if g["dominio"] == "chuva":
            g["confirmada"] = len(g["veiculos"]) >= 2 or g["data"] in cge_dias
            continue
        if not g["linhas"]:
            continue
        melhor, dist = None, None
        for e in eventos:
            if not set(e["linhas"]) & set(g["linhas"]):
                continue
            d = _distancia(g, e)
            if d is not None and (dist is None or d < dist):
                melhor, dist = e, d
        if melhor is not None:
            g["evento"] = melhor["id"]
            g["confirmada"] = True
            melhor["noticias"].append(g["id"])
            melhor["fontes"].extend(_fontes_noticia(g))


def _fontes_noticia(g: dict) -> list[dict]:
    return [{"veiculo": i["veiculo"], "url": i.get("url") or i.get("url_google"), "publicado": i["publicado"]}
            for i in g["itens"]]


# --- 4. contador -------------------------------------------------------------------------

# Só falha do sistema conta como falha. Pessoa na via e atropelamento aparecem na lista da
# semana, mas não entram na contagem de falhas do cartaz nem na de cada dia.
TIPOS_FALHA = {"falha", "paralisacao", "descarrilamento"}


def eventos_contados(oficiais: list[dict], grupos: list[dict]) -> list[dict]:
    """Episódios oficiais + grupos de trilhos confirmados e soltos, com momento e linhas."""
    out = []
    for e in oficiais:
        if e["dominio"] != "trilhos" or e.get("tipo", "falha") not in TIPOS_FALHA:
            continue
        f = e["fontes"][0]
        out.append({"momento": e["inicio"], "hora_conhecida": e["hora_conhecida"], "linhas": e["linhas"],
                    "titulo": e["titulo"], "fonte": f["veiculo"], "url": f["url"], "origem": "status"})
    for g in grupos:
        # sem linha citada não há como saber se é outro fato ou o mesmo já contado: lista, não conta
        if g["dominio"] == "trilhos" and g["confirmada"] and g["evento"] is None and g["linhas"] \
                and _tipo_grupo(g) in TIPOS_FALHA:
            i = g["itens"][0]
            out.append({"momento": g["momento"], "hora_conhecida": g["hora_conhecida"], "linhas": g["linhas"],
                        "titulo": i["titulo"], "fonte": i["veiculo"], "url": i.get("url") or i.get("url_google"),
                        "origem": "noticia"})
    return out


def contador(eventos: list[dict], hoje: date) -> dict:
    desde = hoje - timedelta(days=config.PLANTAO_JANELA_DIAS - 1)
    ultimo = max(eventos, key=lambda e: e["momento"], default=None)
    na_janela = [e for e in eventos if desde <= e["momento"].date() <= hoje]
    por_linha = {l: 0 for l in config.LINHAS}
    for e in na_janela:
        for l in e["linhas"]:
            if l in por_linha:
                por_linha[l] += 1
    ultima = None
    if ultimo is not None:
        m = ultimo["momento"]
        ultima = {"momento": horario.iso(m if ultimo["hora_conhecida"] else m.date()),
                  "linhas": ultimo["linhas"], "titulo": ultimo["titulo"], "fonte": ultimo["fonte"],
                  "url": ultimo["url"], "origem": ultimo["origem"]}
    return {
        "dias_desde_a_ultima": (hoje - ultimo["momento"].date()).days if ultimo else None,
        "ultima": ultima,
        "falhas_hoje": sum(1 for e in na_janela if e["momento"].date() == hoje),
        "falhas_7d": len(na_janela),
        "por_linha_7d": [{"linha": l, "falhas": n} for l, n in por_linha.items()],
    }


# --- 5. saída ----------------------------------------------------------------------------

def _fontes_json(fontes: list[dict]) -> list[dict]:
    vistos, out = set(), []
    for f in fontes:
        chave = (f["veiculo"], f["url"])
        if chave in vistos:
            continue
        vistos.add(chave)
        out.append({"veiculo": f["veiculo"], "url": f["url"], "publicado": horario.iso(f["publicado"])})
    return out


def _tipo_grupo(g: dict) -> str:
    tipos = [i.get("tipo") or ("falha" if g["dominio"] == "trilhos" else "outro") for i in g["itens"]]
    return max(tipos, key=lambda t: _ORDEM_TIPO.get(t, 0))


def ocorrencias(oficiais: list[dict], grupos: list[dict], cge: list[dict], hoje: date) -> list[dict]:
    desde = hoje - timedelta(days=config.PLANTAO_JANELA_DIAS - 1)
    trilhos, chuva = [], []
    for e in oficiais:
        if not (desde <= e["inicio"].date() <= hoje):
            continue
        trilhos.append((e["inicio"], {
            "id": e["id"], "momento": horario.iso(e["inicio"] if e["hora_conhecida"] else e["inicio"].date()),
            "dominio": "trilhos", "linhas": e["linhas"], "operador": e["operador"], "titulo": e["titulo"],
            "tipo": e["tipo"], "confirmada": True, "origem": "status", "fontes": _fontes_json(e["fontes"]),
            "conta": e["dominio"] == "trilhos" and e.get("tipo", "falha") in TIPOS_FALHA}))
    for g in grupos:
        if g["evento"] is not None or not (desde <= g["momento"].date() <= hoje):
            continue
        i0 = g["itens"][0]
        momento = horario.iso(g["momento"] if g["hora_conhecida"] else g["data"])
        item = {"id": g["id"], "momento": momento, "dominio": g["dominio"], "linhas": g["linhas"],
                "operador": i0.get("operador") if g["dominio"] == "trilhos" else None,
                "titulo": i0["titulo"], "tipo": _tipo_grupo(g), "confirmada": bool(g["confirmada"]),
                "origem": "noticia", "fontes": _fontes_json(_fontes_noticia(g)),
                "conta": bool(g["dominio"] == "trilhos" and g["confirmada"] and g["linhas"]
                              and _tipo_grupo(g) in TIPOS_FALHA)}
        if g["dominio"] == "trilhos":
            if g["linhas"]:
                item["operador"] = nt.extrair_operador("", g["linhas"])
            trilhos.append((g["momento"], item))
        else:
            chuva.append((g["momento"], item))
    por_dia: dict[date, list[dict]] = {}
    for p in cge:
        por_dia.setdefault(p["data"], []).append(p)
    for dia, pts in por_dia.items():
        if not (desde <= dia <= hoje):
            continue
        inicio = min(p["inicio"] for p in pts)
        intr = sum(1 for p in pts if not p["transitavel"])
        titulo = (f"CGE registra {len(pts)} ponto{'s' if len(pts) > 1 else ''} de alagamento na cidade de "
                  f"São Paulo em {dia:%d/%m}" + (f" ({intr} intransitáve{'is' if intr > 1 else 'l'})" if intr else ""))
        url = f"{sl.CGE['url']}?dataBusca={dia:%d/%m/%Y}&enviaBusca=Buscar"
        chuva.append((inicio, {
            "id": f"cge-{dia:%Y%m%d}", "momento": horario.iso(inicio), "dominio": "chuva", "linhas": [],
            "operador": None, "titulo": titulo, "tipo": "alagamento", "confirmada": True, "origem": "status",
            "fontes": [{"veiculo": "CGE, Prefeitura de São Paulo", "url": url, "publicado": horario.iso(inicio)}]}))
    trilhos.sort(key=lambda x: x[0], reverse=True)
    chuva.sort(key=lambda x: x[0], reverse=True)
    escolhidos = trilhos[: config.PLANTAO_MAX_OCORRENCIAS]
    escolhidos += chuva[: config.PLANTAO_MAX_OCORRENCIAS - len(escolhidos)]
    escolhidos.sort(key=lambda x: x[0], reverse=True)
    return [o for _, o in escolhidos]


def status_atual(leituras: pd.DataFrame, nomes_url: dict[str, str] | None = None) -> list[dict]:
    """Uma linha por linha de trilhos: a leitura mais recente da fonte preferida."""
    if leituras is None or leituras.empty:
        return []
    ag = leituras[leituras.origem == "agora"].sort_values("lido_em")
    ultimas = ag.groupby(["linha", "fonte"]).tail(1).set_index(["linha", "fonte"])
    out = []
    for linha in sorted(config.LINHAS, key=_ordem_linha):
        cands = [(f, ultimas.loc[(linha, f)]) for f in sl.PRIORIDADE.get(linha, []) if (linha, f) in ultimas.index]
        if not cands:
            continue
        mais_recente = max(r.lido_em for _, r in cands)
        fonte, r = next((f, r) for f, r in cands if r.lido_em >= mais_recente - timedelta(minutes=15))
        msg = r.mensagem if isinstance(r.mensagem, str) and r.mensagem else None
        out.append({"linha": linha, "nome": config.LINHAS[linha][0], "operador": config.LINHAS[linha][1],
                    "situacao": r.situacao, "normal": bool(r.normal), "mensagem": msg,
                    "lido_em": horario.iso(pd.Timestamp(r.lido_em).to_pydatetime()), "fonte_url": r.fonte_url})
    return out
