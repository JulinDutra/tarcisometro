"""Placar do mandato: as contagens desde 1º jan. 2023. Sem rede, banco em memória."""

from __future__ import annotations

import json
from datetime import date, datetime

import duckdb
import pytest

from observatorio import config
from observatorio.analysis import placar
from observatorio.sources import infosiga
from observatorio.sources import plantao as orq


@pytest.fixture
def con():
    c = duckdb.connect()
    c.execute("CREATE SCHEMA silver")
    orq._criar_tabelas(c)
    yield c
    c.close()


def _lido(con, dia: str, lido_em: str, ok: bool = True) -> None:
    con.execute("INSERT INTO silver.plantao_coletas (lido_em, fonte, chave, ok) VALUES (?, 'cge', ?, ?)",
                [datetime.fromisoformat(lido_em), dia, ok])


def _ponto(con, dia: str, n: int = 1) -> None:
    for _ in range(n):
        con.execute("INSERT INTO silver.cge_alagamentos (data, local) VALUES (?, 'R X')", [date.fromisoformat(dia)])


# --- trânsito: Infosiga ---------------------------------------------------------------------

def test_infosiga_soma_municipios_e_separa_a_capital():
    raw = json.dumps({"dados": [[12_000_000, 900, "SAO PAULO"], [1_200_000, 50, "CAMPINAS"], [80_000, 0, "IGARATA"]]})
    assert infosiga.parse_obitos(raw.encode()) == {"obitos": 950, "obitos_capital": 900, "municipios": 3}


def _usa_banco(monkeypatch, con):
    monkeypatch.setattr(placar.storage, "read", lambda sql, params=None: con.execute(sql, params or []).df())
    monkeypatch.setattr(placar.storage, "table_exists",
                        lambda layer, t: orq._existe(con, t) if layer == "silver" else False)


def test_transito_soma_o_mandato_e_compara_o_ultimo_ano_completo_com_2019(monkeypatch, con):
    con.execute("CREATE TABLE silver.infosiga_obitos_anuais (ano INT, obitos INT, ate DATE, completo BOOLEAN)")
    for ano, n, ate, ok in [(2019, 5170, "2019-12-31", True), (2022, 5444, "2022-12-31", True),
                            (2023, 5475, "2023-12-31", True), (2024, 6167, "2024-12-31", True),
                            (2025, 6137, "2025-12-31", True), (2026, 4945, "2026-10-31", False)]:
        con.execute("INSERT INTO silver.infosiga_obitos_anuais VALUES (?, ?, ?, ?)", [ano, n, date.fromisoformat(ate), ok])
    _usa_banco(monkeypatch, con)
    t = placar._transito()
    assert t is not None
    assert t["total"] == 5475 + 6167 + 6137 + 4945
    assert t["ate"] == date(2026, 10, 31)
    assert (t["ultimo_ano"], t["ultimo_ano_obitos"]) == (2025, 6137)
    assert (t["ref_ano"], t["ref_obitos"]) == (2019, 5170)


# --- policiais mortos: SSP ------------------------------------------------------------------

def test_policiais_so_contam_trimestres_com_as_quatro_linhas(monkeypatch, con):
    con.execute("""CREATE TABLE silver.ssp_letalidade_trimestral
                   (ano INT, trimestre INT, regiao VARCHAR, indicador VARCHAR, valor DOUBLE)""")
    linhas = []
    for ano in range(2019, 2027):
        for tri in range(1, 5):
            if ano == 2026 and tri == 4:
                continue
            for ind in placar.POLICIAIS:
                if ano == 2026 and tri == 3 and ind == placar.POLICIAIS[-1]:
                    continue  # trimestre ainda sem a polícia civil de folga: fica de fora
                linhas.append((ano, tri, "estado", ind, 2.0 if ano < 2023 else 1.0))
            linhas.append((ano, tri, "capital", placar.POLICIAIS[0], 99.0))
            linhas.append((ano, tri, "estado", "mortes_por_pm_servico", 99.0))
    con.executemany("INSERT INTO silver.ssp_letalidade_trimestral VALUES (?, ?, ?, ?, ?)", linhas)
    _usa_banco(monkeypatch, con)
    p = placar._policiais({"url": "u", "nome": "SSP"})
    assert p["total"] == 3 * 16 + 2 * 4  # 2023 a 2025 inteiros, mais 1º e 2º trimestres de 2026
    assert p["ate"] == date(2026, 6, 30)
    assert (p["media_mandato"], p["anos_mandato"]) == (16.0, [2023, 2025])
    assert (p["media_base"], p["base"]) == (32.0, [2019, 2022])


# --- alagamentos: CGE -----------------------------------------------------------------------

def test_dias_antigos_do_cge_do_mais_recente_ao_mais_antigo(monkeypatch, con):
    monkeypatch.setattr(config, "BASELINE_INICIO", date(2026, 11, 20))
    monkeypatch.setattr(config, "PLANTAO_JANELA_DIAS", 7)
    _lido(con, "2026-12-01", "2026-12-02 10:00")   # lido depois de terminar: feito
    _lido(con, "2026-11-30", "2026-11-30 23:00")   # lido no próprio dia: ainda falta
    _lido(con, "2026-11-29", "2026-12-01 10:00", ok=False)
    hoje = date(2026, 12, 10)
    assert orq.dias_cge_historicos(con, hoje, 3) == [date(2026, 12, 2), date(2026, 11, 30), date(2026, 11, 29)]
    todos = orq.dias_cge_historicos(con, hoje, 100)
    assert todos[-1] == date(2026, 11, 20) and date(2026, 12, 1) not in todos and len(todos) == 12


def test_placar_de_alagamentos_so_sai_com_todos_os_dias_lidos(monkeypatch, con):
    monkeypatch.setattr(config, "MANDATO_INICIO", date(2026, 12, 1))
    hoje = date(2026, 12, 5)
    for d in ("2026-12-01", "2026-12-02", "2026-12-03"):
        _lido(con, d, "2026-12-05 08:00")
    _ponto(con, "2026-11-30")       # antes do início: fora
    _ponto(con, "2026-12-02", 3)
    _ponto(con, "2026-12-04")
    _ponto(con, "2026-12-05", 2)    # hoje
    a = orq.placar_alagamentos(con, hoje)
    assert a["completo"] is False and a["cobertura"] == 0.75 and "total" not in a

    _lido(con, "2026-12-04", "2026-12-05 08:00")
    a = orq.placar_alagamentos(con, hoje)
    assert a["completo"] is True
    assert (a["total"], a["dias"], a["hoje"], a["ate"]) == (6, 3, 2, "2026-12-05")
    assert a["pior"]["data"] == "2026-12-02" and a["pior"]["pontos"] == 3
    assert "dataBusca=02/12/2026" in a["pior"]["url"]


# --- acidentes nos trilhos ------------------------------------------------------------------

@pytest.mark.parametrize("item, cat", [
    ({"tipo": "descarrilamento"}, "descarrilamentos"),
    ({"tipo": "incendio", "feridos": 4}, "incendios"),
    ({"tipo": "colisao", "feridos": 2}, "colisoes"),
    ({"tipo": "falha", "feridos": 3}, "vitimas"),
    ({"tipo": "pessoa_na_via", "mortos": 1}, "vitimas"),
    ({"tipo": "falha", "feridos": None, "mortos": 0}, None),
])
def test_categoria_dos_acidentes(item, cat):
    assert orq._categoria(item) == cat


def _curado(data, tipo, linhas, **kw):
    return {"dominio": kw.pop("dominio", "trilhos"), "data": data, "tipo": tipo, "linhas": linhas,
            "titulo": f"{tipo} {data}", "fontes": [{"url": f"https://x/{data}", "veiculo": "G1"}], **kw}


def _noticia(con, dia, linhas, veiculo, publicado, tipo="descarrilamento", aceita=True):
    con.execute("""INSERT INTO silver.plantao_noticias (id, titulo, url, veiculo, publicado, data_evento, dominio,
                   linhas, tipo, aceita) VALUES (?, ?, ?, ?, ?, ?, 'trilhos', ?, ?, ?)""",
                [f"{dia}{linhas}{veiculo}{publicado}", f"Trem descarrila {dia}", f"https://{veiculo}/{dia}", veiculo,
                 datetime.fromisoformat(publicado), date.fromisoformat(dia), linhas, tipo, aceita])


def test_placar_dos_trilhos_junta_a_lista_e_o_plantao_sem_contar_duas_vezes(monkeypatch, con):
    curados = [
        _curado("2022-05-01", "descarrilamento", ["9"]),           # antes do mandato
        _curado("2024-03-01", "descarrilamento", ["9"]),
        _curado("2025-06-10", "falha", ["7"], feridos=3),
        _curado("2025-08-01", "falha", ["8"]),                     # sem vítimas: não entra
        _curado("2025-11-30", "incendio", ["11"]),                 # última data da lista
        _curado("2025-12-20", "alagamento", [], dominio="enchentes"),
    ]
    monkeypatch.setattr(orq.curated, "load", lambda nome, registrar=True: curados)
    _noticia(con, "2025-11-20", "9", "G1", "2025-11-20 09:00")       # antes do fim da lista
    _noticia(con, "2025-11-20", "9", "Folha", "2025-11-20 10:00")
    _noticia(con, "2025-12-01", "11", "G1", "2025-12-01 09:00")      # mesmo caso do incêndio da lista
    _noticia(con, "2025-12-01", "11", "Folha", "2025-12-01 10:00")
    _noticia(con, "2026-12-02", "9", "SBT News", "2026-12-02 08:00")
    _noticia(con, "2026-12-02", "9", "G1", "2026-12-02 09:00")
    _noticia(con, "2026-12-05", "12", "G1", "2026-12-05 08:00")       # um veículo só
    _noticia(con, "2026-12-05", "12", "G1", "2026-12-05 09:00")
    _noticia(con, "2026-12-06", "7", "G1", "2026-12-06 08:00", aceita=False)
    _noticia(con, "2026-12-06", "7", "Folha", "2026-12-06 09:00", aceita=False)
    r = orq.placar_trilhos(con)
    assert r is not None
    assert (r["total"], r["descarrilamentos"], r["incendios"], r["colisoes"], r["vitimas"]) == (4, 2, 1, 0, 1)
    assert r["ultimo"]["data"] == "2026-12-02" and r["ultimo"]["linhas"] == ["9"]
    assert r["ultimo"]["veiculo"] == "SBT News" and r["ultimo"]["url"] == "https://SBT News/2026-12-02"


# --- crimes registrados: SSP mensal e violência contra a mulher --------------------------------

def _meses(ate_ano: int, ate_mes: int, desde: int = 2019):
    for ano in range(desde, ate_ano + 1):
        for mes in range(1, 13 if ano < ate_ano else ate_mes + 1):
            yield ano, mes


def _ssp_mensal(con, valores: dict[int, int], ate=(2026, 10), pular=None):
    con.execute("CREATE TABLE silver.ssp_ocorrencias_mensais (ano INT, mes INT, grupo TEXT, delito_id INT, valor INT)")
    for ano, mes in _meses(*ate):
        for d, v in valores.items():
            if pular == (ano, mes, d):
                continue
            con.execute("INSERT INTO silver.ssp_ocorrencias_mensais VALUES (?, ?, 'criminal', ?, ?)", [ano, mes, d, v])


def test_roubos_somam_outros_e_veiculo_e_comparam_com_2019(monkeypatch, con):
    _ssp_mensal(con, {30: 100, 37: 10, 133: 95, 46: 5})  # 133 e 46 já estão dentro do 30
    _usa_banco(monkeypatch, con)
    r = placar._roubos()
    assert r["total"] == 110 * (36 + 10)
    assert r["ate"] == date(2026, 10, 31)
    assert (r["ultimo_ano"], r["ultimo_ano_n"], r["ref_n"]) == (2025, 1320, 1320)


def test_mes_faltando_no_mandato_nao_vira_total(monkeypatch, con):
    _ssp_mensal(con, {30: 100, 37: 10}, pular=(2024, 5, 37))
    _usa_banco(monkeypatch, con)
    assert placar._roubos() is None


def test_estupros_separam_os_de_vulneravel(monkeypatch, con):
    _ssp_mensal(con, {36: 40, 131: 30})
    _usa_banco(monkeypatch, con)
    e = placar._estupros()
    assert (e["total"], e["vulneravel"]) == (40 * 46, 30 * 46)


def test_feminicidios_do_mandato_e_maior_da_serie(monkeypatch, con):
    con.execute("CREATE TABLE silver.ssp_violencia_mulher (ano INT, mes INT, delito_id INT, total INT)")
    por_ano = {2018: 10, 2019: 15, 2020: 14, 2021: 12, 2022: 16, 2023: 18, 2024: 21, 2025: 22, 2026: 25}
    for ano, mes in _meses(2026, 10, desde=2018):
        con.execute("INSERT INTO silver.ssp_violencia_mulher VALUES (?, ?, 134, ?)", [ano, mes, por_ano[ano]])
        con.execute("INSERT INTO silver.ssp_violencia_mulher VALUES (?, ?, 58, 99)", [ano, mes])
    _usa_banco(monkeypatch, con)
    f = placar._feminicidios()
    assert f["total"] == 12 * (18 + 21 + 22) + 10 * 25
    # 2026 ainda não fechou: o último ano completo é 2025
    assert (f["ultimo_ano"], f["ultimo_ano_n"], f["maior_da_serie"], f["serie_desde"]) == (2025, 264, True, 2018)


def test_ssp_mulher_le_o_id_mesmo_com_acento_quebrado():
    from observatorio.sources import ssp_mulher
    raw = ('{"success": true, "data": [{"mes": 1, "dadosMes": [{"idDelito": 134, "total": 27, '
           '"delito": {"delito": "FEMINIC').encode() + b"\xcd" + b'DIO"}}]}]}'
    assert ssp_mulher.parse(raw, 2026) == [{"ano": 2026, "mes": 1, "delito_id": 134, "total": 27}]


def test_numeros_da_imprensa_tem_fonte_e_periodo():
    from observatorio.sources import curated
    itens = {i["id"]: i for i in curated.load("placar_imprensa", registrar=False)}
    assert set(itens) == {"racismo", "lgbtfobia"}
    for i in itens.values():
        assert i["fonte_url"].startswith("https://") and i["periodo_inicio"] <= i["periodo_fim"] <= i["publicado"]
