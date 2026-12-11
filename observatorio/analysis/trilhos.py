"""Capítulo "Trilhos": falhas nas linhas, contadas por dia COBERTO por dado.

Três camadas, da mais forte para a mais fraca:
1. Histórico de status do próprio operador (Linhas 8 e 9, desde maio de 2025,
   reconstruído com cópias do Internet Archive). Conta tudo, mas só nas janelas cobertas.
2. Direto dos Trens (todas as linhas, desde 2019) quando houver token. Única com linha de base.
3. Incidentes notáveis curados (com fontes de imprensa e órgãos oficiais), de 2019 em diante.
   Mede o que virou notícia, não tudo o que aconteceu; o esforço de busca por ano é declarado.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pandas as pd

from .. import config, storage
from ..transform import incidentes
from . import fmt
from .stats import compare_rates

NOMES_LINHAS = {
    "1": "Azul", "2": "Verde", "3": "Vermelha", "4": "Amarela", "5": "Lilás", "7": "Rubi",
    "8": "Diamante", "9": "Esmeralda", "10": "Turquesa", "11": "Coral", "12": "Safira",
    "13": "Jade", "15": "Prata", "17": "Ouro",
}
ROTULO_CAUSA = {
    "descarrilamento": "Descarrilamento", "incendio": "Incêndio", "energia": "Energia / rede aérea",
    "sinalizacao": "Sinalização", "manutencao_corretiva": "Manutenção corretiva",
    "trem": "Trem avariado", "clima": "Chuva, vento, árvore", "pessoa_na_via": "Pessoa na via",
    "externo": "Interferência externa", "greve": "Greve", "nao_informada": "Não informada",
}


def _dias_cobertos(cob: pd.DataFrame) -> dict[str, set[date]]:
    """União das janelas de cada cópia, por linha, em dias de calendário."""
    out: dict[str, set[date]] = {}
    for r in cob.itertuples():
        ini, fim = pd.Timestamp(r.inicio).date(), pd.Timestamp(r.fim).date()
        dias = out.setdefault(r.linha, set())
        d = ini
        while d <= fim:
            dias.add(d)
            d += timedelta(days=1)
    return out


def _camada_operador() -> dict | None:
    if not storage.table_exists("silver", "operador_status_log"):
        return None
    log = storage.read("SELECT * FROM silver.operador_status_log")
    cob = storage.read("SELECT * FROM silver.operador_status_cobertura")
    ep = incidentes.episodios(log, "operador_log")
    if ep.empty:
        return None
    storage.write(ep, "gold", "episodios_operador")
    # pessoa na via não é falha do sistema: fica fora da contagem, como no cartaz dos 7 dias
    ep = ep[ep.causa != "pessoa_na_via"].reset_index(drop=True)
    dias = _dias_cobertos(cob)

    linhas = []
    for linha, g in ep.groupby("linha"):
        n_dias = len(dias.get(linha, ()))
        linhas.append({
            "linha": linha, "nome": NOMES_LINHAS.get(linha, ""), "episodios": int(len(g)),
            "dias_cobertos": n_dias,
            "por_30_dias": round(len(g) / n_dias * 30, 1) if n_dias else None,
            "horas_afetadas": round(g.duracao_min.sum() / 60, 1),
            "interrupcoes": int((g.gravidade == "interrupcao").sum()),
            "na_hora_de_pico": int(g.hora_pico.sum()),
        })

    # Série mensal normalizada: episódios por 30 dias cobertos, por linha.
    mensal = []
    for linha, ds in dias.items():
        cob_mes = pd.Series(1, index=pd.to_datetime(sorted(ds))).resample("MS").sum()
        eps = ep[ep.linha == linha].set_index(pd.to_datetime(ep[ep.linha == linha].inicio)).resample("MS").size()
        for mes, n_d in cob_mes.items():
            n_e = int(eps.get(mes, 0))
            mensal.append({"linha": linha, "mes": mes.strftime("%Y-%m"), "dias_cobertos": int(n_d),
                           "episodios": n_e, "por_30_dias": round(n_e / n_d * 30, 1) if n_d >= 7 else None})

    total_dias = len(set().union(*dias.values()))
    causas = (ep.causa.value_counts().rename_axis("causa").reset_index(name="episodios"))
    ultimo = ep.inicio.max()
    hoje = datetime.now()
    dias_desde = (hoje.date() - ultimo.date()).days
    cobertura_ate = max(pd.Timestamp(x).date() for x in cob.fim)
    dur_med = float(ep.duracao_min.median())
    n_ep = len(ep)
    pico = int(ep.hora_pico.sum())

    # Recorde de dias seguidos sem falha nas duas linhas, só entre falhas cujo
    # intervalo inteiro tem registro (um buraco no arquivo não vira "recorde").
    ambos = set.intersection(*dias.values()) if dias else set()
    datas = sorted(set(ep.data))
    recorde = {"dias": 0, "de": None, "ate": None}
    for d1, d2 in zip(datas, datas[1:]):
        meio = [d1 + timedelta(days=k) for k in range(1, (d2 - d1).days)]
        if all(d in ambos for d in meio) and len(meio) > recorde["dias"]:
            recorde = {"dias": len(meio), "de": str(d1), "ate": str(d2)}

    return {
        "maior_intervalo_entre_registros": recorde,
        "fonte": "Histórico de status publicado pela ViaMobilidade (Motiva) + cópias do Internet Archive",
        "linhas_cobertas": sorted(dias),
        "periodo": [str(min(min(d) for d in dias.values())), str(cobertura_ate)],
        "dias_cobertos": total_dias,
        "episodios": n_ep,
        # dias-linha por episódio: "uma falha a cada X dias, em cada linha"
        "a_cada_dias": round(sum(len(d) for d in dias.values()) / n_ep, 1) if n_ep else None,
        "dias_desde_a_ultima_registrada": dias_desde if cobertura_ate >= (hoje.date() - timedelta(days=2)) else None,
        "ultima_falha": {"momento": ultimo.isoformat(), "linha": ep.loc[ep.inicio.idxmax(), "linha"],
                         "descricao": ep.loc[ep.inicio.idxmax(), "descricao"]},
        "duracao_mediana_min": dur_med,
        "horas_afetadas": round(ep.duracao_min.sum() / 60, 1),
        "pct_hora_pico": round(pico / n_ep * 100, 1),
        "por_linha": linhas,
        "mensal": mensal,
        "causas": [{"causa": r.causa, "rotulo": ROTULO_CAUSA.get(r.causa, r.causa), "episodios": int(r.episodios)}
                   for r in causas.itertuples()],
        "episodios_lista": [
            {"linha": r.linha, "inicio": r.inicio.isoformat(), "duracao_min": None if pd.isna(r.duracao_min) else float(r.duracao_min),
             "gravidade": r.gravidade, "causa": r.causa, "hora_pico": bool(r.hora_pico),
             "descricao": r.descricao, "fonte_url": r.fonte_url}
            for r in ep.sort_values("inicio", ascending=False).itertuples()
        ],
    }


def _camada_ddt() -> dict | None:
    """Direto dos Trens: comparação mandato x 2019–2022 por linha (exige token)."""
    if not storage.table_exists("silver", "ddt_status_log"):
        return None
    log = storage.read("SELECT * FROM silver.ddt_status_log")
    ep = incidentes.episodios(log, "direto_dos_trens")
    if ep.empty:
        return None
    storage.write(ep, "gold", "episodios_ddt")
    ini = log.groupby("linha").momento.min()
    out = []
    for linha, g in ep.groupby("linha"):
        ini_linha = max(pd.Timestamp(ini[linha]).date(), config.BASELINE_INICIO)
        dias_base = (config.BASELINE_FIM - ini_linha).days + 1
        dias_mand = (date.today() - config.MANDATO_INICIO).days
        if dias_base < 365:
            continue
        a = int((g.data >= config.MANDATO_INICIO).sum())
        b = int(((g.data >= ini_linha) & (g.data <= config.BASELINE_FIM)).sum())
        c = compare_rates(a, dias_mand / 30, b, dias_base / 30)
        out.append({"linha": linha, "nome": NOMES_LINHAS.get(linha, ""), **c.dict()})
    return {"fonte": "API Direto dos Trens", "por_linha": out}


def _camada_curada() -> dict:
    arq = config.CURATED / "incidentes_notaveis.json"
    if not arq.exists():
        return {"itens": [], "por_ano": []}
    from ..sources.curated import load
    itens = load("incidentes_notaveis", registrar=False)
    df = pd.DataFrame(itens)
    por_ano = []
    if not df.empty:
        df["ano"] = pd.to_datetime(df["data"]).dt.year
        for (ano, dom), g in df.groupby(["ano", "dominio"]):
            por_ano.append({"ano": int(ano), "dominio": dom, "itens": int(len(g)),
                            "mortos": int(g.mortos.fillna(0).sum()), "feridos": int(g.feridos.fillna(0).sum())})
    estat = []
    if (config.CURATED / "estatisticas_trilhos.json").exists():
        from ..sources.curated import load as _l
        estat = _l("estatisticas_trilhos", registrar=False)
    return {"itens": sorted(itens, key=lambda x: x["data"], reverse=True), "por_ano": por_ano,
            "estatisticas": estat, "cptm_oficial": _cptm_oficial(estat), "artesp_iqs": _artesp_iqs(estat)}


def _cptm_oficial(estat: list[dict]) -> dict | None:
    """Série oficial da CPTM: vezes por ano em que a circulação parou totalmente em algum trecho."""
    por_id = {e["id"]: e for e in estat}
    anos = []
    for e in estat:
        if not e["id"].startswith("cptm-ocorrencias-notaveis-total-"):
            continue
        ano = int(e["periodo_inicio"][:4])
        interna = por_id.get(f"cptm-ocorrencias-notaveis-internas-{ano}")
        linhas = e["linhas"] if isinstance(e["linhas"], list) else [e["linhas"]]
        nota = e.get("nota") or ""
        # Troca de operador no meio do ano, como registrada na nota da linha curada.
        obs = ("As linhas 11, 12 e 13 passaram à Trivia Trens a partir de julho." if "Trivia" in nota
               else "A Linha 7 passou à TIC Trens no fim do ano." if "TIC Trens" in nota else None)
        anos.append({"ano": ano, "total": int(e["valor"]), "internas": int(interna["valor"]) if interna else None, "obs": obs,
                     "linhas": linhas, "completo": e["periodo_fim"].endswith("-12-31"),
                     "ate": e["periodo_fim"], "fonte_url": e["fonte_url"]})
    if not anos:
        return None
    anos.sort(key=lambda a: a["ano"])

    # Comparação justa: mesmo conjunto de linhas, anos completos, mandato x antes do mandato.
    texto, comparacao = [], None
    mand = [a for a in anos if a["ano"] >= 2023 and a["completo"]]
    if mand:
        mesmas = set(mand[0]["linhas"])
        mand = [a for a in mand if set(a["linhas"]) == mesmas]
        base = [a for a in anos if a["ano"] < 2023 and a["completo"] and set(a["linhas"]) == mesmas]
        if mand and base:
            ev_a, ev_b = sum(a["total"] for a in mand), sum(a["total"] for a in base)
            c = compare_rates(ev_a, len(mand), ev_b, len(base))
            anos_a = ", ".join(str(a["ano"]) for a in mand)
            anos_b = ", ".join(str(a["ano"]) for a in base)
            ls = sorted(mesmas, key=int)
            linhas_txt = f"{', '.join(ls[:-1])} e {ls[-1]}" if len(ls) > 1 else ls[0]
            antes = (f"{fmt.n(ev_b)} paralisações em {base[0]['ano']}" if len(base) == 1
                     else f"em média {fmt.n(ev_b / len(base), 0)} paralisações por ano de {base[0]['ano']} a {base[-1]['ano']}")
            mandato = (f"no mandato, {fmt.n(ev_a)} em {mand[0]['ano']}" if len(mand) == 1
                       else f"em média, {fmt.n(ev_a / len(mand), 0)} por ano de {mand[0]['ano']} a {mand[-1]['ano']}")
            n_linhas = len(mesmas)
            texto.append(f"Nas mesmas {fmt.n(n_linhas)} linhas ({linhas_txt}), foram {antes} e, {mandato}.")
            texto.append({
                "aumento": "A alta é grande demais para ser acaso.",
                "queda": "A queda é grande demais para ser acaso.",
            }.get(c.veredito, "A diferença é pequena demais para dizer que melhorou ou piorou."))
            comparacao = {"razao": c.razao, "ic95": c.ic95, "veredito": c.veredito}
    internas = [a for a in anos if a["internas"] is not None and a["completo"]]
    # só anos com as mesmas linhas do último: 2019 tinha 7 linhas, 2025 tem 5
    internas = [a for a in internas if internas and a["linhas"] == internas[-1]["linhas"]]
    if len(internas) >= 2:
        texto.append(f"Por falha da própria CPTM (sinalização, energia, trem, via), foram {internas[0]['internas']} "
                     f"em {internas[0]['ano']} e {internas[-1]['internas']} em {internas[-1]['ano']}. O resto vem de "
                     f"fora: chuva, vandalismo, raios, pessoas na via.")
    return {"anos": anos, "texto": texto, "comparacao": comparacao}


def _artesp_iqs(estat: list[dict]) -> dict | None:
    """Índice de qualidade contratual das linhas concedidas, publicado pela Artesp (1,00 = meta cumprida)."""
    itens = [e for e in estat if e["id"].startswith("artesp-iqs-")]
    if not itens:
        return None
    linhas = []
    for e in itens:
        ls = e["linhas"] if isinstance(e["linhas"], list) else [e["linhas"]]
        linhas.append({"linha": ls[0], "valor": e["valor"], "ano": int(e["periodo_inicio"][:4])})
    linhas.sort(key=lambda x: (-x["valor"], int(x["linha"])))
    nota = itens[0].get("nota") or ""
    melhora = "A Artesp registra que a Linha 8 melhorou no segundo semestre." if "melhorou" in nota else None
    return {"linhas": linhas, "fonte_url": itens[0]["fonte_url"], "melhora": melhora}


def build() -> dict:
    op = _camada_operador()
    ddt = _camada_ddt()
    cur = _camada_curada()

    if op:
        # Os avisos guardados não cobrem todos os dias: a conta é um piso, nunca uma frequência.
        ini = op["periodo"][0]
        manchete = (f"Linhas 8 e 9, concessão que Tarcísio mantém: pelo menos {fmt.n(op['episodios'])} falhas desde "
                    f"{ini[8:10]}/{ini[5:7]}/{ini[:4]}, segundo a própria ViaMobilidade.")
        sub = ""
    else:
        manchete, sub = "Linhas 8 e 9: histórico ainda não coletado.", ""

    return {
        "id": "trilhos",
        "titulo": "Trilhos",
        "manchete": manchete,
        "manchete_sub": sub,
        "operador": op,
        "direto_dos_trens": ddt,
        "pendente_ddt": ddt is None,
        "curados": cur,
        "notas": [
            "Falha: qualquer aviso da ViaMobilidade que não seja de operação normal, fim de operação, obra, evento programado ou pessoa na via.",
            "Avisos seguidos sobre o mesmo problema contam como uma falha só, mesmo que a linha normalize e o problema volte em até 30 minutos.",
            "A duração vai até o aviso de operação normal, com teto de 12 horas.",
            "Só entram na conta os dias com os avisos da ViaMobilidade disponíveis.",
        ],
    }
