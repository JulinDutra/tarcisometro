"""Bases curadas (data/curated/*.json): atos do governo, incidentes notáveis e estatísticas.

Cada item passa por validação de esquema. Item sem fonte não entra no site.
Os problemas encontrados vão para quality.checks, que a página de metodologia publica.
"""

from __future__ import annotations

import json
from datetime import date
from typing import Literal

import pandas as pd
from pydantic import BaseModel, Field, HttpUrl, ValidationError, field_validator

from .. import config, storage

SOURCE = "curated"


class Fonte(BaseModel):
    url: HttpUrl
    veiculo: str
    titulo: str = ""
    publicado: str = ""


class Numero(BaseModel):
    rotulo: str
    valor: float
    unidade: str
    fonte_url: HttpUrl


class Ato(BaseModel):
    id: str
    data: date
    data_precisao: Literal["dia", "mes"] = "dia"
    titulo: str
    categoria: str
    tipo: str
    resumo: str
    impacto: str = ""
    numeros: list[Numero] = Field(default_factory=list)
    contraponto: str = ""
    contraponto_url: str = ""
    status: str = ""
    fontes: list[Fonte] = Field(min_length=1)
    confianca: Literal["alta", "media"]


class Incidente(BaseModel):
    id: str
    data: date
    hora_inicio: str = ""
    duracao_min: float | None = None
    dominio: Literal["trilhos", "agua"]
    linhas: list[str] = Field(default_factory=list)
    operador: str = ""
    tipo: str
    titulo: str
    resumo: str
    afetados: float | None = None
    afetados_descricao: str = ""
    feridos: float | None = None
    mortos: float | None = None
    resposta_oficial: str = ""
    fontes: list[Fonte] = Field(min_length=1)
    confianca: Literal["alta", "media"]

    @field_validator("linhas", mode="before")
    @classmethod
    def _linhas_str(cls, v):
        return [str(x) for x in (v or [])]


class Comparacao(BaseModel):
    periodo_inicio: str
    periodo_fim: str
    valor: float | None = None


class Estatistica(BaseModel):
    id: str
    periodo_inicio: str
    periodo_fim: str
    linhas: list[str] | str = Field(default_factory=list)
    metrica: str
    valor: float
    unidade: str
    comparacao: Comparacao | None = None
    fonte_url: HttpUrl
    veiculo: str = ""
    nota: str = ""


class NumeroImprensa(BaseModel):
    """Número sem série oficial aberta: vem de veículo de imprensa que cita quem o produziu."""
    id: str
    valor: float
    periodo_inicio: date
    periodo_fim: date
    dado_de: str  # "do Anuário...", "da SSP-SP": vem depois de "com dados"
    veiculo: str
    fonte_url: HttpUrl
    publicado: date
    extras: dict[str, float] = Field(default_factory=dict)


ARQUIVOS = {
    "atos": ("atos.json", Ato),
    "incidentes_notaveis": ("incidentes_notaveis.json", Incidente),
    "estatisticas_trilhos": ("estatisticas_trilhos.json", Estatistica),
    "placar_imprensa": ("placar_imprensa.json", NumeroImprensa),
}


def load(nome: str, registrar: bool = True) -> list[dict]:
    """Valida o arquivo curado. Com registrar=False não grava checagens (leitura de novo no export)."""
    log = storage.log_quality if registrar else (lambda *a: None)
    arquivo, modelo = ARQUIVOS[nome]
    path = config.CURATED / arquivo
    if not path.exists():
        log(SOURCE, f"{nome}_arquivo", False, f"{arquivo} ainda não existe")
        return []
    bruto = json.loads(path.read_text(encoding="utf-8"))
    ok, ids, fonte_unica = [], set(), []
    for i, item in enumerate(bruto):
        try:
            obj = modelo.model_validate(item)
        except ValidationError as exc:
            log(SOURCE, f"{nome}_esquema", False, f"item {i} ({item.get('id', '?')}): {exc.errors()[0]['msg']}")
            continue
        if obj.id in ids:
            log(SOURCE, f"{nome}_id_duplicado", False, obj.id)
            continue
        ids.add(obj.id)
        if hasattr(obj, "fontes") and len(obj.fontes) < 2:
            fonte_unica.append(obj.id)
        ok.append(obj.model_dump(mode="json"))
    log(SOURCE, f"{nome}_validos", True, f"{len(ok)} de {len(bruto)} itens válidos")
    if hasattr(modelo, "model_fields") and "fontes" in modelo.model_fields:
        log(SOURCE, f"{nome}_duas_fontes", not fonte_unica,
            f"{len(ok) - len(fonte_unica)} de {len(ok)} itens têm duas fontes ou mais"
            + (f". Com uma fonte só: {', '.join(fonte_unica[:5])}{'…' if len(fonte_unica) > 5 else ''}" if fonte_unica else ""))
    return ok


def transform() -> dict[str, list[dict]]:
    storage.reset_quality(SOURCE)
    out = {nome: load(nome) for nome in ARQUIVOS}
    if out["atos"]:
        df = pd.DataFrame(out["atos"])
        df["n_fontes"] = df["fontes"].map(len)
        storage.write(df.drop(columns=["fontes", "numeros"]), "silver", "atos")
    if out["incidentes_notaveis"]:
        df = pd.DataFrame(out["incidentes_notaveis"])
        df["linhas"] = df["linhas"].map(lambda xs: ",".join(xs))
        storage.write(df.drop(columns=["fontes"]), "silver", "incidentes_notaveis")
    return out
