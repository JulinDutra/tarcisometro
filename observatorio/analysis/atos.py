"""Capítulo "Canetadas": linha do tempo dos atos do governo, com fonte e contraponto."""

from __future__ import annotations

from collections import Counter

from ..sources.curated import load
from . import fmt

ROTULO_CATEGORIA = {
    "trilhos": "Trilhos", "agua": "Água e saneamento", "seguranca": "Segurança",
    "educacao": "Educação", "saude": "Saúde", "meio_ambiente": "Meio ambiente",
    "orcamento": "Orçamento", "transparencia": "Transparência", "moradia": "Moradia",
    "energia": "Energia", "outros": "Outros",
}
ROTULO_TIPO = {
    "privatizacao": "Privatização", "concessao": "Concessão", "veto": "Veto", "sancao": "Sanção",
    "decreto": "Decreto", "projeto_de_lei": "Projeto de lei", "emenda_constitucional": "Emenda constitucional",
    "operacao_policial": "Operação policial", "corte_orcamento": "Corte de orçamento",
    "reajuste_tarifa": "Reajuste de tarifa", "contrato": "Contrato", "politica_publica": "Política pública",
    "declaracao": "Declaração", "outro": "Outro",
}


def build() -> dict:
    atos = sorted(load("atos", registrar=False), key=lambda a: a["data"])
    for a in atos:
        a["categoria_rotulo"] = ROTULO_CATEGORIA.get(a["categoria"], a["categoria"].title())
        a["tipo_rotulo"] = ROTULO_TIPO.get(a["tipo"], a["tipo"].replace("_", " ").capitalize())
    por_cat = Counter(a["categoria"] for a in atos)
    por_tipo = Counter(a["tipo"] for a in atos)
    vendidos = [a for a in atos if a["tipo"] in ("privatizacao", "concessao")]
    contestados = [a for a in atos if "Justi" in a.get("status", "") or a.get("status") == "suspenso"]
    n = len(atos)
    manchete = f"Pelo menos {fmt.n(n)} canetadas e atos do governo Tarcísio e da sua base desde 2023." if n else ""
    sub = (f"{fmt.n(len(vendidos))} privatizações ou concessões. {fmt.n(len(contestados))} contestadas na Justiça ou suspensas."
           if n else "")
    return {
        "id": "atos",
        "titulo": "Canetadas",
        "manchete": manchete,
        "manchete_sub": sub,
        "por_categoria": [{"categoria": c, "rotulo": ROTULO_CATEGORIA.get(c, c), "atos": k}
                          for c, k in por_cat.most_common()],
        "por_tipo": [{"tipo": t, "rotulo": ROTULO_TIPO.get(t, t), "atos": k} for t, k in por_tipo.most_common()],
        "itens": atos,
        "notas": [],
    }
