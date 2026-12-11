"""Plantão: leitores de status, notícias, agrupamento, confirmação e contador. Sem rede."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta

import duckdb
import pandas as pd
import pytest

from observatorio import config, horario
from observatorio.sources import noticias as nt
from observatorio.sources import plantao as orq
from observatorio.sources import status_linhas as sl
from observatorio.transform import plantao as tp

# --- fixtures (trechos reais de 09-10/12/2026) ----------------------------------------------

GN_RSS = b"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?><rss version="2.0"><channel><title>t</title>
<item><title>Curto-circuito provoca falha em trem e passageiros desembarcam nos trilhos da Linha 7-Rubi em SP - G1</title>
<link>https://news.google.com/rss/articles/CBMiAAA?oc=5</link><pubDate>Wed, 09 Dec 2026 11:25:26 GMT</pubDate>
<description>&lt;a href="https://news.google.com/x"&gt;Curto-circuito&lt;/a&gt;</description>
<source url="https://g1.globo.com">G1</source></item>
<item><title>Linha 7-Rubi tem falha e passageiros andam na via - Blogger.com</title>
<link>https://news.google.com/rss/articles/CBMiBBB?oc=5</link><pubDate>Wed, 09 Dec 2026 12:00:00 GMT</pubDate>
<source url="https://diariodacptm.blogspot.com">Blogger.com</source></item>
</channel></rss>"""

G1_RSS = b"""<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>
<item><title><![CDATA[Desabamento de muro ap\xc3\xb3s temporal deixa homem ferido no Jaguar\xc3\xa9]]></title>
<link>https://g1.globo.com/sp/sao-paulo/noticia/2026/12/10/muro.ghtml</link>
<description><![CDATA[<img src="x.jpg"/><br/>Muro desabou na Zona Oeste de S\xc3\xa3o Paulo.]]></description>
<pubDate>Thu, 10 Dec 2026 10:05:00 -0000</pubDate></item></channel></rss>"""

UOL_RSS = ("<rss><channel><item><title>Temporal alaga Zona Sul de São Paulo e arrasta carros</title>"
           "<link>https://noticias.uol.com.br/cotidiano/2026/12/10/temporal.htm</link>"
           "<pubDate>Qui, 10 Dez 2026 14:59:57 -0200</pubDate></item></channel></rss>").encode("latin-1")

FOLHA_RSS = b"""<?xml version="1.0" encoding="UTF-8"?><rss version="0.91"><channel><item>
<title>Linha 9-Esmeralda tem falha de energia</title><link>https://www1.folha.uol.com.br/cotidiano/2026/12/x.shtml</link>
<pubDate>10 Dec 2026 14:55:00 -0300</pubDate></item></channel></rss>"""

CPTM_JSON = b'[{"linhaId":10,"dataGeracao":"2026-12-10T15:25:44.123","descricao":"","tipo":"C","status":"Opera\xc3\xa7\xc3\xa3o Normal"}]'
TIC_JSON = ('{"status":true,"data":[{"id":1,"type":"line","status":{"id":1,"name":"Opera\\u00E7\\u00E3o Normal"},'
            '"description":"Linha opera normalmente em toda sua extens\\u00E3o."}]}')
TRIVIA_JSON = json.dumps({"status": True, "data": {"listItem": [
    {"line": "Linha 11-Coral", "status": "Operação Normal", "description": "", "code": "11"},
    {"line": "Linha 12-Safira", "status": "Velocidade Reduzida", "description": "Devido a falha em trem.", "code": "12"},
    {"line": "Serviço Expresso Aeroporto", "status": "Operação Normal", "description": "", "code": "0"}],
    "dateUpdate": "2026-12-10T14:56:10.970116-03:00"}})
TIC_OCORRENCIAS = json.dumps({"status": True, "data": [{
    "id": 59, "description": "DECLARAÇÃO DE OCORRENCIA 09/12/2026", "dateStart": "2026-12-09T07:36:00",
    "dateEnd": "2026-12-09T08:27:00",
    "documentUrl": "https://x/docs/declaracao-de-ocorrencia-tic-trens-09-12-2026.pdf"}]})
TRIVIA_OCORRENCIAS = json.dumps({"status": True, "data": [{
    "id": 26, "description": "Declaração", "dateStart": "2026-12-08T00:00:00", "dateEnd": None,
    "lines": [{"code": "11"}],
    "documentUrl": "https://x/docs/declaracao-de-ocorrencia-08-12-linha-11-coral-pessoa-na-via-docx.pdf"}]})

MOTIVA_HTML = """<html><body><div class="block_post_lineUpdates">
<div class="post-item"><span class="post-time">08/12/2026 16:59:01</span><h3 class="post-title">OperacaoNormal</h3>
<p class="post-description"></p></div>
<div class="post-item"><span class="post-time">08/12/2026 16:34:06</span><h3 class="post-title">MaioresIntervalos</h3>
<p class="post-description">Devido à falha de energia na subestação de Morumbi, a Linha 9-Esmeralda opera com maiores
intervalos. (atualizado em 08/12/2026 16:34)</p></div>
</div></body></html>"""

CGE_HTML = """<html><body><h1 class="tit-bairros">Zona Oeste</h1>
<table class="tb-pontos-de-alagamentos"><tr><td class="bairro arial-bairros-alag linha-pontilhada"> Butantã <hr/></td>
<td class="total-pts arial-bairros-alag">2 pts.</td></tr><tr><td colspan="3">
<div class="ponto-de-alagamento"><ul><li class="ativo-intransitavel" title="Ativo Intransitável"></li>
<li class="espaco"></li><li class="arial-descr-alag col-local">De 19:03 a <br/>AV PROF FRANCISCO MORATO</li>
<li class="ln-vert"></li><li class="arial-descr-alag">Sentido: BAIRRO/CENTRO<br/>Referência: AV PROF GIOIA MARTINS</li>
</ul></div>
<div class="ponto-de-alagamento"><ul><li class="inativo-transitavel"></li>
<li class="arial-descr-alag col-local">De 23:40 a 00:20 <br/>R CAMARGO</li>
<li class="arial-descr-alag">Sentido: AMBOS<br/>Referência: R ALVARENGA</li></ul></div>
</td></tr></table></body></html>"""


# --- RSS e veículos -------------------------------------------------------------------------

def test_google_news_tira_veiculo_do_titulo_e_converte_gmt():
    itens = nt.parse_rss(GN_RSS, "gn_trilhos_falha", google=True)
    g1 = itens[0]
    assert g1["titulo"].endswith("Linha 7-Rubi em SP")
    assert g1["veiculo"] == "G1" and g1["confiavel"] and g1["veiculo_tipo"] == "imprensa"
    assert g1["url"] is None and g1["url_google"].startswith("https://news.google.com/")
    assert g1["publicado"] == datetime(2026, 12, 9, 8, 25, 26)  # 11:25 GMT = 08:25 em SP
    blog = itens[1]
    assert not blog["confiavel"] and blog["veiculo"] == "Blogger.com"


def test_feeds_diretos_datas_e_codificacao():
    g1 = nt.parse_rss(G1_RSS, "g1_sp")[0]
    assert g1["veiculo"] == "G1" and g1["publicado"] == datetime(2026, 12, 10, 7, 5)  # -0000 é UTC
    assert "Zona Oeste" in g1["descricao"] and "<img" not in g1["descricao"]
    uol = nt.parse_rss(UOL_RSS, "uol")[0]  # ISO-8859-1 sem declaração, data em português, -0200 falso
    assert uol["titulo"].startswith("Temporal alaga Zona Sul de São Paulo")
    assert uol["veiculo"] == "UOL" and uol["publicado"] == datetime(2026, 12, 10, 14, 59, 57)
    folha = nt.parse_rss(FOLHA_RSS, "folha_cotidiano")[0]  # sem dia da semana
    assert folha["veiculo"] == "Folha de S.Paulo" and folha["publicado"] == datetime(2026, 12, 10, 14, 55)


def test_lista_de_veiculos_por_dominio():
    assert nt.veiculo_por_host("g1.globo.com") == "G1"
    assert nt.veiculo_por_host("oglobo.globo.com") == "O Globo"
    assert nt.veiculo_por_host("www1.folha.uol.com.br") == "Folha de S.Paulo"
    assert nt.veiculo_por_host("noticias.uol.com.br") == "UOL"
    assert nt.veiculo_por_host("www.metro.sp.gov.br") == "Metrô"
    assert nt.veiculo_por_host("diariodacptm.blogspot.com") is None
    assert nt.veiculo_por_host("spdiario.com.br") is None


# --- filtro de relevância ----------------------------------------------------------------------

@pytest.mark.parametrize("titulo, dominio, aceita", [
    ("Curto-circuito provoca falha em trem e passageiros desembarcam nos trilhos da Linha 7-Rubi em SP", "trilhos", True),
    ("Falha em equipamento compromete Linha 12-Safira da Trivia Trens", "trilhos", True),
    ("Linha 12 (Trivia Trens) tem trecho interrompido", "trilhos", True),
    ("Curto-circuito paralisa trem e obriga passageiros a caminhar pelos trilhos em SP", "trilhos", True),
    ("Temporal derruba árvore sobre trilhos e paralisa Linha 10-Turquesa", "trilhos", True),
    ("Enxurrada arrasta carros e deixa veículos empilhados no Capão Redondo, na Zona Sul de SP", "chuva", True),
    ("Desabamento de muro após temporal deixa homem ferido no Jaguaré", "chuva", True),
    # não são ocorrências
    ("Artesp multa ViaMobilidade em R$ 200 mil em meio a série de falhas nos trens de SP", "trilhos", False),
    ("Artesp encontra irregularidades em todas as estações de trem vistoriadas no 1º dia de fiscalização em SP", "trilhos", False),
    ("Trivia Trens realiza seu primeiro pedido de reequilíbrio financeiro", "trilhos", False),
    ("Metrô: Ato pró-Lula deixou 8 vidros quebrados e 3 estações pichadas; fotos", "trilhos", False),
    ("Nova falha na Linha 8-Diamante expõe problemas das privatizações de Tarcísio", "trilhos", False),
    ("Linhas apresentam quinta falha em oito dias após Trivia Trens reassumir operação em SP", "trilhos", False),
    ("Tatuzão da Linha 2-Verde chega na Estação Guilherme Giorgi", "trilhos", False),
    ("Linhas de metrô e trem operam normalmente na manhã desta quinta-feira", "trilhos", False),
    ("Falha em pino do trem de pouso causou acidente de jato de Vince Neil, diz NTSB", None, False),
    ("Linha metropolitana Poá–Itaquera fica paralisada", None, False),
    ("Temporal volta a atingir região de Piracicaba, deixa carro submerso, causa destelhamento e quedas de árvores", "chuva", False),
    ("Alagamento interdita trecho da SP-127 e provoca congestionamento em Itapetininga", "chuva", False),
    ("Defesa Civil alerta para risco de enchentes após chuvas em SP", "chuva", False),
    ("Previsão do tempo de hoje (10): SP entra em alerta laranja para temporal com granizo", "chuva", False),
    ("Rincon entrega doações a vítimas de enchente no interior de SP", "chuva", False),
    ("Condomínio em São Paulo sofre com alagamentos após falhas hidráulicas", "chuva", False),
])
def test_filtro_de_relevancia(titulo, dominio, aceita):
    c = nt.classificar_noticia(titulo)
    assert c["aceita"] is aceita, c
    assert c["dominio"] == dominio, c


def test_trem_no_rio_nao_entra():
    c = nt.classificar_noticia("Falha em trem da SuperVia deixa passageiros presos no Rio de Janeiro")
    assert not c["aceita"] and c["motivo"] == "fora_de_sp"


@pytest.mark.parametrize("texto, linhas", [
    ("Falha na Linha 7-Rubi afeta circulação", ["7"]),
    ("Falhas afetam linhas 9-Esmeralda, 12-Safira e 15-Prata em SP", ["9", "12", "15"]),
    ("Artesp multa ViaMobilidade das linhas 8 e 9", ["8", "9"]),
    ("Pane na Linha Esmeralda deixa passageiros a pé", ["9"]),
    ("Linha 12 (Trivia Trens) tem trecho interrompido", ["12"]),
    ("Falha afeta Linha 7-Rubi; trem é esvaziado na Linha 8-Diamante", ["7", "8"]),
    ("Linha 9 opera com intervalos de 10 minutos", ["9"]),
    ("Trem atrasa 15 minutos na linha", []),
    ("Linha 14 não existe", []),
])
def test_extrai_linhas(texto, linhas):
    assert nt.extrair_linhas(texto) == linhas


def test_operador_e_tipo():
    c = nt.classificar_noticia("Trem descarrila na Linha 11-Coral e circulação é interrompida")
    assert c["linhas"] == ["11"] and c["operador"] == "Trivia Trens" and c["tipo"] == "descarrilamento"
    c = nt.classificar_noticia("Pessoa na via paralisa trens da CPTM em São Paulo")
    assert c["linhas"] == [] and c["operador"] == "CPTM" and c["tipo"] == "acidente"


def test_data_do_fato():
    pub = datetime(2026, 12, 10, 9, 0)
    assert nt.data_evento("Linha 7-Rubi teve falha na manhã desta quarta (9)", pub) == date(2026, 12, 9)
    assert nt.data_evento("Linha 15-Prata teve falha de trem nesta terça (8)", pub) == date(2026, 12, 8)
    assert nt.data_evento("Falha ontem deixou a Linha 9 lenta", pub) == date(2026, 12, 9)
    assert nt.data_evento("Falha na Linha 9", pub) == date(2026, 12, 10)
    assert nt.data_evento("Falha na Linha 9 nesta segunda (30)", datetime(2026, 12, 1, 8)) == date(2026, 11, 30)


# --- leitores de status oficial ---------------------------------------------------------------

def test_leitores_de_status():
    (c,) = sl.parse_cptm(CPTM_JSON)
    assert c["linha"] == "10" and c["situacao"] == "Operação Normal" and c["mensagem"] is None
    (t,) = sl.parse_tic(TIC_JSON)
    assert t["linha"] == "7" and t["mensagem"].startswith("Linha opera normalmente")
    tr = sl.parse_lista(TRIVIA_JSON)
    assert [r["linha"] for r in tr] == ["11", "12"]  # o expresso aeroporto (código 0) fica fora
    assert tr[1]["situacao"] == "Velocidade Reduzida" and tr[1]["atualizado_fonte"] == datetime(2026, 12, 10, 14, 56, 10, 970116)


def test_historico_da_motiva():
    agora, hist = sl.parse_motiva(MOTIVA_HTML, ["9"])
    assert len(hist) == 2 and hist[1]["situacao"] == "Maiores Intervalos"
    assert "atualizado em" not in hist[1]["mensagem"]
    assert agora == [{"linha": "9", "situacao": "Operacao Normal", "mensagem": None,
                      "atualizado_fonte": datetime(2026, 12, 8, 16, 59, 1)}]


def test_declaracoes_de_ocorrencia():
    (tic,) = sl.parse_ocorrencias(TIC_OCORRENCIAS, "tic_ocorrencias", ["7"])
    assert tic["linhas"] == "7" and tic["hora_conhecida"] and tic["fim"] == datetime(2026, 12, 9, 8, 27)
    (tri,) = sl.parse_ocorrencias(TRIVIA_OCORRENCIAS, "trivia_ocorrencias", [])
    assert tri["linhas"] == "11" and not tri["hora_conhecida"] and tri["motivo"] == "pessoa na via"


def test_cge_pontos_de_alagamento():
    pts = sl.parse_cge(CGE_HTML, date(2026, 12, 9))
    assert len(pts) == 2
    a, b = pts
    assert a["zona"] == "Zona Oeste" and a["bairro"] == "Butantã" and a["local"] == "AV PROF FRANCISCO MORATO"
    assert a["sentido"] == "BAIRRO/CENTRO" and a["referencia"] == "AV PROF GIOIA MARTINS"
    assert a["ativo"] and not a["transitavel"] and a["fim"] is None
    assert not b["ativo"] and b["transitavel"] and b["fim"] == datetime(2026, 12, 10, 0, 20)  # passou da meia-noite
    assert sl.cge_params(date(2026, 12, 9))["dataBusca"] == "09/12/2026"


# --- episódios, agrupamento, confirmação, contador ---------------------------------------------

def _leitura(linha, quando, situacao, mensagem="", fonte=None, origem="agora"):
    normal, tipo = tp.normal_e_tipo(situacao, mensagem)
    fonte = fonte or sl.PRIORIDADE[linha][0]
    return {"lido_em": quando, "momento": quando, "fonte": fonte, "origem": origem, "linha": linha,
            "nome": config.LINHAS[linha][0], "operador": config.LINHAS[linha][1], "situacao": situacao,
            "mensagem": mensagem or None, "normal": normal, "tipo_msg": tipo, "atualizado_fonte": None,
            "fonte_url": sl.FONTES[fonte]["url"]}


FALHA_MSG = "Devido a uma falha no trem, estamos circulando com maiores intervalos."


def test_normal_e_tipo():
    assert tp.normal_e_tipo("Operação Normal", None) == (True, "normal")
    assert tp.normal_e_tipo("Operação Transitória", "Operação transitória das 6h às 22h")[0]
    assert tp.normal_e_tipo("Operação Encerrada", None)[0]
    assert not tp.normal_e_tipo("Maiores Intervalos", FALHA_MSG)[0]


def test_episodio_oficial_inclusive_em_aberto():
    t = datetime(2026, 12, 10, 7, 0)
    df = pd.DataFrame([_leitura("10", t, "Operação Normal"),
                       _leitura("10", t + timedelta(minutes=5), "Maiores Intervalos", FALHA_MSG),
                       _leitura("10", t + timedelta(minutes=10), "Maiores Intervalos", FALHA_MSG),  # repetida
                       _leitura("7", t, "Operação Normal"),
                       _leitura("7", t + timedelta(minutes=5), "Paralisada", "Falha de energia"),
                       _leitura("7", t + timedelta(minutes=50), "Operação Normal")])
    log = tp.log_status(df)
    assert len(log[log.linha == "10"]) == 2  # só as mudanças
    ev = {e["linhas"][0]: e for e in tp.eventos_de_status(log)}
    assert ev["10"]["fim"] is None and ev["10"]["inicio"] == t + timedelta(minutes=5)  # em aberto
    assert ev["7"]["fim"] == t + timedelta(minutes=50) and ev["7"]["tipo"] == "paralisacao"
    assert ev["7"]["id"] == "st-7-202612100705"


def test_declaracao_vira_fonte_do_episodio():
    t = datetime(2026, 12, 9, 7, 30)
    log = tp.log_status(pd.DataFrame([_leitura("7", t, "Velocidade Reduzida", FALHA_MSG),
                                      _leitura("7", t + timedelta(hours=1), "Operação Normal")]))
    st = tp.eventos_de_status(log)
    decl = tp.eventos_de_declaracoes([dict(o, inicio=o["inicio"], fim=o["fim"]) for o in
                                      sl.parse_ocorrencias(TIC_OCORRENCIAS, "tic_ocorrencias", ["7"])])
    ev = tp.fundir_oficiais(st, decl)
    assert len(ev) == 1 and len(ev[0]["fontes"]) == 2
    # sem episódio que coincida, a declaração vale sozinha
    assert len(tp.fundir_oficiais([], decl)) == 1


def _noticia(veiculo, titulo, quando, data=None):
    c = nt.classificar_noticia(titulo)
    assert c["aceita"], titulo
    return {"id": nt._id(veiculo, titulo), "titulo": titulo, "url": f"https://{veiculo.lower()}/x",
            "url_google": None, "veiculo": veiculo, "publicado": quando,
            "data_evento": data or quando.date(), "dominio": c["dominio"], "linhas": c["linhas"],
            "operador": c["operador"], "tipo": c["tipo"]}


def test_agrupamento_e_confirmacao_por_veiculos():
    t = datetime(2026, 12, 9, 8, 0)
    itens = [
        _noticia("G1", "Curto-circuito provoca falha em trem e passageiros desembarcam nos trilhos da Linha 7-Rubi", t),
        _noticia("SBT News", "Passageiros andam nos trilhos após falha na Linha 7-Rubi, em São Paulo", t + timedelta(minutes=40)),
        _noticia("VEJA", "Curto-circuito paralisa trem da Linha 7-Rubi e passageiros caminham pelos trilhos", t + timedelta(hours=5)),
        _noticia("G1", "Falha em equipamento compromete Linha 12-Safira da Trivia Trens", t),
        _noticia("Metrópoles", "Falha na Linha 7-Rubi deixa trens lentos", t + timedelta(days=2)),  # outro dia
    ]
    gs = tp.agrupar(itens)
    l7 = [g for g in gs if g["linhas"] == ["7"]]
    assert len(l7) == 2
    hoje = next(g for g in l7 if g["data"] == t.date())
    assert len(hoje["itens"]) == 3 and hoje["confirmada"] and hoje["veiculos"] == ["G1", "SBT News", "VEJA"]
    l12 = next(g for g in gs if g["linhas"] == ["12"])
    assert not l12["confirmada"]  # um veículo só


def test_noticia_de_varias_linhas_e_noticia_da_vespera():
    t = datetime(2026, 12, 8, 18, 0)
    itens = [_noticia("iG", "Falhas afetam linhas 9-Esmeralda, 12-Safira e 15-Prata em SP", t),
             _noticia("G1", "Linha 15-Prata teve falha de trem nesta terça (8)", datetime(2026, 12, 9, 7), date(2026, 12, 8))]
    gs = {tuple(g["linhas"]): g for g in tp.agrupar(itens)}
    # a notícia que cita três linhas junta tudo num evento só (não infla a contagem),
    # inclusive a notícia que fala só da 15
    assert set(gs) == {("9", "12", "15")}
    assert gs[("9", "12", "15")]["confirmada"] and len(gs[("9", "12", "15")]["itens"]) == 2
    # só notícia do dia seguinte: a hora do fato não é conhecida
    (g,) = tp.agrupar(itens[1:])
    assert not g["hora_conhecida"] and g["momento"] == datetime(2026, 12, 8)


def test_noticia_perto_de_episodio_oficial_confirma_e_nao_conta_duas_vezes():
    t = datetime(2026, 12, 9, 7, 36)
    log = tp.log_status(pd.DataFrame([_leitura("7", t, "Velocidade Reduzida", FALHA_MSG),
                                      _leitura("7", t + timedelta(minutes=51), "Operação Normal")]))
    ev = tp.eventos_de_status(log)
    gs = tp.agrupar([_noticia("G1", "Falha atinge a linha 7-Rubi da TIC Trens na manhã desta quarta", t + timedelta(hours=2)),
                     _noticia("G1", "Falha em equipamento compromete Linha 12-Safira da Trivia Trens", t)])
    tp.vincular(gs, ev)
    l7 = next(g for g in gs if g["linhas"] == ["7"])
    l12 = next(g for g in gs if g["linhas"] == ["12"])
    assert l7["evento"] == ev[0]["id"] and l7["confirmada"]
    assert l12["evento"] is None and not l12["confirmada"]
    assert len(ev[0]["fontes"]) == 2
    eventos = tp.eventos_contados(ev, gs)
    assert len(eventos) == 1 and eventos[0]["origem"] == "status"
    # longe demais (outro dia, antes do episódio): não liga
    gs2 = tp.agrupar([_noticia("G1", "Falha na Linha 7-Rubi", t - timedelta(hours=20))])
    tp.vincular(gs2, ev)
    assert gs2[0]["evento"] is None


def test_alagamento_confirmado_pelo_cge_e_fora_do_contador():
    t = datetime(2026, 12, 9, 17, 0)
    gs = tp.agrupar([_noticia("G1", "Chuva atinge Zona Sul da capital paulista e deixa pontos de alagamento", t)])
    tp.vincular(gs, [], {date(2026, 12, 9)})
    assert gs[0]["confirmada"]
    c = tp.contador(tp.eventos_contados([], gs), date(2026, 12, 10))
    assert c["dias_desde_a_ultima"] is None and c["falhas_7d"] == 0


def test_contador():
    hoje = date(2026, 12, 10)
    ev = [{"momento": datetime(2026, 12, 10, 6, 0), "hora_conhecida": True, "linhas": ["9"], "titulo": "a",
           "fonte": "ViaMobilidade", "url": "u", "origem": "status"},
          {"momento": datetime(2026, 12, 8), "hora_conhecida": False, "linhas": ["11"], "titulo": "b",
           "fonte": "Trivia", "url": "u", "origem": "status"},
          {"momento": datetime(2026, 12, 4, 23, 0), "hora_conhecida": True, "linhas": ["12"], "titulo": "c",
           "fonte": "G1", "url": "u", "origem": "noticia"},
          {"momento": datetime(2026, 12, 3, 23, 0), "hora_conhecida": True, "linhas": ["12"], "titulo": "fora da janela",
           "fonte": "G1", "url": "u", "origem": "noticia"}]
    c = tp.contador(ev, hoje)
    assert c["dias_desde_a_ultima"] == 0 and c["falhas_hoje"] == 1 and c["falhas_7d"] == 3
    assert c["ultima"]["momento"] == "2026-12-10T06:00:00-03:00" and c["ultima"]["linhas"] == ["9"]
    por = {p["linha"]: p["falhas"] for p in c["por_linha_7d"]}
    assert por["9"] == 1 and por["11"] == 1 and por["12"] == 1 and por["1"] == 0
    assert [p["linha"] for p in c["por_linha_7d"]] == sorted(config.LINHAS, key=int)
    c = tp.contador(ev[1:], hoje)
    assert c["dias_desde_a_ultima"] == 2 and c["falhas_hoje"] == 0 and c["ultima"]["momento"] == "2026-12-08"


def test_pessoa_na_via_nao_conta_como_falha():
    base = {"dominio": "trilhos", "hora_conhecida": True, "linhas": ["11"], "titulo": "t",
            "fontes": [{"veiculo": "Trivia Trens", "url": "u"}]}
    oficiais = [{**base, "inicio": datetime(2026, 12, 10, 6, 0), "tipo": "acidente"},
                {**base, "inicio": datetime(2026, 12, 10, 7, 0), "tipo": "falha"},
                {**base, "inicio": datetime(2026, 12, 10, 8, 0), "tipo": "descarrilamento"}]
    grupo = {"dominio": "trilhos", "confirmada": True, "evento": None, "linhas": ["9"], "momento": datetime(2026, 12, 10, 9, 0),
             "hora_conhecida": True, "itens": [{"titulo": "Pessoa atropelada na Linha 9", "veiculo": "G1", "url": "u", "tipo": "acidente"}]}
    ev = tp.eventos_contados(oficiais, [grupo])
    assert [e["momento"].hour for e in ev] == [7, 8]
    assert tp.contador(ev, date(2026, 12, 10))["falhas_7d"] == 2


def test_status_atual_prefere_a_fonte_principal():
    t = datetime(2026, 12, 10, 15, 0)
    df = pd.DataFrame([_leitura("4", t, "Operação Normal", fonte="metro"),
                       _leitura("4", t, "Maiores Intervalos", FALHA_MSG, fonte="motiva_4"),
                       _leitura("10", t - timedelta(hours=1), "Operação Normal"),
                       _leitura("10", t, "Velocidade Reduzida", FALHA_MSG)])
    st = {s["linha"]: s for s in tp.status_atual(df)}
    assert list(st) == ["4", "10"]
    assert st["4"]["situacao"] == "Operação Normal" and st["4"]["operador"] == "ViaQuatro"
    assert st["10"]["normal"] is False and st["10"]["lido_em"] == "2026-12-10T15:00:00-03:00"


# --- ciclo sem rede: silver + plantao.json ------------------------------------------------------

def test_silver_e_payload_sem_rede(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "SILVER", tmp_path)
    agora = horario.agora()
    t = agora - timedelta(minutes=90)
    leituras = [_leitura("7", t - timedelta(minutes=30), "Operação Normal"),
                _leitura("7", t, "Velocidade Reduzida", FALHA_MSG),
                _leitura("7", agora - timedelta(minutes=20), "Operação Normal"),
                _leitura("10", agora, "Operação Normal")]
    for r in leituras:
        r["lido_em"] = r["momento"]
    titulo = "Falha em trem faz Linha 7-Rubi operar com velocidade reduzida em São Paulo"
    itens = [{**i, "coletado_em": agora, "publicado": agora - timedelta(days=2)}
             for i in nt.parse_rss(GN_RSS, "gn_trilhos_falha", google=True)]
    itens += [{"id": nt._id(v, titulo), "titulo": titulo, "descricao": "", "url": f"https://{h}/x", "url_google": None,
               "veiculo": v, "veiculo_host": h, "confiavel": True, "veiculo_tipo": "imprensa",
               "publicado": t + timedelta(minutes=10), "feeds": f, "coletado_em": agora}
              for v, h, f in (("G1", "g1.globo.com", "g1_sp"), ("Metrópoles", "www.metropoles.com", "metropoles_sp"))]
    coletas = [orq.Coleta("tic", "TIC", "https://x", lido_em=agora, ok=True, itens=1),
               orq.Coleta("g1_sp", "g1", "https://y", lido_em=agora, ok=False, erro="HTTP 403")]
    con = duckdb.connect()
    con.execute("CREATE SCHEMA silver")
    orq.gravar_silver(con, leituras, [], {}, itens, coletas)
    orq.gravar_silver(con, [], [], {}, itens[2:], [])  # repetir a coleta não duplica notícia
    assert con.execute("SELECT count(*) FROM silver.plantao_noticias").fetchone()[0] == 4
    assert (tmp_path / "status_leituras.parquet").exists()
    p = orq.calcular(con)
    assert set(p) == {"atualizado", "contador", "status", "ocorrencias", "fontes_ativas", "placar"}
    assert p["placar"]["alagamentos"]["completo"] is False  # nenhum dia antigo do CGE lido
    assert [s["linha"] for s in p["status"]] == ["7", "10"]
    c = p["contador"]
    assert c["dias_desde_a_ultima"] == (agora.date() - t.date()).days
    assert c["ultima"]["origem"] == "status" and c["ultima"]["linhas"] == ["7"]
    assert c["falhas_7d"] == 1  # notícias da mesma falha não contam de novo
    (oc,) = [o for o in p["ocorrencias"] if o["linhas"] == ["7"] and o["origem"] == "status"]
    assert oc["confirmada"] and {f["veiculo"] for f in oc["fontes"]} >= {"G1", "Metrópoles"}
    assert {f["nome"]: f["ok"] for f in p["fontes_ativas"]} == {"TIC": True, "g1": False}
    # notícia só do Google: o link é o do Google, nunca NaN
    gn = next(o for o in p["ocorrencias"] if o["linhas"] == ["7"] and o["origem"] == "noticia")
    assert gn["fontes"][0]["url"].startswith("https://news.google.com/")
    json.dumps(p, allow_nan=False)  # JSON válido como está


def test_api_plantao(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from api.app import app

    monkeypatch.setattr(config, "GOLD", tmp_path)
    client = TestClient(app)
    assert client.get("/api/plantao").status_code == 503
    (tmp_path / "plantao.json").write_text(json.dumps({"atualizado": "2026-12-10T14:05:00-03:00",
                                                       "contador": {"dias_desde_a_ultima": 0}}), encoding="utf-8")
    r = client.get("/api/plantao")
    assert r.status_code == 200 and r.json()["contador"]["dias_desde_a_ultima"] == 0
    assert r.headers["cache-control"] == "public, max-age=60"


def test_noticia_de_varias_linhas_confirma_um_evento_so():
    # manhã: duas notícias da Linha 2; tarde: duas notícias que citam as linhas 1 e 2
    t = datetime(2026, 12, 7, 11, 43)
    itens = [_noticia("CBN", "Novas falhas atingem a Linha 2-Verde do Metrô nesta segunda", t),
             _noticia("Metrô CPTM", "Linha 2-Verde opera com lentidão após falha", t + timedelta(hours=2, minutes=58)),
             _noticia("Diário do Transporte", "Linhas 1-Azul e 2-Verde do Metrô operam com velocidade reduzida", t + timedelta(hours=3, minutes=26)),
             _noticia("VEJA", "Linhas 1-Azul e 2-Verde do Metrô têm velocidade reduzida", t + timedelta(hours=3, minutes=35))]
    gs = tp.agrupar(itens)
    trilhos = [g for g in gs if g["dominio"] == "trilhos"]
    # as notícias das linhas 1 e 2 não confirmam dois eventos: tudo vira um evento das linhas 1 e 2
    assert len(trilhos) == 1 and trilhos[0]["linhas"] == ["1", "2"] and len(trilhos[0]["itens"]) == 4
    assert len(tp.eventos_contados([], gs)) == 1


def test_tipo_de_noticia_de_trilhos():
    assert nt.tipo_trilhos("pessoa na via afeta linha 11") == "acidente"
    assert nt.tipo_trilhos("homem e atropelado por trem da linha 7") == "acidente"
    # colisão de trens é falha do sistema e entra na contagem
    assert nt.tipo_trilhos("colisao entre trens na linha 15") == "falha"
