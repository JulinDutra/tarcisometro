"""Status oficial de cada linha de trem e metrô da Grande SP, lido direto de cada operador.

Fontes testadas em 10/12/2026 (todas oficiais, todas sem chave):

    Metrô          direto-metro.php        linhas 1, 2, 3, 4, 5, 15, 17 (status de agora)
    Motiva         situacao-das-linhas     linhas 4, 5, 8, 9 (histórico de ~3 meses; cache de CDN de até ~20 min)
    CPTM           API do aplicativo       linha 10
    TIC Trens      /helper/...             linha 7 + declarações de ocorrência (com hora)
    Trivia Trens   /helper/...             linhas 11, 12, 13 + declarações de ocorrência (só data)
    Linha Uni      /api/status/linhauni    linha 6
    CGE            alagamentos.jsp         pontos de alagamento da capital, por dia

Não usado: o site www.cptm.sp.gov.br responde com a página anti-robô da Imperva
("Pardon Our Interruption"). Não contornamos bloqueios; a API do app responde normalmente.

Este módulo só tem a lista de fontes e os leitores (funções puras, testáveis sem rede).
Quem baixa, guarda em bronze e grava em silver é observatorio.sources.plantao.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

import lxml.html

from .. import config, horario
from . import metro_live, operador_log

CGE = {"nome": "CGE, pontos de alagamento",
       "url": "https://www.cgesp.org/v3/alagamentos.jsp"}

# Linhas cujo operador publica histórico de mudanças: os episódios vêm dele (horários exatos).
HISTORICO = {"4": "motiva_4", "5": "motiva_5", "8": "motiva_8_9", "9": "motiva_8_9"}
# Ordem de preferência da leitura que vai para "status" (a primeira disponível vence).
# Para 4 e 5 o Direto do Metrô vem antes porque a página da Motiva fica em cache de CDN.
PRIORIDADE = {
    "1": ["metro"], "2": ["metro"], "3": ["metro"], "4": ["metro", "motiva_4"],
    "5": ["metro", "motiva_5"], "6": ["linhauni"], "7": ["tic"], "8": ["motiva_8_9"],
    "9": ["motiva_8_9"], "10": ["cptm"], "11": ["trivia"], "12": ["trivia"], "13": ["trivia"],
    "15": ["metro"], "17": ["metro"],
}

_ATUALIZADO = re.compile(r"\s*\(atualizado em [^)]*\)\s*$", re.I)
_SO_NORMAL = re.compile(r"^(opera[cç][aã]o|situa[cç][aã]o)\s+normal\.?$", re.I)
_AUTOMATICA = re.compile(r"altera[cç][aã]o autom[aá]tica do sistema", re.I)
_CAMEL = re.compile(r"(?<=[a-zà-ú])(?=[A-ZÀ-Ú])")


def _limpa(texto: str | None) -> str | None:
    """Mensagem do operador sem carimbo de hora e sem repetir "Operação Normal"."""
    if not texto:
        return None
    t = _ATUALIZADO.sub("", re.sub(r"\s+", " ", str(texto))).strip()
    if not t or _SO_NORMAL.match(t) or _AUTOMATICA.search(t):
        return None
    return t


def situacao_legivel(s: str) -> str:
    """"MaioresIntervalos" (Motiva) -> "Maiores Intervalos"."""
    return _CAMEL.sub(" ", (s or "").strip())


def _leitura(linha: str, situacao: str, mensagem: str | None, atualizado: datetime | None) -> dict:
    return {"linha": linha, "situacao": situacao_legivel(situacao), "mensagem": _limpa(mensagem),
            "atualizado_fonte": atualizado}


# --- leitores (status de agora) -------------------------------------------------------

def parse_metro(html: str) -> list[dict]:
    out = []
    for r in metro_live.parse(html):
        if r["linha"] in config.LINHAS and r["situacao"]:
            out.append(_leitura(r["linha"], r["situacao"], r["detalhe"], horario.ler_iso(r["atualizado"])))
    return out


def parse_motiva(html: str, linhas: list[str]) -> tuple[list[dict], list[dict]]:
    """(leituras de agora, histórico). O status atual é a mudança mais recente de cada linha."""
    hist = []
    for r in operador_log.parse_page(html, linhas):
        hist.append({"linha": r["linha"], "momento": r["momento"], "situacao": situacao_legivel(r["situacao"]),
                     "mensagem": _limpa(r["descricao"]), "descricao": r["descricao"] or ""})
    agora = []
    for linha in linhas:
        itens = [h for h in hist if h["linha"] == linha]
        if itens:
            u = max(itens, key=lambda h: h["momento"])
            agora.append({"linha": linha, "situacao": u["situacao"], "mensagem": u["mensagem"],
                          "atualizado_fonte": u["momento"]})
    return agora, hist


def _json(conteudo: bytes | str):
    if isinstance(conteudo, bytes):
        conteudo = conteudo.decode("utf-8-sig", errors="replace")
    return json.loads(conteudo)


def parse_cptm(conteudo: bytes | str) -> list[dict]:
    out = []
    for it in _json(conteudo) or []:
        linha = str(it.get("linhaId", ""))
        if linha in config.LINHAS and it.get("status"):
            out.append(_leitura(linha, it["status"], it.get("descricao"), horario.ler_iso(it.get("dataGeracao"))))
    return out


def parse_tic(conteudo: bytes | str) -> list[dict]:
    """O endpoint "owner" da TIC devolve só a linha própria, sem número: o site a desenha como 7-Rubi."""
    d = _json(conteudo)
    if not d or not d.get("status") or not d.get("data"):
        return []
    it = d["data"][0]
    st = (it.get("status") or {}).get("name")
    return [_leitura("7", st, it.get("description"), None)] if st else []


def parse_lista(conteudo: bytes | str) -> list[dict]:
    """Formato {"data": {"listItem": [...], "dateUpdate": ...}} da Trivia e da Linha Uni."""
    d = _json(conteudo)
    if not d or not d.get("status"):
        return []
    grupos = d["data"] if isinstance(d["data"], list) else [d["data"]]
    out = []
    for g in grupos:
        quando = horario.ler_iso(g.get("dateUpdate"))
        for it in g.get("listItem") or []:
            linha = str(it.get("code", ""))
            if linha in config.LINHAS and it.get("status"):
                out.append(_leitura(linha, it["status"], it.get("description"), quando))
    return out


# --- declarações de ocorrência (TIC e Trivia) ---------------------------------------

_SLUG_RUIDO = re.compile(
    r"declaracao|ocorrencia|linha|tic|trens|trivia|docx?|pdf|azul|verde|vermelha|amarela|lilas|laranja|rubi|"
    r"diamante|esmeralda|turquesa|coral|safira|jade|prata|ouro|\bde\b|\bda\b|\bdo\b|\d+")


def _motivo_do_documento(url: str | None) -> str | None:
    """"...-linha-11-coral-pessoa-na-via-docx.pdf" -> "pessoa na via". Só o que o nome do arquivo diz."""
    if not url:
        return None
    nome = url.rsplit("/", 1)[-1].lower()
    resto = _SLUG_RUIDO.sub(" ", nome.replace("-", " ").replace("_", " ").replace(".", " "))
    resto = re.sub(r"\s+", " ", resto).strip()
    return resto or None


def parse_ocorrencias(conteudo: bytes | str, fonte: str, linhas_padrao: list[str]) -> list[dict]:
    d = _json(conteudo)
    if not d or not d.get("status"):
        return []
    out = []
    for it in d.get("data") or []:
        inicio = horario.ler_iso(it.get("dateStart"))
        if inicio is None:
            continue
        fim = horario.ler_iso(it.get("dateEnd"))
        linhas = [str(l.get("code")) for l in (it.get("lines") or []) if str(l.get("code")) in config.LINHAS]
        hora_conhecida = not (inicio.time() == datetime.min.time() and fim is None)
        out.append({
            "fonte": fonte, "id_fonte": str(it.get("id")), "linhas": ",".join(linhas or linhas_padrao),
            "inicio": inicio, "fim": fim, "hora_conhecida": hora_conhecida,
            "descricao": re.sub(r"\s+", " ", it.get("description") or "").strip(),
            "motivo": _motivo_do_documento(it.get("documentUrl")),
            "documento_url": it.get("documentUrl"),
        })
    return out


# --- CGE: pontos de alagamento ------------------------------------------------------

_CGE_HORA = re.compile(r"De\s+(\d{1,2}:\d{2})\s+a\s*(\d{1,2}:\d{2})?\s*(.*)", re.S)


def cge_params(dia: date) -> dict:
    return {"dataBusca": dia.strftime("%d/%m/%Y"), "enviaBusca": "Buscar"}


def cge_url_do_dia(dia: date) -> str:
    """Endereço da lista de pontos de um dia, para citar como fonte."""
    return f"{CGE['url']}?dataBusca={dia:%d/%m/%Y}&enviaBusca=Buscar"


def parse_cge(html: str, dia: date) -> list[dict]:
    doc = lxml.html.fromstring(html)
    out = []
    for tabela in doc.xpath('//table[contains(@class,"tb-pontos-de-alagamentos")]'):
        zona = tabela.xpath('preceding::h1[contains(@class,"tit-bairros")][1]')
        zona = zona[0].text_content().strip() if zona else None
        bairro = tabela.xpath('.//td[contains(@class,"bairro")]')
        bairro = re.sub(r"\s+", " ", bairro[0].text_content()).strip() if bairro else None
        for ponto in tabela.xpath('.//div[contains(@class,"ponto-de-alagamento")]'):
            classes = " ".join(ponto.xpath(".//li/@class"))
            local_li = ponto.xpath('.//li[contains(@class,"col-local")]')
            if not local_li:
                continue
            m = _CGE_HORA.search(" ".join(t.strip() for t in local_li[0].itertext()))
            if not m:
                continue
            h0 = datetime.strptime(m.group(1), "%H:%M").time()
            inicio = datetime.combine(dia, h0)
            fim = None
            if m.group(2):
                fim = datetime.combine(dia, datetime.strptime(m.group(2), "%H:%M").time())
                if fim < inicio:
                    fim += timedelta(days=1)
            descr = [li for li in ponto.xpath('.//li[contains(@class,"arial-descr-alag")]')
                     if "col-local" not in (li.get("class") or "")]
            linhas_txt = [t.strip() for t in descr[0].itertext()] if descr else []
            sentido = next((t.split(":", 1)[1].strip() for t in linhas_txt if t.lower().startswith("sentido")), None)
            refer = next((t.split(":", 1)[1].strip() for t in linhas_txt if t.lower().startswith("refer")), None)
            out.append({
                "data": dia, "zona": zona, "bairro": bairro, "local": re.sub(r"\s+", " ", m.group(3)).strip(),
                "sentido": sentido, "referencia": refer, "inicio": inicio, "fim": fim,
                "ativo": "inativo" not in classes, "transitavel": "intransitavel" not in classes,
            })
    return out


# --- registro das fontes ---------------------------------------------------------------
# Uma fonte nova entra só aqui: nome, endereço, formato do arquivo bruto e o leitor que
# transforma a resposta em {"agora": [...], "historico": [...]} ou {"ocorrencias": [...]}.

Leitor = Callable[[bytes], dict]


@dataclass(frozen=True)
class FonteStatus:
    nome: str
    url: str
    ext: str
    ler: Leitor = field(repr=False)


def _texto(b: bytes) -> str:
    return b.decode("utf-8", errors="replace")


def _so_agora(parse: Callable[[bytes], list[dict]]) -> Leitor:
    return lambda b: {"agora": parse(b), "historico": []}


def _motiva(linhas: list[str]) -> Leitor:
    def ler(b: bytes) -> dict:
        agora, hist = parse_motiva(_texto(b), linhas)
        return {"agora": agora, "historico": hist}
    return ler


def _declaracoes(fonte: str, linhas_padrao: list[str]) -> Leitor:
    return lambda b: {"ocorrencias": parse_ocorrencias(b, fonte, linhas_padrao)}


FONTES: dict[str, FonteStatus] = {
    "metro": FonteStatus("Metrô, situação das linhas", metro_live.URL, "html",
                         _so_agora(lambda b: parse_metro(_texto(b)))),
    "motiva_8_9": FonteStatus("ViaMobilidade, situação das Linhas 8 e 9", operador_log.MOTIVA_8_9, "html",
                              _motiva(["8", "9"])),
    "motiva_5": FonteStatus("ViaMobilidade, situação da Linha 5",
                            "https://trilhos.motiva.com.br/linha-5-lilas/situacao-das-linhas/", "html",
                            _motiva(["5"])),
    "motiva_4": FonteStatus("ViaQuatro, situação da Linha 4",
                            "https://trilhos.motiva.com.br/linha-4-amarela/situacao-da-linha/", "html",
                            _motiva(["4"])),
    "cptm": FonteStatus("CPTM, aplicativo oficial",
                        "https://api.cptm.sp.gov.br/AppCPTM/v1/Linhas/ObterStatus", "json", _so_agora(parse_cptm)),
    "tic": FonteStatus("TIC Trens, situação da Linha 7",
                       "https://www.tictrens.com.br/helper/owner-line-statuses", "json", _so_agora(parse_tic)),
    "tic_ocorrencias": FonteStatus("TIC Trens, declarações de ocorrência",
                                   "https://www.tictrens.com.br/helper/occurrences", "json",
                                   _declaracoes("tic_ocorrencias", ["7"])),
    "trivia": FonteStatus("Trivia Trens, situação das Linhas 11, 12 e 13",
                          "https://www.triviatrens.com.br/helper/owner-line-statuses", "json",
                          _so_agora(parse_lista)),
    "trivia_ocorrencias": FonteStatus("Trivia Trens, declarações de ocorrência",
                                      "https://www.triviatrens.com.br/helper/occurrences", "json",
                                      _declaracoes("trivia_ocorrencias", [])),
    "linhauni": FonteStatus("Linha Uni, situação da Linha 6",
                            "https://www.linhauni.com.br/api/status/linhauni", "json", _so_agora(parse_lista)),
}
