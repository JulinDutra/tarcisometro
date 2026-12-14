"""Camada gold -> JSON estático para o site (web/public/data).

O site funciona só com estes arquivos: dá para hospedar em qualquer CDN estática,
o que torna o projeto barato e difícil de derrubar. A API serve os mesmos dados.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from . import config, storage
from .analysis import atos, placar, seguranca, trilhos
from .arquivos import ler_json, publicar_json
from .sources import curated


def _qualidade() -> dict:
    checks = storage.read(
        "SELECT source, check_name, ok, detail, checked_at FROM quality.checks ORDER BY source, ok, check_name")
    return {
        "gerado_em": datetime.now().isoformat(timespec="seconds"),
        "falhas": int((~checks.ok).sum()),
        "checagens": checks.assign(checked_at=checks.checked_at.astype(str)).to_dict(orient="records"),
    }


def _plantao_recente() -> dict | None:
    """Contador do plantão (todas as linhas de trem e metrô), se atualizado nas últimas 24 h."""
    try:
        d = ler_json(config.GOLD / "plantao.json")
        atualizado = datetime.fromisoformat(d["atualizado"])
        c = d["contador"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if datetime.now(atualizado.tzinfo) - atualizado > timedelta(hours=24) or c.get("falhas_7d") is None:
        return None
    return c


def run() -> dict:
    caps = {"seguranca": seguranca.build(), "trilhos": trilhos.build(), "atos": atos.build()}
    hoje = date.today()
    seg, tri = caps["seguranca"], caps["trilhos"]
    op = tri.get("operador") or {}
    plantao = _plantao_recente()
    # só o que foi registrado: dia sem registro não é dia sem falha (ROTINA_DE_PUBLICACAO.md)
    if plantao:
        falhas = {"id": "falhas_7d", "valor": plantao["falhas_7d"],
                  "rotulo": "falhas nos trens e no metrô da Grande SP em 7 dias, pelo menos",
                  "detalhe": (plantao.get("ultima") or {}).get("titulo", "")}
    else:
        falhas = {"id": "falhas_linhas_8_9", "valor": op.get("episodios"),
                  "rotulo": "falhas nas linhas 8 e 9 desde " + str((op.get("periodo") or [""])[0]),
                  "detalhe": (op.get("ultima_falha") or {}).get("descricao", "")}
    resumo = {
        "gerado_em": datetime.now().isoformat(timespec="seconds"),
        "governador": config.GOVERNADOR,
        "mandato_inicio": config.MANDATO_INICIO.isoformat(),
        "dias_de_mandato": (hoje - config.MANDATO_INICIO).days,
        "contadores": [
            falhas,
            {"id": "horas_por_morte", "valor": seg["kpis"]["horas_por_morte"],
             "rotulo": f"horas entre uma morte pela polícia e outra, em {seg['kpis']['ultimo_ano_completo']}",
             "detalhe": seg["manchete_sub"]},
            {"id": "mortos_mandato", "valor": seg["kpis"]["mortos_mandato"],
             "rotulo": f"pessoas mortas pela polícia no mandato (até {seg['kpis']['ultimo_trimestre']})",
             "detalhe": ""},
            {"id": "atos", "valor": len(caps["atos"]["itens"]),
             "rotulo": "canetadas de Tarcísio e da sua base", "detalhe": caps["atos"]["manchete_sub"]},
        ],
        "placar": placar.build(seg),
        "capitulos": [{"id": c["id"], "titulo": c["titulo"], "manchete": c["manchete"],
                       "manchete_sub": c.get("manchete_sub", "")} for c in caps.values()],
    }
    for nome, cap in caps.items():
        publicar_json(nome, cap)
    publicar_json("resumo", resumo)
    publicar_json("servicos", {"capitulos": curated.load("servicos", registrar=False)})
    publicar_json("pressao", {"setores": curated.load("canais", registrar=False),
                              "protestos": curated.load("protestos", registrar=False)})
    publicar_json("qualidade", _qualidade())
    return resumo
