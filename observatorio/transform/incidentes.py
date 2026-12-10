"""De um log de mudanças de status a uma tabela de incidentes.

Entrada: qualquer log com [linha, momento, situacao, descricao, fonte_url]
(histórico do operador, Direto dos Trens, coletor do Metrô).

Regras, nesta ordem:
1. Cada mensagem é classificada pelo TEXTO da descrição, não só pelo título.
   "Maiores intervalos" pode ser obra programada ou descarrilamento; só o texto diz.
2. Mensagens planejadas (manutenção programada, eventos, horário especial) não são falha.
3. Mensagens de falha seguidas na mesma linha formam UM episódio, que termina na
   próxima "Operação Normal" ou "Operação Encerrada". Atualizações do mesmo problema
   não viram incidentes novos.
4. Duração = do início do episódio até a volta ao normal, limitada a 12 h
   (um episódio sem mensagem de volta não pode inflar a soma).
"""

from __future__ import annotations

import re

import pandas as pd

MAX_DURACAO_MIN = 12 * 60
MESCLAR_MIN = 30  # mesma falha de volta em até 30 min depois do "normal" = mesmo episódio

# (rótulo, padrão). A primeira regra que casa vence.
PLANEJADO = re.compile(
    r"manuten[cç][aã]o programada|atividade de manuten|atividade programada|\bobras?\b|"
    r"programad[ao]|the town|lollapalooza|\bshows?\b|\beventos?\b|r[eé]veillon|carnaval|"
    r"operam 24|abertas 24|feriado|horário especial|opera[cç][aã]o transit[oó]ria|testes?\b",
    re.I,
)
CAUSAS: list[tuple[str, re.Pattern]] = [
    ("descarrilamento", re.compile(r"descarril", re.I)),
    ("incendio", re.compile(r"inc[eê]ndio|fuma[cç]a|fogo", re.I)),
    ("energia", re.compile(r"energia|rede a[eé]rea|el[eé]tric|curto|subesta", re.I)),
    ("sinalizacao", re.compile(r"sinaliza|cbtc|chave de via|aparelho de mudan", re.I)),
    ("manutencao_corretiva", re.compile(r"manuten[cç][aã]o corretiva|reparo emergencial", re.I)),
    ("trem", re.compile(r"avaria|falha (?:em|no|de) trem|trem com (?:falha|problema)|falha mec[aâ]nica|"
                        r"porta|composi[cç][aã]o", re.I)),
    ("clima", re.compile(r"chuva|vento|[aá]rvore|alagamento|clim[aá]tic|tempestade|raio", re.I)),
    ("pessoa_na_via", re.compile(r"pessoa (?:na|nas) via|acidente pessoal|atropel|usu[aá]rio na via|"
                                 r"objeto na via|invas[aã]o", re.I)),
    ("externo", re.compile(r"interfer[eê]ncia externa|manifesta|vandal|furto|roubo de cabo|"
                           r"colis[aã]o de ve[ií]culo|ve[ií]culo rodovi", re.I)),
    ("greve", re.compile(r"greve|paralisa[cç][aã]o dos (?:funcion|ferrovi|metrovi)", re.I)),
]
GRAVIDADE: list[tuple[str, re.Pattern]] = [
    ("interrupcao", re.compile(r"paralisad|interrompid|sem circula|suspens", re.I)),
    ("lentidao", re.compile(r"velocidade reduzida|lentid", re.I)),
    ("intervalos", re.compile(r"maiores intervalos|intervalos? maiores|intervalo", re.I)),
]
NORMAL = re.compile(r"^(opera[cç][aã]o|situa[cç][aã]o)\s+normal|normalizad|^normal$", re.I)
ENCERRADA = re.compile(r"encerrad|fechad", re.I)
FALHA_TITULO = re.compile(r"parcial|paralisad|velocidade reduzida|impacto|maiores ?intervalos|"
                          r"diferenciad|interrompid", re.I)


def classificar(situacao: str, descricao: str) -> dict:
    texto = f"{situacao} {descricao}"
    if NORMAL.search(situacao or ""):
        tipo = "normal"
    elif ENCERRADA.search(situacao or ""):
        tipo = "encerrada"
    elif PLANEJADO.search(texto) and not re.search(r"falha|avaria|descarril|inc[eê]ndio", texto, re.I):
        tipo = "planejado"
    elif FALHA_TITULO.search(situacao or "") or any(p.search(descricao or "") for _, p in CAUSAS):
        tipo = "falha"
    else:
        tipo = "outro"
    causa = next((c for c, p in CAUSAS if p.search(texto)), "nao_informada") if tipo == "falha" else None
    grav = next((g for g, p in GRAVIDADE if p.search(texto)), "outra") if tipo == "falha" else None
    return {"tipo_msg": tipo, "causa": causa, "gravidade": grav}


_ORDEM_GRAVIDADE = {"interrupcao": 3, "lentidao": 2, "intervalos": 1, "outra": 0}


def episodios(log: pd.DataFrame, fonte: str) -> pd.DataFrame:
    """Agrupa mensagens de falha em episódios por linha."""
    if log.empty:
        return pd.DataFrame()
    log = log.sort_values(["linha", "momento"]).reset_index(drop=True)
    cls = pd.DataFrame([classificar(s, d) for s, d in zip(log.situacao, log.descricao)])
    log = pd.concat([log, cls], axis=1)

    out = []
    for linha, g in log.groupby("linha", sort=False):
        atual = None
        for r in g.itertuples(index=False):
            if r.tipo_msg == "falha":
                if atual is None:
                    ant = out[-1] if out and out[-1]["linha"] == linha else None
                    if (ant is not None and ant["fim"] is not None
                            and (r.momento - ant["fim"]).total_seconds() <= MESCLAR_MIN * 60
                            and (r.causa == "nao_informada" or r.causa in ant["causas"])):
                        # a mesma falha voltou logo depois do "normal": é o mesmo episódio
                        atual = out.pop()
                        atual["fim"] = None
                    else:
                        atual = {"linha": linha, "inicio": r.momento, "fim": None, "mensagens": 0,
                                 "causas": [], "gravidade": "outra", "descricoes": [], "fonte_url": r.fonte_url}
                atual["mensagens"] += 1
                if r.causa != "nao_informada" or not atual["causas"]:
                    atual["causas"].append(r.causa)
                if _ORDEM_GRAVIDADE[r.gravidade] > _ORDEM_GRAVIDADE[atual["gravidade"]]:
                    atual["gravidade"] = r.gravidade
                if r.descricao and r.descricao not in atual["descricoes"]:
                    atual["descricoes"].append(r.descricao)
            elif r.tipo_msg in ("normal", "encerrada", "planejado") and atual is not None:
                atual["fim"] = r.momento
                out.append(atual)
                atual = None
        if atual is not None:
            out.append(atual)

    ep = pd.DataFrame(out)
    if ep.empty:
        return ep
    dur = (ep["fim"] - ep["inicio"]).dt.total_seconds() / 60
    ep["duracao_min"] = dur.clip(upper=MAX_DURACAO_MIN).round(0)
    ep["duracao_censurada"] = ep["fim"].isna() | (dur > MAX_DURACAO_MIN)
    ep["causa"] = ep["causas"].map(lambda cs: next((c for c in cs if c != "nao_informada"), "nao_informada"))
    ep["descricao"] = ep["descricoes"].map(lambda ds: ds[0] if ds else "")
    ep["fonte"] = fonte
    ep["data"] = ep["inicio"].dt.date
    ep["hora_pico"] = ep["inicio"].dt.hour.isin([6, 7, 8, 17, 18, 19]) & (ep["inicio"].dt.day_of_week < 5)
    return ep.drop(columns=["causas", "descricoes"])
