"""Texto do site: barra afirmação de ausência e frase de bastidor (ver ROTINA_DE_PUBLICACAO.md).

Lê as strings que viram texto na página: as do front (web/src/**/*.ts, index.html) e as que o
pipeline escreve (analysis/, transform/plantao.py, export.py). Docstring e comentário não contam.
"""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]

# fontes só registram o que foi publicado, com atraso: o site nunca afirma que algo não aconteceu
AUSENCIA = [r"\bsem falhas?\b", r"\bdias? sem (falhas?|acidentes?|ocorr\w*|incidentes?|problemas?|mortes?)\b", r"\bnenhuma ocorr", r"\bsem acidentes?\b", r"\bsem ocorr[êe]ncias?\b",
            r"\bzero falhas?\b"]
# o texto fala do mundo, não de como o site foi feito
BASTIDOR = [r"tracejad", r"s[ée]rie hist[óo]rica", r"\bepis[óo]dios?\b", r"\bpipeline\b", r"\bpor isso a (coluna|linha|barra)",
            r"\bnossos dados\b", r"\bcoletamos\b", r"\braspag"]
# o responsável tem nome (LINHA_EDITORIAL.md): nada de governo impessoal
IMPESSOAL = [r"\bgoverno (de São Paulo|paulista|do Estado)\b", r"\bpolícia paulista\b"]
PADROES = [re.compile(p, re.I) for p in AUSENCIA + BASTIDOR + IMPESSOAL]


def _strings_py(caminho: Path) -> list[str]:
    arvore = ast.parse(caminho.read_text(encoding="utf-8"))
    docs = set()
    for no in ast.walk(arvore):
        if isinstance(no, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and no.body:
            primeiro = no.body[0]
            if isinstance(primeiro, ast.Expr) and isinstance(primeiro.value, ast.Constant):
                docs.add(id(primeiro.value))
    return [n.value for n in ast.walk(arvore)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs and " " in n.value]


def _strings_ts(texto: str) -> list[str]:
    texto = re.sub(r"/\*.*?\*/", "", texto, flags=re.S)
    texto = re.sub(r"(?m)^\s*//.*$", "", texto)
    texto = re.sub(r"\s//[^\"'`\n]*$", "", texto, flags=re.M)
    texto = re.sub(r"\$\{[^{}]*(\{[^{}]*\}[^{}]*)*\}", " ", texto)  # ${expressão} não é texto
    texto = re.sub(r'\bautor: "[^"\n]*"', " ", texto)  # autor da foto é nome de terceiro, como o nome da fonte
    lits = re.findall(r'"((?:[^"\\\n]|\\.)*)"|`((?:[^`\\]|\\.)*)`|\'((?:[^\'\\\n]|\\.)*)\'', texto)
    return [s for t in lits for s in t if s and " " in s]


def _strings_html(texto: str) -> list[str]:
    texto = re.sub(r"<!--.*?-->", "", texto, flags=re.S)
    return [s.strip() for s in re.findall(r">([^<>]+)<", texto) if s.strip()] + re.findall(r'(?:content|aria-label|title|alt)="([^"]+)"', texto)


def _textos() -> list[tuple[str, str]]:
    out = []
    for p in [*(RAIZ / "observatorio" / "analysis").glob("*.py"), RAIZ / "observatorio" / "transform" / "plantao.py",
              RAIZ / "observatorio" / "export.py"]:
        out += [(p.name, s) for s in _strings_py(p)]
    for ts in sorted((RAIZ / "web" / "src").rglob("*.ts")):
        out += [(ts.name, s) for s in _strings_ts(ts.read_text(encoding="utf-8"))]
    out += [("index.html", s) for s in _strings_html((RAIZ / "web" / "index.html").read_text(encoding="utf-8"))]
    # texto próprio dos dados curados; título de notícia, versão oficial e nome de veículo são de terceiros
    for nome, campos in (("atos.json", ("titulo", "resumo", "impacto")), ("incidentes_notaveis.json", ("titulo", "resumo", "afetados_descricao"))):
        for item in json.loads((RAIZ / "data" / "curated" / nome).read_text(encoding="utf-8")):
            out += [(nome, item[c]) for c in campos if isinstance(item.get(c), str)]
    # capítulos curtos: todo texto, menos endereço, nome de fonte e chaves internas
    def _todas(v, chave=""):
        if isinstance(v, str):
            return [] if chave in {"url", "nome", "veiculo", "id", "foto", "cor", "papel"} else [v]
        if isinstance(v, dict):
            return [s for k, x in v.items() for s in _todas(x, k if k != "nome" or "url" in v else "")]
        if isinstance(v, list):
            return [s for x in v for s in _todas(x, chave)]
        return []
    for nome in ("servicos.json", "canais.json", "protestos.json"):
        out += [(nome, s) for s in _todas(json.loads((RAIZ / "data" / "curated" / nome).read_text(encoding="utf-8")))]
    return out


def test_ha_texto_para_ler():
    assert len(_textos()) > 200


@pytest.mark.parametrize("padrao", PADROES, ids=[p.pattern for p in PADROES])
def test_texto_do_site_sem_ausencia_nem_bastidor(padrao):
    achados = [f"{arq}: {s[:120]}" for arq, s in _textos() if padrao.search(s)]
    assert not achados, "\n".join(achados)
