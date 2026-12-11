"""Constantes do projeto. Tudo que muda a leitura dos números mora aqui, com o motivo."""

from __future__ import annotations

import os
from datetime import date, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
BRONZE = DATA / "bronze"    # resposta bruta de cada fonte, byte a byte, com metadados
SILVER = DATA / "silver"    # tabelas limpas e tipadas, uma por fonte
GOLD = DATA / "gold"        # métricas e capítulos prontos para o site
CURATED = DATA / "curated"  # bases curadas à mão, cada linha com fonte
# A SSP-SP não responde aos servidores do GitHub. A cópia do bronze dessas fontes vai no repositório
# e entra no bronze da nuvem a cada execução (python -m observatorio estado semear).
SEMENTE = DATA / "semente"
SEMENTE_FONTES = ("ssp_trimestral", "ssp_mensal", "ssp_mulher")
WAREHOUSE = DATA / "warehouse.duckdb"
SITE_DATA = ROOT / "web" / "public" / "data"

# Período analisado. O mandato começa em 01/01/2023.
MANDATO_INICIO = date(2023, 1, 1)
# Linha de base: os quatro anos anteriores (gestões Doria e Rodrigo Garcia).
# Mesmo comprimento do mandato, para comparar taxas e não totais.
BASELINE_INICIO = date(2019, 1, 1)
BASELINE_FIM = date(2022, 12, 31)

GOVERNADOR = "Tarcísio de Freitas"

# Identificação honesta e genérica nas requisições. Sem dados pessoais.
USER_AGENT = "observatorio-sp/0.1 (projeto civico sem fins lucrativos; dados publicos)"

# Intervalo mínimo entre requisições ao mesmo host, em segundos.
MIN_INTERVAL_S = float(os.environ.get("OBS_MIN_INTERVAL", "1.5"))

# Token da API Direto dos Trens. Pedido por e-mail ao mantenedor (uso não comercial).
DIRETO_DOS_TRENS_TOKEN = os.environ.get("DIRETO_DOS_TRENS_TOKEN", "")


# --- Plantão ao vivo (status oficial das linhas + notícias) ---------------------------
# São Paulo não tem horário de verão desde 2019: UTC-3 o ano todo. Offset fixo porque o
# zoneinfo pode não ter tzdata no Windows.
TZ_SP = timezone(timedelta(hours=-3), "America/Sao_Paulo")

PLANTAO_INTERVALO_S = 300        # um ciclo a cada 5 min no "vigiar"
PLANTAO_JANELA_DIAS = 7          # ocorrências e contagens dos últimos 7 dias (calendário)
PLANTAO_MAX_OCORRENCIAS = 60
PLANTAO_CONFIRMA_H = 3           # notícia e episódio oficial na mesma linha a até ±3 h
PLANTAO_FEEDS_INTERVALO_S = 600  # feeds diretos dos veículos: no máximo a cada 10 min

# Histórico do CGE: dias antigos lidos aos poucos, do mais recente ao mais antigo.
# O CGE bloqueia por algumas horas quem passa de ~1 pedido por segundo.
CGE_HIST_DIAS = int(os.environ.get("OBS_CGE_HIST_DIAS", "20"))        # por ciclo do plantão
CGE_HIST_ESPERA_S = float(os.environ.get("OBS_CGE_HIST_ESPERA", "4"))  # entre dois dias antigos
CGE_HIST_TRAVA = DATA / "cge_historico.lock"  # carga longa rodando: o plantão não lê dias antigos

# Linhas de trilhos da Grande SP: número -> (nome, operador atual).
LINHAS: dict[str, tuple[str, str]] = {
    "1": ("Azul", "Metrô"), "2": ("Verde", "Metrô"), "3": ("Vermelha", "Metrô"),
    "4": ("Amarela", "ViaQuatro"), "5": ("Lilás", "ViaMobilidade"), "6": ("Laranja", "Linha Uni"),
    "7": ("Rubi", "TIC Trens"), "8": ("Diamante", "ViaMobilidade"), "9": ("Esmeralda", "ViaMobilidade"),
    "10": ("Turquesa", "CPTM"), "11": ("Coral", "Trivia Trens"), "12": ("Safira", "Trivia Trens"),
    "13": ("Jade", "Trivia Trens"), "15": ("Prata", "Metrô"), "17": ("Ouro", "Metrô"),
}

# Google Notícias (RSS de busca). "{janela}" vira "when:2d" (ou "when:7d" na primeira carga).
GOOGLE_NEWS_RSS = "https://news.google.com/rss/search"
GOOGLE_NEWS_PARAMS = {"hl": "pt-BR", "gl": "BR", "ceid": "BR:pt-419"}
GOOGLE_NEWS_QUERIES: dict[str, str] = {
    "gn_trilhos_falha": '(trem OR trens OR metrô OR CPTM OR linha) (falha OR pane OR paralisação OR '
                        'paralisada OR descarrilamento OR interrompida) "São Paulo" {janela}',
    "gn_trilhos_lentidao": '(trem OR trens OR metrô OR CPTM) ("velocidade reduzida" OR "maiores intervalos" '
                           'OR "circulação interrompida" OR "operação parcial") {janela}',
    "gn_operadores": '(CPTM OR "TIC Trens" OR "Trivia Trens" OR ViaMobilidade OR ViaQuatro OR "Linha Uni" '
                     'OR "Metrô de São Paulo") (falha OR pane OR problema OR paralisação OR interrompida OR '
                     'descarrilamento OR atraso) {janela}',
    "gn_linhas_cptm": '("Linha 7-Rubi" OR "Linha 8-Diamante" OR "Linha 9-Esmeralda" OR "Linha 10-Turquesa" '
                      'OR "Linha 11-Coral" OR "Linha 12-Safira" OR "Linha 13-Jade") {janela}',
    "gn_linhas_metro": '("Linha 1-Azul" OR "Linha 2-Verde" OR "Linha 3-Vermelha" OR "Linha 4-Amarela" OR '
                       '"Linha 5-Lilás" OR "Linha 6-Laranja" OR "Linha 15-Prata" OR "Linha 17-Ouro") {janela}',
    "gn_chuva": '(alagamento OR alagamentos OR enchente OR enxurrada OR temporal OR "queda de árvore") '
                '"São Paulo" {janela}',
}

# Feeds RSS diretos testados em 10/12/2026 (os que falharam estão listados no fim).
NOTICIAS_FEEDS: dict[str, tuple[str, str]] = {
    "g1_sp": ("g1 São Paulo", "https://g1.globo.com/rss/g1/sp/sao-paulo/"),
    "folha_cotidiano": ("Folha de S.Paulo", "https://feeds.folha.uol.com.br/cotidiano/rss091.xml"),
    "estadao_sp": ("Estadão", "https://www.estadao.com.br/arc/outboundfeeds/feeds/rss/sections/sao-paulo/"),
    "metropoles_sp": ("Metrópoles", "https://www.metropoles.com/sao-paulo/feed"),
    "cnn_brasil": ("CNN Brasil", "https://www.cnnbrasil.com.br/feed/"),
    "agencia_brasil": ("Agência Brasil", "https://agenciabrasil.ebc.com.br/rss/ultimasnoticias/feed.xml"),
    "agencia_sp": ("Agência SP", "https://www.agenciasp.sp.gov.br/feed/"),
    "sbt_news": ("SBT News", "https://sbtnews.sbt.com.br/rss.xml"),
    "uol": ("UOL Notícias", "https://rss.uol.com.br/feed/noticias.xml"),
    "diario_transporte": ("Diário do Transporte", "https://diariodotransporte.com.br/feed/"),
    "via_trolebus": ("Via Trolebus", "https://viatrolebus.com.br/feed/"),
    "metro_cptm": ("Metrô CPTM", "https://www.metrocptm.com.br/feed/"),
}
# Não usados: R7 (sem RSS, 404), Band (bloqueio Cloudflare, 403), g1 /rss/g1/sao-paulo/
# (parado em 2018), CNN /nacional/feed/ e SBT /rss (404).

# Lista de veículos e fontes oficiais aceitos. Notícia de fora desta lista é descartada.
# Domínio casa pelo sufixo ("folha.uol.com.br" casa "www1.folha.uol.com.br");
# "=" na frente exige o domínio exato (para "uol.com.br" não engolir parceiros hospedados).
VEICULOS_CONFIAVEIS: dict[str, dict] = {
    # imprensa profissional
    "G1": {"tipo": "imprensa", "dominios": ["g1.globo.com"]},
    "O Globo": {"tipo": "imprensa", "dominios": ["oglobo.globo.com"]},
    "CBN": {"tipo": "imprensa", "dominios": ["cbn.globo.com", "cbn.globoradio.globo.com"]},
    "Folha de S.Paulo": {"tipo": "imprensa", "dominios": ["folha.uol.com.br"]},
    "Estadão": {"tipo": "imprensa", "dominios": ["estadao.com.br"]},
    "UOL": {"tipo": "imprensa", "dominios": ["=uol.com.br", "=www.uol.com.br", "noticias.uol.com.br",
                                              "bol.uol.com.br"]},
    "Band": {"tipo": "imprensa", "dominios": ["band.com.br", "band.uol.com.br", "bandnewsfm.com.br"]},
    "CNN Brasil": {"tipo": "imprensa", "dominios": ["cnnbrasil.com.br"]},
    "Metrópoles": {"tipo": "imprensa", "dominios": ["metropoles.com"]},
    "SBT News": {"tipo": "imprensa", "dominios": ["sbtnews.sbt.com.br", "sbt.com.br"]},
    "R7": {"tipo": "imprensa", "dominios": ["r7.com"]},
    "Agência Brasil": {"tipo": "imprensa", "dominios": ["agenciabrasil.ebc.com.br"]},
    "VEJA": {"tipo": "imprensa", "dominios": ["veja.abril.com.br", "vejasp.abril.com.br"]},
    "Terra": {"tipo": "imprensa", "dominios": ["terra.com.br"]},
    "Jovem Pan": {"tipo": "imprensa", "dominios": ["jovempan.com.br"]},
    "Poder360": {"tipo": "imprensa", "dominios": ["poder360.com.br"]},
    "Exame": {"tipo": "imprensa", "dominios": ["exame.com"]},
    "iG": {"tipo": "imprensa", "dominios": ["ig.com.br"]},
    "ISTOÉ": {"tipo": "imprensa", "dominios": ["istoe.com.br"]},
    "InfoMoney": {"tipo": "imprensa", "dominios": ["infomoney.com.br"]},
    "Brasil de Fato": {"tipo": "imprensa", "dominios": ["brasildefato.com.br"]},
    # imprensa especializada em transporte
    "Diário do Transporte": {"tipo": "especializada", "dominios": ["diariodotransporte.com.br"]},
    "Via Trolebus": {"tipo": "especializada", "dominios": ["viatrolebus.com.br"]},
    "Metrô CPTM": {"tipo": "especializada", "dominios": ["metrocptm.com.br"]},
    # fontes oficiais
    "Agência SP": {"tipo": "oficial", "dominios": ["agenciasp.sp.gov.br"]},
    "Governo de SP": {"tipo": "oficial", "dominios": ["=sp.gov.br", "=www.sp.gov.br", "saopaulo.sp.gov.br"]},
    "Prefeitura de SP": {"tipo": "oficial", "dominios": ["capital.sp.gov.br", "prefeitura.sp.gov.br"]},
    "Defesa Civil SP": {"tipo": "oficial", "dominios": ["defesacivil.sp.gov.br"]},
    "CGE": {"tipo": "oficial", "dominios": ["cgesp.org"]},
    "Metrô": {"tipo": "oficial", "dominios": ["metro.sp.gov.br"]},
    "CPTM": {"tipo": "oficial", "dominios": ["cptm.sp.gov.br"]},
    "Motiva/ViaMobilidade": {"tipo": "oficial", "dominios": ["motiva.com.br", "viamobilidade.com.br"]},
    "ViaQuatro": {"tipo": "oficial", "dominios": ["viaquatro.com.br"]},
    "TIC Trens": {"tipo": "oficial", "dominios": ["tictrens.com.br"]},
    "Trivia Trens": {"tipo": "oficial", "dominios": ["triviatrens.com.br"]},
    "Linha Uni": {"tipo": "oficial", "dominios": ["linhauni.com.br"]},
}


def ensure_dirs() -> None:
    for p in (BRONZE, SILVER, GOLD, CURATED, SITE_DATA):
        p.mkdir(parents=True, exist_ok=True)
