"""Testes das regras que mudam números no site."""

from __future__ import annotations

from datetime import datetime

import pandas as pd

from observatorio.analysis import fmt
from observatorio.analysis.stats import compare_rates
from observatorio.sources import ssp_trimestral
from observatorio.transform.incidentes import classificar, episodios

LINHA_SSP = """<table><tr><td>III</td><td>Pessoas mortas em confronto com a polícia militar em serviço (8)</td>
<td>77</td><td>17</td><td>84</td><td>12</td><td>9</td><td>2</td><td>6</td><td>5</td><td>30</td><td>7</td><td>2</td>
<td>8</td><td>3</td><td>178</td></tr></table>"""


def test_ssp_parser_le_linha_de_letalidade():
    df = ssp_trimestral.parse_file(LINHA_SSP.encode("cp1252"), 2024, 1)
    v = df.set_index("regiao").valor
    assert v["estado"] == 178
    assert v["deinter_6"] == 30
    assert v["capital"] + v["grande_sp"] + v["interior"] == v["estado"]


def test_ssp_numero_com_ponto_de_milhar():
    assert ssp_trimestral._num("1.478") == 1478
    assert ssp_trimestral._num("-") is None


def test_manutencao_programada_nao_e_falha():
    c = classificar("MaioresIntervalos", "Devido à manutenção programada, os trens circulam com maiores intervalos.")
    assert c["tipo_msg"] == "planejado"


def test_descarrilamento_com_maiores_intervalos_e_falha():
    c = classificar("MaioresIntervalos", "Devido ao descarrilamento de um trem, a circulação ocorre com maiores intervalos.")
    assert c["tipo_msg"] == "falha" and c["causa"] == "descarrilamento"


def test_manobra_nao_casa_com_obra():
    c = classificar("Operação Parcial", "Falha durante manobra de trem, circulação interrompida.")
    assert c["tipo_msg"] == "falha" and c["gravidade"] == "interrupcao"


def test_atualizacoes_seguidas_viram_um_episodio():
    t = lambda h, m: datetime(2026, 1, 5, h, m)
    log = pd.DataFrame([
        {"linha": "9", "momento": t(7, 0), "situacao": "Velocidade Reduzida", "descricao": "Falha de sinalização", "fonte_url": "x"},
        {"linha": "9", "momento": t(7, 20), "situacao": "Velocidade Reduzida", "descricao": "Falha de sinalização, PAESE", "fonte_url": "x"},
        {"linha": "9", "momento": t(8, 0), "situacao": "Operação Normal", "descricao": "", "fonte_url": "x"},
        {"linha": "9", "momento": t(18, 0), "situacao": "Operação Parcial", "descricao": "Avaria de trem, circulação interrompida", "fonte_url": "x"},
    ])
    ep = episodios(log, "teste")
    assert len(ep) == 2
    primeiro = ep.sort_values("inicio").iloc[0]
    assert primeiro.duracao_min == 60 and primeiro.causa == "sinalizacao" and primeiro.hora_pico
    assert bool(ep.sort_values("inicio").iloc[1].duracao_censurada)  # sem volta ao normal


def test_razao_de_taxas_diz_sem_diferenca_quando_ic_cruza_1():
    c = compare_rates(10, 10, 11, 10)
    assert c.veredito == "sem_diferenca_clara"
    c = compare_rates(800, 4, 400, 4)
    assert c.veredito == "aumento" and c.ic95[0] > 1


def test_formatacao_pt_br():
    assert fmt.n(1234.5, 1) == "1.234,5"
    assert fmt.pct(98.3, sinal=True) == "+98%"
    assert fmt.horas(10.5) == "10,5 horas"


def test_mesma_falha_de_volta_em_30_min_e_o_mesmo_episodio():
    t = lambda h, m: datetime(2026, 12, 7, h, m)
    log = pd.DataFrame([
        {"linha": "9", "momento": t(7, 40), "situacao": "MaioresIntervalos", "descricao": "Devido a uma falha no trem na estação Ceasa", "fonte_url": "x"},
        {"linha": "9", "momento": t(8, 5), "situacao": "Operação Normal", "descricao": "", "fonte_url": "x"},
        {"linha": "9", "momento": t(8, 20), "situacao": "MaioresIntervalos", "descricao": "Devido a uma falha no trem na estação Ceasa", "fonte_url": "x"},
        {"linha": "9", "momento": t(8, 30), "situacao": "Operação Normal", "descricao": "", "fonte_url": "x"},
        {"linha": "9", "momento": t(9, 30), "situacao": "MaioresIntervalos", "descricao": "Devido a uma falha no trem na estação Ceasa", "fonte_url": "x"},
        {"linha": "9", "momento": t(9, 40), "situacao": "Operação Normal", "descricao": "", "fonte_url": "x"},
    ])
    ep = episodios(log, "teste").sort_values("inicio")
    assert len(ep) == 2  # 7h40 e 8h20 juntos; 9h30 veio uma hora depois
    assert ep.iloc[0].duracao_min == 50
