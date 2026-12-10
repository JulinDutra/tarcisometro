"""Estado entre execuções na nuvem: ida e volta, sem o bronze do plantão, sem caminhos de fora."""

from __future__ import annotations

import io
import tarfile

import pytest

from observatorio import config, estado


@pytest.fixture
def raiz(tmp_path, monkeypatch):
    dados = tmp_path / "data"
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.setattr(config, "BRONZE", dados / "bronze")
    monkeypatch.setattr(config, "SILVER", dados / "silver")
    monkeypatch.setattr(config, "GOLD", dados / "gold")
    monkeypatch.setattr(config, "WAREHOUSE", dados / "warehouse.duckdb")
    monkeypatch.setattr(config, "SITE_DATA", tmp_path / "web" / "public" / "data")
    return tmp_path


def _gravar(raiz, rel: str, texto: str = "x") -> None:
    p = raiz / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(texto, encoding="utf-8")


def test_ida_e_volta_sem_bronze_do_plantao(raiz, tmp_path_factory):
    for rel in ["data/bronze/ssp_mensal/a.csv", "data/bronze/plantao/g1/b.xml.gz", "data/silver/s.parquet",
                "data/gold/g.parquet", "data/warehouse.duckdb", "web/public/data/plantao.json",
                "data/curated/atos.json"]:
        _gravar(raiz, rel, rel)
    arq = tmp_path_factory.mktemp("saida") / "estado.tar.gz"
    assert estado.empacotar(arq) == 5

    for rel in ["data/bronze/ssp_mensal/a.csv", "data/silver/s.parquet", "web/public/data/plantao.json"]:
        (raiz / rel).unlink()
    assert estado.restaurar(arq) == 5
    assert (raiz / "web/public/data/plantao.json").read_text(encoding="utf-8") == "web/public/data/plantao.json"
    assert (raiz / "data/silver/s.parquet").exists()


def test_restaurar_ignora_caminhos_de_fora(raiz, tmp_path_factory):
    arq = tmp_path_factory.mktemp("saida") / "ruim.tar.gz"
    with tarfile.open(arq, "w:gz") as tar:
        for nome in ["data/silver/ok.parquet", "observatorio/config.py", "../fora.txt"]:
            info = tarfile.TarInfo(nome)
            info.size = 2
            tar.addfile(info, io.BytesIO(b"ok"))
    assert estado.restaurar(arq) == 1
    assert (raiz / "data/silver/ok.parquet").exists()
    assert not (raiz / "observatorio/config.py").exists()
