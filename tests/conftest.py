"""Fixtures compartilhadas: um banco gerado uma única vez por execução dos testes.

Os testes não usam db/erp_tecidos.db (pode estar aberto em outro programa ou
desatualizado): geram um banco novo, com a mesma seed, num diretório temporário.
"""

from __future__ import annotations

import sqlite3

import pytest

from db import gerar_dados
from semantic.catalogo import Catalogo


@pytest.fixture(scope="session")
def caminho_db(tmp_path_factory):
    destino = tmp_path_factory.mktemp("db") / "erp.db"
    gerar_dados.rnd.seed(gerar_dados.SEED)
    gerar_dados.main(destino)
    return destino


@pytest.fixture(scope="session")
def con(caminho_db):
    c = sqlite3.connect(caminho_db)
    yield c
    c.close()


@pytest.fixture(scope="session")
def cat() -> Catalogo:
    return Catalogo()
