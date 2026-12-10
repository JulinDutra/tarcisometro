"""Notícias de falhas em trens/metrô e de alagamentos na Grande SP.

Fontes: busca RSS do Google Notícias (consultas em config.GOOGLE_NEWS_QUERIES) e feeds RSS
diretos dos veículos (config.NOTICIAS_FEEDS). Só entra notícia de veículo da lista
config.VEICULOS_CONFIAVEIS.

O filtro é por regras de palavras, ajustadas nos feeds reais de 10/12/2026, aplicadas ao
TÍTULO (a descrição só ajuda a achar linha e local). Uma notícia vira:
    dominio "trilhos"  falha/pane/paralisação etc. numa linha ou operador de SP
    dominio "chuva"    alagamento/enchente/temporal na Grande SP (fora do contador)
e é descartada, com o motivo gravado, quando trata de multa, fiscalização, tarifa, leilão,
concessão, obras, política, opinião, retrospectiva, previsão do tempo ou outro lugar.

Funções puras: dá para testar tudo sem rede (tests/test_plantao.py).
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse

import lxml.etree as ET
import lxml.html

from .. import config, horario

# --- texto -----------------------------------------------------------------------------


def norm(texto: str | None) -> str:
    """Minúsculas, sem acento e sem pontuação: "Linha 7-Rubi" -> "linha 7 rubi"."""
    if not texto:
        return ""
    t = unicodedata.normalize("NFKD", texto)
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    t = re.sub(r"[^a-z0-9$]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _sem_html(texto: str | None) -> str:
    if not texto:
        return ""
    try:
        t = lxml.html.fromstring(f"<div>{texto}</div>").text_content()
    except Exception:
        t = re.sub(r"<[^>]+>", " ", texto)
    return re.sub(r"\s+", " ", t).strip()


# --- datas -----------------------------------------------------------------------------

_PT = {"jan": "Jan", "fev": "Feb", "mar": "Mar", "abr": "Apr", "mai": "May", "jun": "Jun", "jul": "Jul",
       "ago": "Aug", "set": "Sep", "out": "Oct", "nov": "Nov", "dez": "Dec"}


def ler_data_rss(texto: str | None) -> datetime | None:
    """pubDate (RFC 822) -> horário de SP ingênuo.

    "-0000" (g1) é UTC; "-0200" (UOL) é um fuso de horário de verão que não existe mais
    desde 2019: a hora escrita é a de SP. Dias e meses em português são aceitos.
    """
    if not texto:
        return None
    t = texto.strip()
    t = re.sub(r"^[A-Za-zÀ-ú]{3,}\.?,\s*", "", t)  # dia da semana (Thu, Qui)
    t = re.sub(r"\b([A-Za-z]{3})\b", lambda m: _PT.get(m.group(1).lower(), m.group(1)), t)
    try:
        dt = parsedate_to_datetime(t)
    except (TypeError, ValueError, IndexError):
        return horario.ler_iso(texto)
    if dt is None:
        return None
    if dt.tzinfo is None:  # "-0000" ou sem fuso: UTC
        return horario.utc_para_sp(dt)
    if dt.utcoffset() == timedelta(hours=-2):
        return dt.replace(tzinfo=None)
    return horario.para_sp(dt)


# --- veículos --------------------------------------------------------------------------

def _host(url: str | None) -> str:
    try:
        return (urlparse(url or "").hostname or "").lower()
    except ValueError:
        return ""


def veiculo_por_host(host: str) -> str | None:
    """Nome canônico do veículo pela lista de confiáveis (sufixo mais longo vence)."""
    host = (host or "").lower()
    melhor, tam = None, -1
    for nome, info in config.VEICULOS_CONFIAVEIS.items():
        for d in info["dominios"]:
            exato = d.startswith("=")
            d = d.lstrip("=")
            casa = host == d if exato else (host == d or host.endswith("." + d))
            if casa and len(d) > tam:
                melhor, tam = nome, len(d)
    return melhor


def veiculo_por_nome(nome: str | None) -> str | None:
    n = norm(nome)
    for canon in config.VEICULOS_CONFIAVEIS:
        if norm(canon) == n:
            return canon
    return None


# --- leitura do RSS --------------------------------------------------------------------

def _id(veiculo: str, titulo: str) -> str:
    return hashlib.sha1(f"{veiculo}|{norm(titulo)}".encode()).hexdigest()[:16]


def _xml(conteudo: bytes):
    try:
        return ET.fromstring(conteudo)
    except ET.XMLSyntaxError:
        # UOL manda ISO-8859-1 sem declarar; tenta de novo como latin-1 e, por fim, em modo tolerante.
        try:
            texto = conteudo.decode("latin-1")
            texto = re.sub(r"^<\?xml[^>]*\?>", "", texto)
            return ET.fromstring(texto.encode("utf-8"))
        except ET.XMLSyntaxError:
            return ET.fromstring(conteudo, ET.XMLParser(recover=True))


def parse_rss(conteudo: bytes, feed: str, google: bool = False) -> list[dict]:
    """Itens normalizados de um RSS (Google Notícias ou feed de veículo)."""
    raiz = _xml(conteudo)
    if raiz is None:
        return []
    out = []
    for it in raiz.iter("item"):
        titulo = _sem_html(it.findtext("title"))
        link = (it.findtext("link") or "").strip()
        if not titulo or not link:
            continue
        publicado = ler_data_rss(it.findtext("pubDate"))
        if google:
            src = it.find("source")
            src_nome = (src.text or "").strip() if src is not None else ""
            src_host = _host(src.get("url")) if src is not None else ""
            # o Google acrescenta " - Veículo" ao fim do título
            if src_nome and titulo.endswith(" - " + src_nome):
                titulo = titulo[: -len(src_nome) - 3].strip()
            veiculo = veiculo_por_host(src_host) if src_host else veiculo_por_nome(src_nome)
            host, descricao, url, url_google = src_host, "", None, link
        else:
            host = _host(link)
            veiculo = veiculo_por_host(host)
            descricao = _sem_html(it.findtext("description"))[:500]
            url, url_google = link, None
        out.append({
            "id": _id(veiculo or host, titulo), "titulo": titulo, "descricao": descricao,
            "url": url, "url_google": url_google, "veiculo": veiculo or (src_nome if google else host),
            "veiculo_host": host, "confiavel": veiculo is not None,
            "veiculo_tipo": config.VEICULOS_CONFIAVEIS[veiculo]["tipo"] if veiculo else None,
            "publicado": publicado, "feeds": feed,
        })
    return out


# --- linhas e operadores ---------------------------------------------------------------

NOMES_LINHA = {norm(nome): num for num, (nome, _) in config.LINHAS.items()}
_UNIDADES = {"min", "mins", "minuto", "minutos", "h", "hora", "horas", "mil", "km", "metros", "m", "por",
             "pessoas", "passageiros", "trens", "estacoes", "anos", "dias", "vezes", "x"}


def extrair_linhas(texto: str) -> list[str]:
    """Números de linha citados: "Linha 7-Rubi", "linhas 8 e 9", "Linha Esmeralda", "12-Safira"."""
    toks = norm(texto).split()
    achadas: list[str] = []

    def add(n: str) -> None:
        if n in config.LINHAS and n not in achadas:
            achadas.append(n)

    i = 0
    while i < len(toks):
        t = toks[i]
        if t in ("linha", "linhas"):
            j = i + 1
            while j < len(toks):
                u = toks[j]
                prox = toks[j + 1] if j + 1 < len(toks) else ""
                if u.isdigit() and len(u) <= 2:
                    if prox in _UNIDADES:
                        break
                    add(str(int(u)))
                elif u in NOMES_LINHA:
                    # "7 rubi": o nome confirma o número já lido; sozinho ("linha rubi") vale o nome
                    if not (j > i + 1 and toks[j - 1].isdigit()):
                        add(NOMES_LINHA[u])
                elif u != "e":
                    break
                j += 1
            i = j
            continue
        # "9 esmeralda" sem a palavra "linha" (ex.: "linhas 9-Esmeralda, 12-Safira e 15-Prata")
        if t.isdigit() and i + 1 < len(toks) and toks[i + 1] in NOMES_LINHA \
                and NOMES_LINHA[toks[i + 1]] == str(int(t)):
            add(str(int(t)))
        i += 1
    return achadas


_OPERADORES = [
    ("TIC Trens", re.compile(r"\btic trens\b")),
    ("Trivia Trens", re.compile(r"\btrivia\b")),
    ("ViaMobilidade", re.compile(r"\bvia ?mobilidade\b")),
    ("ViaQuatro", re.compile(r"\bvia ?quatro\b")),
    ("Linha Uni", re.compile(r"\blinha ?uni\b")),
    ("CPTM", re.compile(r"\bcptm\b")),
    ("Metrô", re.compile(r"\bmetro\b(?! quadrado)")),
]


def extrair_operador(texto: str, linhas: list[str]) -> str | None:
    """Operador atual das linhas citadas; sem linha, o operador que o texto nomeia."""
    if linhas:
        ops = []
        for l in linhas:
            op = config.LINHAS[l][1]
            if op not in ops:
                ops.append(op)
        return ", ".join(ops)
    t = norm(texto)
    return next((nome for nome, p in _OPERADORES if p.search(t)), None)


# --- regras de relevância (sobre o título normalizado) --------------------------------

def _rx(*partes: str) -> re.Pattern:
    return re.compile("|".join(partes))


# frases com "trem" que não são trem de passageiros
_NAO_TREM = _rx(r"trem de pouso", r"trem bala", r"trem intercidades", r"\btav\b", r"trem turistico",
                r"maria fumaca", r"trem do pantanal", r"trem da serra", r"trem fantasma", r"metro quadrado")
_CTX_TRILHOS = _rx(r"\btre(m|ns)\b", r"\bmetro\b", r"\bcptm\b", r"ferrovi", r"\btrilhos?\b", r"\bvagao\b",
                   r"\bvagoes\b", r"\bcomposic", r"monotrilho", r"\bvia ?mobilidade\b", r"\bvia ?quatro\b",
                   r"\btic trens\b", r"\btrivia\b", r"\blinha ?uni\b")
_OPERADOR_SP = _rx(r"\bcptm\b", r"\bvia ?mobilidade\b", r"\bvia ?quatro\b", r"\btic trens\b", r"\btrivia\b",
                   r"\blinha ?uni\b", r"metro de sao paulo", r"metro de sp\b", r"metro paulist")
_OUTRO_LUGAR_TRILHOS = _rx(r"supervia", r"metro ?rio\b", r"rio de janeiro", r"\brj\b", r"carioca",
                           r"belo horizonte", r"\bbh\b", r"recife", r"\bcbtu\b", r"trensurb", r"porto alegre",
                           r"salvador", r"fortaleza", r"metrofor", r"brasilia", r"\bdf\b", r"teresina",
                           r"maceio", r"joao pessoa", r"curitiba", r"goiania", r"nova york", r"londres",
                           r"paris", r"madri", r"lisboa", r"portugal", r"espanha", r"alemanha", r"italia",
                           r"china", r"japao", r"india", r"\beua\b", r"estados unidos", r"argentina",
                           r"chile", r"mexico", r"russia", r"ucrania", r"coreia", r"egito", r"turquia")

# falha clara: basta para aceitar (mesmo com palavra de planejamento no título)
FALHA_CLARA = _rx(r"\bfalhas?\b", r"\bpane\b", r"descarril", r"curto circuito", r"\bavaria", r"defeito",
                  r"\bcolis(ao|oes)\b", r"\bcolide", r"atropel", r"pessoas? (na|nas|nos) (via|vias|trilhos)",
                  r"incendio", r"fumaca", r"evacua", r"esvazi", r"queda de energia", r"falta de energia",
                  r"sem energia", r"problemas? tecnicos?", r"(trem|composicao) (quebrou|quebrado|quebrada)",
                  r"(caminh|and|desembarc|desc|sa)\w* (pelos|nos|sobre os|na) (trilhos|via)",
                  r"passageiros? (ficam |ficaram )?presos", r"\bsabotagem", r"(furto|roubo) de cabos",
                  r"queda de (arvore|galho|fio)", r"arvore (cai|caiu|tomba|tombou) (na|sobre|em)")
# impacto na operação: aceita se não for anúncio de algo programado
IMPACTO = _rx(r"interrompid", r"interrupc", r"paralisad", r"\bparalisa\b", r"paralisam", r"paralisou",
              r"paralisac", r"\bsuspens", r"velocidade reduzida", r"maiores intervalos", r"intervalos maiores",
              r"operacao parcial", r"lentidao", r"\batrasos?\b", r"\batrasad", r"fora de operacao",
              r"sem circulac", r"circulacao (afetada|prejudicada|comprometida)", r"afeta (a )?circulacao",
              r"\bfechad[ao]s?\b", r"\bfecha (a )?estac", r"superlota")
PLANEJADO = _rx(r"\bobras?\b", r"manutencao (programada|preventiva)", r"programad", r"feriado", r"reveillon",
                r"carnaval", r"ano novo", r"\bnatal\b", r"\beventos?\b", r"\bshows?\b", r"\bjogos?\b",
                r"\bpartida\b", r"formula 1", r"\bgp\b", r"maratona", r"sao silvestre", r"parada lgbt",
                r"parada do orgulho", r"\bterao\b", r"\btera\b", r"funcionara", r"operara", r"\bvai\b",
                r"\bvao\b", r"horario (especial|estendido|ampliado|diferenciado)", r"\btestes?\b",
                r"operacao assistida", r"inaugur", r"\bamanha\b", r"fins? de semana")
NORMALIDADE = _rx(r"operam normalmente", r"funcionam normalmente", r"circulam normalmente",
                  r"nenhuma ocorrencia", r"sem ocorrencias", r"operacao regular")

# descarte duro, com o motivo
EXCLUSOES: list[tuple[str, re.Pattern]] = [
    ("regulacao", _rx(r"\bartesp\b", r"fiscaliz", r"vistori", r"\bmulta", r"autua", r"procon", r"\bcpi\b",
                      r"ministerio publico", r"defensoria", r"tribunal", r"\btce\b", r"\btcu\b", r"justica",
                      r"liminar", r"indeniz", r"acao civil", r"notifica")),
    ("dinheiro_contrato", _rx(r"tarifa", r"passagens? (sobe|sobem|aument|fica|ficam|mais car)", r"reajust",
                              r"leilao", r"licitac", r"\bedital", r"concessao", r"concessoes", r"privatiz",
                              r"\bcontrato", r"aditivo", r"reequilibrio", r"investiment", r"\bbilh(ao|oes)\b",
                              r"\bmilh(ao|oes)\b", r"\br\$", r"\$ ?\d", r"\blucro", r"\breceita", r"\bbalanco\b",
                              r"gratuidade", r"bilhete unico", r"\brecarga\b", r"pedido de")),
    ("obras_planos", _rx(r"nova estacao", r"novas estacoes", r"expansao", r"extensao da linha",
                         r"prolongamento", r"\bconstruc", r"canteiro", r"tatuzao", r"\bpatio\b",
                         r"cronograma", r"\bprojeto", r"\bestudo", r"licenca", r"desapropria", r"\bplano de\b")),
    ("politica_opiniao", _rx(r"tarcisio", r"\blula\b", r"bolsonaro", r"haddad", r"\bnunes\b", r"boulos",
                             r"governador", r"prefeit[oa]\b", r"deputad", r"vereador", r"senador", r"ministr[oa]",
                             r"\balesp\b", r"camara municipal", r"eleic", r"eleitor", r"campanha", r"partido",
                             r"\bpsol\b", r"\bpt\b", r"\bpl\b", r"opiniao", r"\bartigo\b", r"\bcoluna",
                             r"editorial", r"\banalise\b", r"entenda", r"relembre", r"retrospectiva",
                             r"serie de (falhas|problemas)", r"sucessivas falhas", r"sequencia de (falhas|problemas)",
                             r"onda de falhas", r"\bcrise\b", r"ranking", r"levantamento", r"estatistica",
                             r"\bem \d{4}\b", r"desde \d{4}", r"\d+ (dos|de) \d+ dias", r"dias de operacao", r"falhas? em \w+ dias",
                             r"\b(segunda|terceira|quarta|quinta|sexta|setima|oitava|nona|decima) (falha|pane)\b", r"podcast", r"sindicato", r"\bcobra\b",
                             r"\bcobram\b", r"\bgestao\b", r"\bato\b", r"protesto", r"manifestac")),
    ("outro_modo", _rx(r"aviao", r"aeronave", r"\bjato\b", r"helicoptero", r"\bvoos?\b", r"\bpista\b")),
    ("repercussao", _rx(r"\bdoac", r"\bdoa\b", r"arrecad", r"voluntari", r"solidari", r"influenciador",
                        r"famosos?\b", r"celebridade", r"edredo", r"cestas? basicas?")),
]
# alagamento não passa pelas regras de contrato/obras/regulação: "piscinão em obras" ou
# "prejuízo de R$ 1 milhão" não tiram o fato da notícia
EXCLUSOES_CHUVA = {"politica_opiniao", "outro_modo", "repercussao"}

# chuva
CHUVA = _rx(r"alagament", r"alagad", r"\balaga\b", r"alagou", r"enchente", r"enxurrada", r"inunda",
            r"transbord", r"temporal", r"tempestade", r"chuva", r"queda de arvore", r"arvores? (cai|caem|caiu)",
            r"granizo", r"ventania", r"vendaval")
# água que não é de chuva (cano, adutora) não entra
NAO_CHUVA = _rx(r"hidraulic", r"vazament", r"adutora", r"\bcanos?\b", r"tubulac", r"rompimento", r"sabesp",
                r"caixa d agua", r"\bpiscina\b")
CHUVA_EVENTO = _rx(r"alagament", r"alagad", r"\balaga\b", r"alagou", r"enchente", r"enxurrada", r"inunda",
                   r"transbord", r"queda de arvore", r"arvores? (cai|caem|caiu|cairam|tomba)", r"desab",
                   r"deslizament", r"arrast", r"ilhad", r"submers", r"destelha", r"estragos", r"\bdanos\b",
                   r"desalojad", r"desabrigad", r"interdit", r"bloquei", r"sem energia", r"sem luz", r"apagao",
                   r"\bmort", r"ferid", r"soterr", r"empilh", r"pontos de alagamento")
PREVISAO = _rx(r"previsao", r"\balertas? (para|de)\b", r"alerta (laranja|vermelho|amarelo)", r"\bdeve(m)?\b",
               r"\bpode(m)?\b", r"risco (de|alto)", r"frente fria", r"ciclone", r"massa de ar", r"meteorolog",
               r"climatempo", r"\binmet\b", r"proximos dias", r"\bamanha\b", r"como se proteger", r"dicas")

RMSP = ["sao paulo", "capital paulista", "capital", "paulistano", "paulistanos", "grande sp", "grande sao paulo",
        "regiao metropolitana", "zona sul", "zona norte", "zona leste", "zona oeste", "centro de sp",
        "aruja", "barueri", "biritiba", "caieiras", "cajamar", "carapicuiba", "cotia", "diadema", "embu",
        "ferraz de vasconcelos", "francisco morato", "franco da rocha", "guararema", "guarulhos",
        "itapecerica", "itapevi", "itaquaquecetuba", "jandira", "juquitiba", "mairipora", "maua",
        "mogi das cruzes", "osasco", "pirapora", "poa", "ribeirao pires", "rio grande da serra",
        "salesopolis", "santa isabel", "santana de parnaiba", "santo andre", "sao bernardo",
        "sao caetano", "sao lourenco da serra", "suzano", "taboao da serra", "vargem grande paulista",
        "abc paulista", "capao redondo", "marginal"]
# bairros e referências da capital: só localizam (não desempatam contra outra cidade citada)
BAIRROS_SP = ["jaguare", "pinheiros", "mooca", "ipiranga", "itaquera", "butanta", "santo amaro", "pirituba",
              "freguesia do o", "tatuape", "vila prudente", "tucuruvi", "jabaquara", "morumbi", "campo limpo",
              "m boi mirim", "parelheiros", "grajau", "cidade ademar", "sapopemba", "guaianases", "sao mateus",
              "perus", "brasilandia", "vila maria", "vila mariana", "bela vista", "barra funda", "aricanduva",
              "ermelino matarazzo", "itaim paulista", "cidade tiradentes", "jardim angela", "vila sonia",
              "raposo tavares", "anhangabau", "pacaembu", "consolacao", "moema", "cambuci", "aclimacao",
              "vila formosa", "carrao", "jacana", "tremembe", "cachoeirinha", "casa verde", "jaragua",
              "rio tiete", "rio pinheiros", "tamanduatei", "pirajucara", "aricanduva", "vale do anhangabau",
              "avenida paulista", "23 de maio", "radial leste", "cidade universitaria", "lapa", "penha",
              "santana", "bras", "cet"]
_RMSP = re.compile(r"\b(" + "|".join(RMSP + BAIRROS_SP) + r")\b|\bsp\b(?! ?\d)")
_RMSP_FORTE = re.compile(r"\b(" + "|".join(r for r in RMSP if r != "sao paulo") + r")\b|cidade de sao paulo")
_FORA_RMSP = _rx(r"\binterior\b", r"\blitoral\b", r"piracicaba", r"campinas", r"sorocaba", r"ribeirao preto",
                 r"\bsantos\b", r"sao vicente", r"guaruja", r"praia grande", r"cubatao", r"bertioga", r"ubatuba",
                 r"caraguatatuba", r"ilhabela", r"sao sebastiao", r"itanhaem", r"peruibe", r"mongagua",
                 r"\bregistro\b", r"jundiai", r"sao jose dos campos", r"taubate", r"jacarei", r"pindamonhangaba",
                 r"guaratingueta", r"vale do paraiba", r"bauru", r"marilia", r"presidente prudente", r"aracatuba",
                 r"rio preto", r"\bfranca\b", r"sao carlos", r"araraquara", r"rio claro", r"limeira",
                 r"americana", r"sumare", r"hortolandia", r"indaiatuba", r"\bitu\b", r"botucatu", r"itapetininga",
                 r"avare", r"ourinhos", r"\bassis\b", r"barretos", r"catanduva", r"braganca paulista", r"atibaia",
                 r"valinhos", r"vinhedo", r"paulinia", r"mogi mirim", r"mogi guacu", r"itapeva", r"tatui",
                 r"votuporanga", r"birigui", r"\blins\b", r"\bjau\b", r"rio de janeiro", r"\brj\b",
                 r"minas gerais", r"\bmg\b", r"parana", r"\bpr\b", r"santa catarina", r"\bsc\b",
                 r"rio grande do sul", r"\brs\b", r"bahia", r"pernambuco", r"goias", r"espirito santo",
                 r"mato grosso", r"belo horizonte", r"curitiba", r"porto alegre", r"capivari", r"monte mor",
                 r"\bem salto\b", r"\bde salto\b", r"itatiba", r"cabreuva", r"tiete \(", r"cerquilho", r"boituva")


def classificar_noticia(titulo: str, descricao: str = "") -> dict:
    """Decide domínio, aceite e motivo. Linha, operador e tipo vêm junto."""
    t = norm(titulo)
    td = f"{t} {norm(descricao)}"
    t_limpo = _NAO_TREM.sub(" ", t)
    linhas = extrair_linhas(titulo) or extrair_linhas(descricao[:300])
    trilhos_ctx = bool(linhas) or bool(_CTX_TRILHOS.search(t_limpo))
    falha = bool(FALHA_CLARA.search(t_limpo))
    impacto = bool(IMPACTO.search(t_limpo))
    planejado = bool(PLANEJADO.search(t_limpo))
    chuva = bool(CHUVA.search(t))

    def saida(dominio, aceita, motivo, tipo=None):
        ls = linhas if dominio == "trilhos" else []
        return {"dominio": dominio, "aceita": aceita, "motivo": motivo, "linhas": ls,
                "operador": extrair_operador(td, ls) if dominio == "trilhos" else None, "tipo": tipo}

    # domínio provável: falha em trilhos (mesmo causada por chuva) > chuva > assunto de trilhos
    if trilhos_ctx and (falha or impacto):
        dominio = "trilhos"
    elif chuva:
        dominio = "chuva"
    else:
        dominio = "trilhos" if trilhos_ctx else None
    for motivo, p in EXCLUSOES:
        if dominio == "chuva" and motivo not in EXCLUSOES_CHUVA:
            continue
        if p.search(t):
            return saida(dominio, False, motivo)

    if dominio == "trilhos" and (falha or impacto):
        if _OUTRO_LUGAR_TRILHOS.search(t):
            return saida("trilhos", False, "fora_de_sp")
        if not (linhas or _OPERADOR_SP.search(td) or _RMSP.search(td)):
            return saida("trilhos", False, "sem_local")
        if NORMALIDADE.search(t) and not falha:
            return saida("trilhos", False, "operacao_normal")
        if not falha and planejado:
            return saida("trilhos", False, "programado")
        return saida("trilhos", True, "ok", tipo_trilhos(t_limpo))

    if dominio == "chuva":
        if NAO_CHUVA.search(t):
            return saida("chuva", False, "nao_e_chuva")
        if not CHUVA_EVENTO.search(t):
            return saida("chuva", False, "sem_ocorrencia")
        if PREVISAO.search(t):
            return saida("chuva", False, "previsao")
        if _FORA_RMSP.search(t) and not _RMSP_FORTE.search(t):
            return saida("chuva", False, "fora_da_grande_sp")
        if not _RMSP.search(td):
            return saida("chuva", False, "sem_local")
        return saida("chuva", True, "ok", tipo_chuva(t))

    if trilhos_ctx:
        return saida("trilhos", False, "sem_termo_de_falha")
    return saida(None, False, "fora_do_tema")


def tipo_trilhos(t: str) -> str:
    if re.search(r"descarril", t):
        return "descarrilamento"
    if re.search(r"atropel|colis|colide|pessoas? (na|nas|nos) (via|vias|trilhos)|acidente", t):
        return "acidente"
    if re.search(r"interromp|interrup|paralis|suspens|sem circulac|fora de operacao|fechad|\bfecha\b", t):
        return "paralisacao"
    return "falha"


def tipo_chuva(t: str) -> str:
    if re.search(r"alagament|alagad|\balaga\b|alagou|enchente|enxurrada|inunda|transbord", t):
        return "alagamento"
    return "outro"


# --- data do evento ---------------------------------------------------------------------

_DIA_CITADO = re.compile(
    r"\b(?:nesta|neste|desta|deste|na|no|nessa|nesse)\s+(?:segunda|terca|quarta|quinta|sexta|sabado|domingo)"
    r"(?:\s+feira)?\s+(\d{1,2})(?:\s+(\d{1,2}))?\b")


def data_evento(titulo: str, publicado: datetime | None) -> date | None:
    """Dia do fato: o "(9)" de "nesta quarta-feira (9)" ou "ontem"; senão, o dia da publicação."""
    if publicado is None:
        return None
    pub = publicado.date()
    t = norm(titulo)
    m = _DIA_CITADO.search(t)
    if m:
        dia = int(m.group(1))
        for meses_atras in (0, 1):
            ano, mes = pub.year, pub.month - meses_atras
            if mes == 0:
                ano, mes = ano - 1, 12
            try:
                d = date(ano, mes, dia)
            except ValueError:
                continue
            if 0 <= (pub - d).days <= 3:
                return d
    if re.search(r"\bontem\b", t):
        return pub - timedelta(days=1)
    return pub
