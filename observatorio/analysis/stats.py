"""Estatística pequena e explicável. Nada aqui precisa de scipy.

Comparamos TAXAS (eventos por trimestre, por 30 dias cobertos), nunca totais de
períodos com tamanhos diferentes. A razão de taxas vem com intervalo de 95%
(aproximação log-normal de Poisson). Se o intervalo cruza 1, o texto do site
diz "sem diferença clara", mesmo que a gente quisesse dizer outra coisa.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

Z95 = 1.959964


@dataclass
class RateComparison:
    eventos_a: float
    exposicao_a: float
    eventos_b: float
    exposicao_b: float
    taxa_a: float
    taxa_b: float
    razao: float | None
    ic95: tuple[float, float] | None
    variacao_pct: float | None
    veredito: str  # "aumento", "queda", "sem_diferenca_clara", "dados_insuficientes"

    def dict(self) -> dict:
        d = asdict(self)
        d["ic95"] = list(self.ic95) if self.ic95 else None
        return d


def compare_rates(eventos_a: float, exposicao_a: float, eventos_b: float, exposicao_b: float) -> RateComparison:
    """A = período avaliado (mandato), B = linha de base."""
    taxa_a = eventos_a / exposicao_a if exposicao_a else float("nan")
    taxa_b = eventos_b / exposicao_b if exposicao_b else float("nan")
    if eventos_a < 1 or eventos_b < 1 or not exposicao_a or not exposicao_b:
        return RateComparison(eventos_a, exposicao_a, eventos_b, exposicao_b, taxa_a, taxa_b,
                              None, None, None, "dados_insuficientes")
    rr = taxa_a / taxa_b
    se = math.sqrt(1 / eventos_a + 1 / eventos_b)
    lo, hi = math.exp(math.log(rr) - Z95 * se), math.exp(math.log(rr) + Z95 * se)
    if lo > 1:
        v = "aumento"
    elif hi < 1:
        v = "queda"
    else:
        v = "sem_diferenca_clara"
    return RateComparison(eventos_a, exposicao_a, eventos_b, exposicao_b, round(taxa_a, 4), round(taxa_b, 4),
                          round(rr, 4), (round(lo, 4), round(hi, 4)), round((rr - 1) * 100, 1), v)


def pct_change(novo: float, antigo: float) -> float | None:
    if not antigo:
        return None
    return round((novo - antigo) / antigo * 100, 1)


def horas_por_evento(eventos: float, dias: float) -> float | None:
    if not eventos:
        return None
    return round(dias * 24 / eventos, 1)
