"""Testes da etapa 4: regras da view, JSON de tela e geração do HTML."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from compiler.compilador import BlocoInvalido, conectar_somente_leitura
from grammar.validar_bloco import validar
from render.gerar_html import gerar_html
from render.montar_tela import montar_tela

RAIZ = Path(__file__).resolve().parent.parent
EXEMPLOS = sorted((RAIZ / "grammar" / "exemplos").glob("*.json"))

CONSULTAS = {
    "total": {"metricas": ["faturamento", "meta_faturamento"]},
    "por_filial": {"metricas": ["faturamento", "meta_faturamento"], "dimensoes": ["regiao", "filial"]},
    "mensal": {"metricas": ["faturamento"], "dimensoes": ["filial", "mes"]},
}


@pytest.fixture(scope="module")
def ro(caminho_db, cat):
    c = conectar_somente_leitura(caminho_db, cat)
    yield c
    c.close()


def bloco_com(*widgets) -> dict:
    return {"versao": 1, "titulo": "Teste", "consultas": CONSULTAS, "view": {"widgets": list(widgets)}}


def msgs(erros) -> str:
    return "\n".join(str(e) for e in erros)


# ---------------------------------------------------------------- regras da view
def test_view_valida(cat):
    b = bloco_com(
        {"tipo": "kpi", "consulta": "total", "metrica": "faturamento", "comparar_com": "meta_faturamento"},
        {"tipo": "barras", "consulta": "por_filial", "eixo": "filial",
         "series": ["faturamento", "meta_faturamento"], "cor_por": "regiao"},
        {"tipo": "linhas", "consulta": "mensal", "eixo": "mes", "series": ["faturamento"], "quebra": "filial"},
        {"tipo": "tabela", "consulta": "por_filial", "colunas": ["filial", "faturamento"]})
    assert validar(b, cat) == []


def test_widget_com_tipo_desconhecido_e_barrado_pelo_schema(cat):
    erros = validar(bloco_com({"tipo": "pizza", "consulta": "total"}), cat)
    assert erros and erros[0].camada == "estrutura"


def test_consulta_inexistente_com_sugestao(cat):
    erros = validar(bloco_com({"tipo": "tabela", "consulta": "por_filia"}), cat)
    assert len(erros) == 1 and "por_filial" in erros[0].mensagem


def test_kpi_exige_consulta_de_uma_linha(cat):
    erros = validar(bloco_com({"tipo": "kpi", "consulta": "por_filial", "metrica": "faturamento"}), cat)
    assert len(erros) == 1 and "único número" in erros[0].mensagem


def test_grafico_so_usa_campos_da_consulta(cat):
    erros = validar(bloco_com({"tipo": "barras", "consulta": "por_filial", "eixo": "filial",
                               "series": ["ticket_medio"], "cor_por": "regiao"}), cat)
    assert len(erros) == 1 and erros[0].caminho == "view.widgets[0].series[0]"


def test_grafico_nao_pode_ter_dimensao_sobrando(cat):
    # por_filial tem regiao e filial; um gráfico só por filial repetiria categorias
    erros = validar(bloco_com({"tipo": "barras", "consulta": "por_filial", "eixo": "filial",
                               "series": ["faturamento"]}), cat)
    assert len(erros) == 1 and "regiao" in erros[0].mensagem


def test_quebra_exige_uma_serie(cat):
    erros = validar(bloco_com({"tipo": "linhas", "consulta": "mensal", "eixo": "mes",
                               "series": ["faturamento"], "quebra": "filial"}), cat)
    assert erros == []
    b = bloco_com({"tipo": "barras", "consulta": "por_filial", "eixo": "filial", "quebra": "regiao",
                   "series": ["faturamento", "meta_faturamento"]})
    assert any(e.caminho.endswith(".quebra") for e in validar(b, cat))


def test_linhas_exige_eixo_de_tempo(cat):
    erros = validar(bloco_com({"tipo": "linhas", "consulta": "mensal", "eixo": "filial",
                               "series": ["faturamento"], "quebra": "mes"}), cat)
    assert len(erros) == 1 and "tempo" in erros[0].mensagem


def test_ficha_rolo_exige_codigo_e_rendimento(cat):
    b = {"versao": 1, "titulo": "Teste",
         "consultas": {"r": {"metricas": ["metros_em_estoque"], "dimensoes": ["grupo_venda"]}},
         "view": {"widgets": [{"tipo": "ficha_rolo", "consulta": "r"}]}}
    texto = msgs(validar(b, cat))
    assert "codigo_rolo" in texto and "rendimento_medio" in texto


# ---------------------------------------------------------------- JSON de tela
def test_tela_tem_dados_ligados_e_padroes(ro, cat):
    b = bloco_com({"tipo": "kpi", "consulta": "total", "metrica": "faturamento"},
                  {"tipo": "tabela", "consulta": "por_filial"})
    tela = montar_tela(b, ro, cat)
    kpi, tabela = tela["widgets"]
    assert kpi["titulo"] == "Faturamento" and kpi["largura"] == 1           # padrões do servidor
    assert tabela["largura"] == 4 and len(tabela["dados"]["linhas"]) == 5   # 5 filiais
    assert "sql" not in json.dumps(tela)                                     # o front não recebe SQL


def test_sem_view_cada_consulta_vira_tabela(ro, cat):
    b = {"versao": 1, "titulo": "Sem view", "consultas": CONSULTAS}
    tela = montar_tela(b, ro, cat)
    assert [w["tipo"] for w in tela["widgets"]] == ["tabela"] * 3


def test_view_invalida_nao_monta_tela(ro, cat):
    with pytest.raises(BlocoInvalido):
        montar_tela(bloco_com({"tipo": "kpi", "consulta": "mensal", "metrica": "faturamento"}), ro, cat)


@pytest.mark.parametrize("arquivo", EXEMPLOS, ids=lambda p: p.name)
def test_exemplos_geram_html(arquivo, ro, cat):
    tela = montar_tela(json.loads(arquivo.read_text(encoding="utf-8")), ro, cat)
    pagina = gerar_html(tela)
    assert "__TELA_JSON__" not in pagina and "__TITULO__" not in pagina
    # o JSON embutido é recuperável e igual ao da tela
    inicio = pagina.index('type="application/json">') + len('type="application/json">')
    embutido = pagina[inicio:pagina.index("</script>", inicio)].replace("<\\/", "</")
    assert json.loads(embutido) == json.loads(json.dumps(tela, ensure_ascii=False))


def test_texto_com_fechamento_de_script_nao_quebra_a_pagina(ro, cat):
    b = {"versao": 1, "titulo": "</script><b>x</b>", "consultas": {"t": {"metricas": ["faturamento"]}}}
    pagina = gerar_html(montar_tela(b, ro, cat))
    assert pagina.count("</script>") == 2  # só os dois fechamentos legítimos
