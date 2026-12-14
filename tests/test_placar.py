"""Placar do ano: de 1º de janeiro até o último dado, e o mesmo trecho do ano anterior. Sem rede, banco em memória."""

from __future__ import annotations

import json
import re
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
    orq.criar_tabelas(c)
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
    existe = placar.storage.table_exists
    monkeypatch.setattr(placar.storage, "read", lambda sql, params=None: con.execute(sql, params or []).df())
    monkeypatch.setattr(placar.storage, "table_exists", lambda layer, t, c=None: existe(layer, t, con))


def test_transito_do_ano_corrente_e_o_ano_anterior_inteiro(monkeypatch, con):
    con.execute("CREATE TABLE silver.infosiga_obitos_anuais (ano INT, obitos INT, ate DATE, completo BOOLEAN)")
    for ano, n, ate, ok in [(2019, 5170, "2019-12-31", True), (2024, 6167, "2024-12-31", True),
                            (2025, 6137, "2025-12-31", True), (2026, 4945, "2026-10-31", False)]:
        con.execute("INSERT INTO silver.infosiga_obitos_anuais VALUES (?, ?, ?, ?)", [ano, n, date.fromisoformat(ate), ok])
    _usa_banco(monkeypatch, con)
    t = placar._transito()
    assert (t["ano"], t["total"], t["ate"], t["completo"]) == (2026, 4945, date(2026, 10, 31), False)
    assert t["ano_anterior_inteiro"] == 6137


# --- polícia: SSP trimestral -----------------------------------------------------------------

def _trimestral(con, indicadores, valor_ano, ate=(2026, 3), falta=None):
    con.execute("""CREATE TABLE silver.ssp_letalidade_trimestral
                   (ano INT, trimestre INT, regiao VARCHAR, indicador VARCHAR, valor DOUBLE)""")
    linhas = []
    for ano in range(2019, ate[0] + 1):
        for tri in range(1, 5 if ano < ate[0] else ate[1] + 1):
            for ind in indicadores:
                if falta == (ano, tri, ind):
                    continue
                linhas.append((ano, tri, "estado", ind, valor_ano(ano)))
            linhas.append((ano, tri, "capital", indicadores[0], 99.0))
            linhas.append((ano, tri, "estado", "feridos_pm_servico", 99.0))
    con.executemany("INSERT INTO silver.ssp_letalidade_trimestral VALUES (?, ?, ?, ?, ?)", linhas)


def test_policiais_do_ano_so_com_trimestres_das_quatro_linhas(monkeypatch, con):
    # 3º trimestre de 2026 ainda sem a polícia civil de folga: o ano vai até junho
    _trimestral(con, placar.POLICIAIS, lambda a: 2.0 if a < 2026 else 1.0, falta=(2026, 3, placar.POLICIAIS[-1]))
    _usa_banco(monkeypatch, con)
    p = placar._policiais({"url": "u", "nome": "SSP"})
    assert (p["ano"], p["total"], p["ate"]) == (2026, 2 * 4, date(2026, 6, 30))
    assert p["anterior"] == 2 * 2 * 4 and p["maior_desde"] is None


def test_mortes_pela_policia_do_ano_e_maior_do_periodo(monkeypatch, con):
    _trimestral(con, placar.POLICIA, lambda a: 10.0 + (a == 2026))
    _usa_banco(monkeypatch, con)
    p = placar._policia({"url": "u", "nome": "SSP"})
    assert (p["ano"], p["total"], p["anterior"], p["maior_desde"]) == (2026, 3 * 4 * 11, 3 * 4 * 10, 2019)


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


def test_placar_de_alagamentos_do_ano_so_sai_com_todos_os_dias_lidos(monkeypatch, con):
    hoje = date(2026, 1, 5)
    for d in ("2026-01-01", "2026-01-02", "2026-01-03"):
        _lido(con, d, "2026-01-05 08:00")
    _ponto(con, "2025-12-31")       # ano anterior: fora
    _ponto(con, "2026-01-02", 3)
    _ponto(con, "2026-01-04")
    _ponto(con, "2026-01-05", 2)    # hoje
    a = orq.placar_alagamentos(con, hoje)
    assert a["completo"] is False and a["cobertura"] == 0.75 and "total" not in a

    _lido(con, "2026-01-04", "2026-01-05 08:00")
    a = orq.placar_alagamentos(con, hoje)
    assert a["completo"] is True and a["ano"] == 2026
    assert (a["total"], a["dias"], a["hoje"], a["ate"]) == (6, 3, 2, "2026-01-05")
    assert a["pior"]["data"] == "2026-01-02" and a["pior"]["pontos"] == 3
    assert "dataBusca=02/01/2026" in a["pior"]["url"]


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
    assert orq.categoria(item) == cat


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
    r = orq.placar_trilhos(con, 2025)
    assert (r["ano"], r["total"], r["descarrilamentos"], r["incendios"], r["colisoes"], r["vitimas"]) == (2025, 2, 0, 1, 0, 1)
    r = orq.placar_trilhos(con, 2026)
    assert (r["total"], r["descarrilamentos"]) == (1, 1)
    assert r["ultimo"]["data"] == "2026-12-02" and r["ultimo"]["linhas"] == ["9"]
    assert r["ultimo"]["veiculo"] == "SBT News" and r["ultimo"]["url"] == "https://SBT News/2026-12-02"
    assert r["veiculos"] == ["SBT News"]
    assert orq.placar_trilhos(con, 2023) is None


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


def test_roubos_somam_outros_e_veiculo_no_ano_e_no_mesmo_trecho_do_anterior(monkeypatch, con):
    _ssp_mensal(con, {30: 100, 37: 10, 133: 95, 46: 5})  # 133 e 46 já estão dentro do 30
    _usa_banco(monkeypatch, con)
    r = placar._crime(placar.ROUBOS)
    assert (r["ano"], r["total"], r["ate"]) == (2026, 110 * 10, date(2026, 10, 31))
    assert r["anterior"] == 110 * 10 and r["maior_desde"] is None


def test_mes_faltando_no_ano_nao_vira_total(monkeypatch, con):
    _ssp_mensal(con, {30: 100, 37: 10}, pular=(2026, 5, 37))
    _usa_banco(monkeypatch, con)
    assert placar._crime(placar.ROUBOS) is None


def test_mes_faltando_no_ano_anterior_tira_so_a_comparacao(monkeypatch, con):
    _ssp_mensal(con, {41: 100}, pular=(2025, 5, 41))
    _usa_banco(monkeypatch, con)
    h = placar._crime([placar.HOMICIDIO_VITIMAS])
    assert h["total"] == 1000 and h["anterior"] is None


def test_estupros_do_ano_separam_os_de_vulneravel(monkeypatch, con):
    _ssp_mensal(con, {36: 40, 131: 30})
    _usa_banco(monkeypatch, con)
    e = placar._estupros()
    assert (e["total"], e["vulneravel"], e["anterior"]) == (40 * 10, 30 * 10, 40 * 10)


def test_feminicidios_do_ano_e_maior_do_periodo(monkeypatch, con):
    con.execute("CREATE TABLE silver.ssp_violencia_mulher (ano INT, mes INT, delito_id INT, total INT)")
    por_ano = {2018: 10, 2019: 15, 2020: 14, 2021: 12, 2022: 16, 2023: 18, 2024: 21, 2025: 22, 2026: 25}
    for ano, mes in _meses(2026, 10, desde=2018):
        con.execute("INSERT INTO silver.ssp_violencia_mulher VALUES (?, ?, 134, ?)", [ano, mes, por_ano[ano]])
        con.execute("INSERT INTO silver.ssp_violencia_mulher VALUES (?, ?, 58, 99)", [ano, mes])
    _usa_banco(monkeypatch, con)
    f = placar._feminicidios()
    assert (f["ano"], f["total"], f["ate"]) == (2026, 250, date(2026, 10, 31))
    assert (f["anterior"], f["maior_desde"]) == (220, 2018)


def test_ssp_mulher_le_o_id_mesmo_com_acento_quebrado():
    from observatorio.sources import ssp_mulher
    raw = ('{"success": true, "data": [{"mes": 1, "dadosMes": [{"idDelito": 134, "total": 27, '
           '"delito": {"delito": "FEMINIC').encode() + b"\xcd" + b'DIO"}}]}]}'
    assert ssp_mulher.parse(raw, 2026) == [{"ano": 2026, "mes": 1, "delito_id": 134, "total": 27}]


def test_numeros_da_imprensa_tem_fonte_e_periodo():
    from observatorio.sources import curated
    itens = {i["id"]: i for i in curated.load("placar_imprensa", registrar=False)}
    assert set(itens) == {"lgbtfobia"}
    for i in itens.values():
        assert i["fonte_url"].startswith("https://") and i["periodo_inicio"] <= i["periodo_fim"] <= i["publicado"]


def test_capitulos_curtos_validam_e_cada_numero_tem_fonte():
    from observatorio.sources import curated
    import json as _json
    bruto = _json.loads((curated.config.CURATED / "servicos.json").read_text(encoding="utf-8"))
    caps = curated.load("servicos", registrar=False)
    assert len(caps) == len(bruto) and caps
    for c in caps:
        for t in [*(x["legenda"] for x in c["contas"]), *(x["legenda"] for x in c["cartazes"]), *(x["legenda"] for x in c["fatos"])]:
            for trecho in t:
                assert isinstance(trecho, str) or (trecho[1]["url"].startswith("https://") and trecho[1]["nome"])
    # todo cartaz do carrossel tem foto de fundo, e a foto existe
    fotos = (config.ROOT / "web" / "src" / "fotos.ts").read_text(encoding="utf-8")
    for c in caps:
        for x in [*c["cartazes"], *c["fatos"]]:
            assert re.search(rf'^\s+"?{re.escape(x["foto"])}"?: {{ src:', fotos, re.M), x["foto"]
    # o mapa da E. coli soma as amostras e as cidades do cartaz de Água e luz
    agua = next(c for c in caps if c["id"] == "agua-luz")
    cidades = agua["mapa"]["cidades"]
    assert str(sum(x["valor"] for x in cidades)) == agua["cartazes"][0]["num"][0]
    assert f"em {len(cidades)} cidades" in agua["cartazes"][0]["pos"]
