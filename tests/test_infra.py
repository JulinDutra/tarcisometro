"""Peças de infraestrutura: cliente HTTP, limites, cache, banco e gravação de arquivos. Sem rede."""

from __future__ import annotations

import json

import duckdb
import httpx
import pytest

from api.app import CacheTTL, LimitePorIP
from observatorio import arquivos, config, http, storage


class Relogio:
    def __init__(self) -> None:
        self.t = 1000.0
        self.dormiu: list[float] = []

    def __call__(self) -> float:
        return self.t

    def dormir(self, s: float) -> None:
        self.dormiu.append(s)
        self.t += s


# --- HTTP -------------------------------------------------------------------------------------

def test_limitador_espera_so_no_mesmo_host():
    r = Relogio()
    lim = http.Limitador(lambda: 2.0, relogio=r, dormir=r.dormir)
    lim.esperar("a.com")
    lim.esperar("b.com")
    assert r.dormiu == []
    lim.esperar("a.com")
    assert r.dormiu == [2.0]


def _cliente(handler, dormir=lambda s: None) -> http.Cliente:
    return http.Cliente(transporte=httpx.MockTransport(handler), limitador=http.Limitador(lambda: 0.0),
                        dormir=dormir)


def test_cliente_tenta_de_novo_e_guarda_bronze(tmp_path):
    respostas = iter([httpx.Response(503), httpx.Response(200, content=b'{"ok": 1}')])
    esperas: list[float] = []
    with _cliente(lambda req: next(respostas), dormir=esperas.append) as c:
        r = c.fetch("https://fonte.test/x", tmp_path / "x.json")
    assert r.status == 200 and r.json() == {"ok": 1} and esperas == [2]
    meta = json.loads((tmp_path / "x.json.meta").read_text(encoding="utf-8"))
    assert meta["bytes"] == 9 and meta["requested_url"] == "https://fonte.test/x"
    with _cliente(lambda req: pytest.fail("leu da rede")) as c:
        assert c.fetch("https://fonte.test/x", tmp_path / "x.json").from_cache


def test_cliente_nao_insiste_em_erro_definitivo_nem_guarda_cookie():
    vistos: list[str | None] = []

    def handler(req: httpx.Request) -> httpx.Response:
        vistos.append(req.headers.get("cookie"))
        return httpx.Response(404, headers={"set-cookie": "sessao=1; Path=/"})

    with _cliente(handler) as c:
        assert c.fetch("https://fonte.test/a").status == 404
        assert c.fetch("https://fonte.test/b").status == 404
    assert vistos == [None, None]


def test_cliente_fechado_ao_sair_do_with():
    with _cliente(lambda req: httpx.Response(200)) as c:
        pass
    with pytest.raises(RuntimeError):
        c.fetch("https://fonte.test/x")


# --- API: limite e cache ------------------------------------------------------------------------

def test_limite_por_ip_libera_depois_da_janela_e_esquece_ip_parado():
    r = Relogio()
    lim = LimitePorIP(limite=2, janela_s=60, relogio=r)
    assert lim.permite("1.1.1.1") and lim.permite("1.1.1.1") and not lim.permite("1.1.1.1")
    assert lim.permite("2.2.2.2")
    r.t += 61
    assert lim.permite("1.1.1.1")
    assert set(lim._hits) == {"1.1.1.1"}


def test_cache_ttl_serve_o_ultimo_valor_bom_quando_a_fonte_falha():
    r = Relogio()
    cache = CacheTTL(60, relogio=r)
    assert cache.obter(lambda: 1) == 1
    assert cache.obter(lambda: 2) == 1
    r.t += 61

    def falha():
        raise OSError("fora do ar")

    assert cache.obter(falha) == 1
    with pytest.raises(OSError):
        CacheTTL(60, relogio=r).obter(falha)


# --- banco e arquivos -------------------------------------------------------------------------

@pytest.mark.parametrize("nome", ["x; drop table y", "Tabela", "a-b", ""])
def test_nome_de_tabela_fora_do_padrao_e_recusado(nome):
    with pytest.raises(ValueError):
        storage.ident(nome)


def test_connect_espera_o_outro_escritor(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "WAREHOUSE", tmp_path / "w.duckdb")
    monkeypatch.setattr(config, "ensure_dirs", lambda: None)
    real, chamadas = duckdb.connect, []

    def ocupado_uma_vez(*a, **k):
        chamadas.append(1)
        if len(chamadas) == 1:
            raise duckdb.IOException("Could not set lock on file")
        return real(*a, **k)

    monkeypatch.setattr(storage.duckdb, "connect", ocupado_uma_vez)
    with storage.connect(tentativas=2, espera_s=0) as con:
        assert con.execute("SELECT 1").fetchone() == (1,)
    assert len(chamadas) == 2


def test_gravacao_atomica_nao_deixa_temporario(tmp_path):
    destino = tmp_path / "a" / "b.json"
    arquivos.gravar_atomico(destino, '{"v": 1}')
    arquivos.gravar_atomico(destino, '{"v": 2}')
    assert arquivos.ler_json(destino) == {"v": 2}
    assert [p.name for p in destino.parent.iterdir()] == ["b.json"]
