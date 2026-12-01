"""Testes da gramática (etapa 2). Rodar na raiz:  python -m pytest -q"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from grammar.gerar_schema import DESTINO, gerar
from grammar.validar_bloco import validar
from semantic.catalogo import Catalogo

RAIZ = Path(__file__).resolve().parent.parent
EXEMPLOS = sorted((RAIZ / "grammar" / "exemplos").glob("*.json"))


def bloco(**consulta) -> dict:
    return {"versao": 1, "titulo": "Teste", "consultas": {"c": consulta}}


def mensagens(erros) -> str:
    return "\n".join(str(e) for e in erros)


# ---------------------------------------------------------------- sanidade
def test_schema_gerado_esta_em_dia_com_o_catalogo(cat):
    assert json.loads(DESTINO.read_text(encoding="utf-8")) == gerar(cat), \
        "rode: python -m grammar.gerar_schema"


@pytest.mark.parametrize("arquivo", EXEMPLOS, ids=lambda p: p.name)
def test_exemplos_sao_validos(arquivo, cat):
    erros = validar(json.loads(arquivo.read_text(encoding="utf-8")), cat)
    assert erros == [], mensagens(erros)


# ---------------------------------------------------------------- camada 1: estrutura
def test_metrica_inventada_e_barrada_pelo_schema(cat):
    erros = validar(bloco(metricas=["lucro_liquido"]), cat)
    assert erros and erros[0].camada == "estrutura"
    assert "lucro_liquido" in mensagens(erros)


def test_campo_desconhecido_e_barrado(cat):
    erros = validar(bloco(metricas=["faturamento"], sql="SELECT * FROM venda"), cat)
    assert erros and erros[0].camada == "estrutura"
    assert "sql" in mensagens(erros)


def test_filtro_em_sem_lista_de_valores(cat):
    erros = validar(bloco(metricas=["faturamento"],
                          filtros=[{"dimensao": "regiao", "operador": "em", "valor": "Sul"}]), cat)
    assert erros and erros[0].camada == "estrutura"


# ---------------------------------------------------------------- camada 2: semântica
def test_dimensao_incompativel_com_o_fato(cat):
    erros = validar(bloco(metricas=["saldo_vencido"], dimensoes=["categoria"]), cat)
    assert len(erros) == 1 and erros[0].camada == "semantica"
    assert "titulos" in erros[0].mensagem and "faixa_atraso" in erros[0].mensagem  # sugere as aceitas


def test_filtro_tambem_precisa_ser_compativel(cat):
    erros = validar(bloco(metricas=["meta_faturamento"],
                          filtros=[{"dimensao": "vendedor", "operador": "igual", "valor": "Mariana Lopes"}]), cat)
    assert len(erros) == 1 and erros[0].caminho == "consultas.c.filtros[0].dimensao"


def test_metricas_de_fatos_diferentes_exigem_dimensoes_comuns(cat):
    # faturamento aceita vendedor, meta não: a combinação fica proibida
    erros = validar(bloco(metricas=["faturamento", "meta_faturamento"], dimensoes=["vendedor"]), cat)
    assert len(erros) == 1 and "metas" in erros[0].mensagem


def test_meta_nao_aceita_granularidade_diaria(cat):
    erros = validar(bloco(metricas=["meta_faturamento"], dimensoes=["dia"]), cat)
    assert len(erros) == 1 and "granularidade" in erros[0].mensagem


def test_preco_medio_exige_unidade_de_venda(cat):
    # R$/metro e R$/kg não se misturam
    erros = validar(bloco(metricas=["preco_medio_unitario"], dimensoes=["filial"]), cat)
    assert len(erros) == 1 and "unidade_venda" in erros[0].mensagem


def test_modalidade_nao_existe_no_cabecalho_da_venda(cat):
    # atacado/varejo é por item: faturamento (grão pedido) não abre por modalidade; receita_itens sim
    erros = validar(bloco(metricas=["faturamento"], dimensoes=["modalidade"]), cat)
    assert len(erros) == 1 and "receita_itens" not in erros[0].mensagem and "vendas" in erros[0].mensagem
    assert validar(bloco(metricas=["receita_itens"], dimensoes=["modalidade"]), cat) == []


def test_compras_nao_abrem_por_modalidade_de_venda(cat):
    # modalidade (atacado/varejo) é do item de venda; a entrada do rolo não sabe como ele será vendido
    erros = validar(bloco(metricas=["valor_compras"], dimensoes=["modalidade"]), cat)
    assert len(erros) == 1 and "compras" in erros[0].mensagem
    # já a qualidade é digitada na entrada: compras por qualidade é válido
    assert validar(bloco(metricas=["valor_compras"], dimensoes=["qualidade"]), cat) == []


def test_valor_de_filtro_fora_do_dominio_com_sugestao(cat):
    erros = validar(bloco(metricas=["faturamento"],
                          filtros=[{"dimensao": "regiao", "operador": "igual", "valor": "Centro Oeste"}]), cat)
    assert len(erros) == 1 and "Centro-Oeste" in erros[0].mensagem


def test_formato_de_valor_de_tempo(cat):
    erros = validar(bloco(metricas=["faturamento"],
                          filtros=[{"dimensao": "mes", "operador": "igual", "valor": "11/2026"}]), cat)
    assert len(erros) == 1 and "AAAA-MM" in erros[0].mensagem


def test_operador_de_ordem_so_para_tempo(cat):
    erros = validar(bloco(metricas=["faturamento"],
                          filtros=[{"dimensao": "filial", "operador": "maior", "valor": "A"}]), cat)
    assert len(erros) == 1 and erros[0].caminho.endswith(".operador")


def test_ordenacao_por_campo_fora_da_consulta(cat):
    erros = validar(bloco(metricas=["faturamento"], dimensoes=["filial"],
                          ordenacao=[{"campo": "faturamneto"}]), cat)
    assert len(erros) == 1 and "faturamento" in erros[0].mensagem  # sugestão de correção


def test_periodo_absoluto_invertido(cat):
    erros = validar(bloco(metricas=["faturamento"],
                          periodo={"tipo": "absoluto", "de": "2026-06-01", "ate": "2026-01-01"}), cat)
    assert len(erros) == 1 and erros[0].caminho == "consultas.c.periodo"


def test_erros_apontam_a_consulta_certa_num_bloco_com_varias(cat):
    b = json.loads(EXEMPLOS[2].read_text(encoding="utf-8"))
    b = copy.deepcopy(b)
    b["consultas"]["aging"]["dimensoes"].append("categoria")
    erros = validar(b, cat)
    # o erro da consulta aponta o lugar exato; a view também reclama (o gráfico não usa a dimensão nova)
    assert [e.caminho for e in erros] == ["consultas.aging.dimensoes[2]", "view.widgets[4]"]
