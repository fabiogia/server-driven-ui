"""Confere as regras de negócio (db/verificar_dados.py) num banco recém-gerado (fixture `con`)."""

from __future__ import annotations

import pytest

from db import gerar_dados
from db.verificar_dados import VERIFICACOES, verificar, verificar_trava_da_etiqueta


@pytest.fixture(scope="module")
def violacoes(con):
    return verificar(con)


@pytest.mark.parametrize("regra", list(VERIFICACOES))
def test_regra_de_negocio(violacoes, regra):
    assert violacoes[regra] == 0


def test_entrada_editavel_ate_imprimir_a_etiqueta(con):
    editou, bloqueou = verificar_trava_da_etiqueta(con)
    assert editou, "rolo sem etiqueta impressa deveria aceitar edição"
    assert bloqueou, "rolo com etiqueta impressa deveria recusar edição (trigger)"


def test_conversoes_inteiras_do_exemplo_do_negocio():
    # 120 g/m² e 1,50 m -> rendimento 5,556 m/kg; 1 kg = 5,56 m
    assert round(gerar_dados.rendimento(120, 150), 3) == 5.556
    assert gerar_dados.cm_de_g(1000, 120, 150) == 556
    assert gerar_dados.g_de_cm(556, 120, 150) == 1001  # arredondado ao grama


def test_varejo_e_atacado_mais_10_por_cento_em_centavos():
    assert gerar_dados.preco_varejo(38.75) == 42.63   # 42,625 -> 42,63 (sem erro de ponto flutuante)
    assert gerar_dados.preco_varejo(10.00) == 11.00
