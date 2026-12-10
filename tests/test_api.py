"""A API responde com os dados exportados e recusa parâmetros fora do padrão."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from api.app import app
from observatorio import config

pytestmark = pytest.mark.skipif(not (config.GOLD / "resumo.json").exists(),
                                reason="rode python -m observatorio tudo antes")
client = TestClient(app)


def test_resumo_e_capitulos():
    assert client.get("/api/resumo").json()["dias_de_mandato"] > 0
    for nome in ("seguranca", "trilhos", "atos", "qualidade"):
        assert client.get(f"/api/capitulos/{nome}").status_code == 200
    assert client.get("/api/capitulos/../../etc").status_code == 404


def test_serie_por_regiao():
    r = client.get("/api/seguranca/serie", params={"regiao": "deinter_6", "agregacao": "ano"})
    assert r.status_code == 200 and r.json()[0]["periodo"] == "2017"
    assert client.get("/api/seguranca/serie", params={"regiao": "x; drop table"}).status_code == 400


def test_episodios_filtra_e_valida():
    r = client.get("/api/trilhos/episodios", params={"linha": "9", "limite": 5})
    assert r.status_code == 200 and all(e["linha"] == "9" for e in r.json())
    assert client.get("/api/trilhos/episodios", params={"linha": "9'--"}).status_code == 422


def test_atos_busca():
    r = client.get("/api/atos", params={"q": "sabesp"})
    assert r.status_code == 200 and r.json()["total"] >= 0
