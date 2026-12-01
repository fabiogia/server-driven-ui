"""Testes da etapa 5 com um modelo FALSO: o laço gera -> valida -> corrige, sem rede nem chave."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from agent.agente import AgenteFalhou, gerar_bloco
from agent.contexto import montar_instrucoes, schema_para_modelo
from compiler.compilador import conectar_somente_leitura
from render.montar_tela import montar_tela

EXEMPLO = json.loads((Path(__file__).resolve().parent.parent / "grammar" / "exemplos"
                      / "01-faturamento-vs-meta-por-filial.json").read_text(encoding="utf-8"))


class ModeloRoteirizado:
    """Devolve respostas pré-definidas, uma por chamada, e guarda o que recebeu."""

    def __init__(self, *respostas):
        self.respostas = list(respostas)
        self.chamadas = []

    def gerar(self, instrucoes, conversa, schema):
        self.chamadas.append(copy.deepcopy(conversa))
        r = self.respostas.pop(0)
        return r if isinstance(r, str) else json.dumps(r, ensure_ascii=False)


def com_erro_de_nome() -> dict:
    b = copy.deepcopy(EXEMPLO)
    b["consultas"]["totais"]["metricas"][0] = "faturamentos"  # nome inventado
    return b


def test_bloco_valido_de_primeira(cat):
    m = ModeloRoteirizado(EXEMPLO)
    r = gerar_bloco("faturamento x meta por filial", m, cat)
    assert r.bloco == EXEMPLO and len(r.tentativas) == 1 and len(m.chamadas) == 1


def test_corrige_com_a_mensagem_do_validador(cat):
    m = ModeloRoteirizado(com_erro_de_nome(), EXEMPLO)
    r = gerar_bloco("faturamento x meta por filial", m, cat)
    assert len(r.tentativas) == 2 and r.tentativas[0].erros and not r.tentativas[1].erros
    # a 2ª chamada recebeu: pedido, a resposta errada e o pedido de correção com o erro
    segunda = m.chamadas[1]
    assert [c["papel"] for c in segunda] == ["usuario", "modelo", "usuario"]
    assert "consultas.totais.metricas[0]" in segunda[2]["texto"]


def test_erro_semantico_tambem_volta_para_o_modelo(cat):
    b = copy.deepcopy(EXEMPLO)
    b["consultas"]["totais"]["dimensoes"] = ["modalidade"]  # faturamento é por venda; modalidade é do item
    m = ModeloRoteirizado(b, EXEMPLO)
    r = gerar_bloco("x", m, cat)
    assert any("modalidade" in e for e in r.tentativas[0].erros)
    assert "modalidade" in m.chamadas[1][2]["texto"]


def test_resposta_que_nao_e_json(cat):
    m = ModeloRoteirizado("Claro! Aqui está o bloco: {", "```json\n" + json.dumps(EXEMPLO) + "\n```")
    r = gerar_bloco("x", m, cat)
    assert "JSON válido" in r.tentativas[0].erros[0] and r.bloco == EXEMPLO


def test_desiste_depois_do_limite(cat):
    m = ModeloRoteirizado(*[com_erro_de_nome()] * 3)
    with pytest.raises(AgenteFalhou) as exc:
        gerar_bloco("x", m, cat, max_tentativas=3)
    assert len(exc.value.tentativas) == 3 and "faturamentos" in str(exc.value)


def test_bloco_do_agente_vira_tela(cat, caminho_db):
    r = gerar_bloco("x", ModeloRoteirizado(EXEMPLO), cat)
    tela = montar_tela(r.bloco, conectar_somente_leitura(caminho_db, cat), cat)
    assert len(tela["widgets"]) == 6


def test_instrucoes_trazem_todo_o_vocabulario(cat):
    texto = montar_instrucoes(cat)
    for nome in [*cat.metricas, *cat.dimensoes]:
        assert nome in texto
    assert "SQL" in texto and "2026-12-01" in texto


def test_schema_para_o_gemini_sem_palavras_nao_suportadas():
    texto = json.dumps(schema_para_modelo())
    for chave in ('"oneOf"', '"const"', '"$schema"', '"propertyNames"', '"pattern"'):
        assert chave not in texto
    assert '"anyOf"' in texto and '"faturamento"' in texto  # enums de nomes continuam lá
