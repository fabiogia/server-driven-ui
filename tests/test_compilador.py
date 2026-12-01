"""Testes do compilador (etapa 3). Os resultados são conferidos contra SQL escrito à mão."""

from __future__ import annotations

import json
import sqlite3
from datetime import date
from pathlib import Path

import pytest

from compiler.compilador import (BlocoInvalido, compilar, conectar_somente_leitura, executar,
                                 intervalo_do_periodo)

RAIZ = Path(__file__).resolve().parent.parent
EXEMPLOS = sorted((RAIZ / "grammar" / "exemplos").glob("*.json"))
REF = date(2026, 12, 1)


@pytest.fixture(scope="module")
def ro(caminho_db, cat):
    c = conectar_somente_leitura(caminho_db, cat)
    yield c
    c.close()


def bloco(**consulta) -> dict:
    return {"versao": 1, "titulo": "Teste", "consultas": {"c": consulta}}


def rodar(ro, cat, **consulta) -> dict:
    return executar(bloco(**consulta), ro, cat)["resultados"]["c"]


def como_dict(res) -> list[dict]:
    nomes = [c["nome"] for c in res["colunas"]]
    return [dict(zip(nomes, l)) for l in res["linhas"]]


# ---------------------------------------------------------------- período
@pytest.mark.parametrize("periodo, esperado", [
    ({"tipo": "relativo", "unidade": "mes", "quantidade": 6}, ("2026-06-01", "2026-11-30")),
    ({"tipo": "relativo", "unidade": "mes", "quantidade": 1, "incluir_atual": True}, ("2026-12-01", "2026-12-31")),
    ({"tipo": "relativo", "unidade": "mes", "quantidade": 12}, ("2025-12-01", "2026-11-30")),
    ({"tipo": "relativo", "unidade": "dia", "quantidade": 7}, ("2026-11-24", "2026-11-30")),
    ({"tipo": "relativo", "unidade": "ano", "quantidade": 1}, ("2025-01-01", "2025-12-31")),
    ({"tipo": "relativo", "unidade": "ano", "quantidade": 2, "incluir_atual": True}, ("2025-01-01", "2026-12-31")),
    ({"tipo": "absoluto", "de": "2026-01-01", "ate": "2026-03-31"}, ("2026-01-01", "2026-03-31")),
])
def test_intervalo_do_periodo(periodo, esperado):
    de, ate = intervalo_do_periodo(periodo, REF)
    assert (de.isoformat(), ate.isoformat()) == esperado


# ---------------------------------------------------------------- exemplos
@pytest.mark.parametrize("arquivo", EXEMPLOS, ids=lambda p: p.name)
def test_exemplos_executam(arquivo, ro, cat):
    saida = executar(json.loads(arquivo.read_text(encoding="utf-8")), ro, cat)
    for res in saida["resultados"].values():
        assert res["linhas"], f"{res['consulta']} voltou vazio"
        assert len(res["colunas"]) == len(res["linhas"][0])


# ---------------------------------------------------------------- resultados conferidos à mão
def test_faturamento_total_bate_com_sql_manual(ro, cat, con):
    res = rodar(ro, cat, metricas=["faturamento"])
    manual = con.execute("SELECT ROUND(SUM(valor_total), 2) FROM venda WHERE status = 'FATURADA'").fetchone()[0]
    assert res["linhas"] == [[manual]]


def test_receita_por_modalidade_soma_o_faturamento(ro, cat):
    total = rodar(ro, cat, metricas=["faturamento"])["linhas"][0][0]
    por_mod = rodar(ro, cat, metricas=["receita_itens"], dimensoes=["modalidade"])
    assert {l[0] for l in por_mod["linhas"]} == {"ATACADO", "VAREJO"}
    assert sum(l[1] for l in por_mod["linhas"]) == pytest.approx(total, abs=0.02)


def test_faturamento_x_meta_une_fatos_sem_inflar(ro, cat, con):
    res = rodar(ro, cat, metricas=["faturamento", "meta_faturamento"], dimensoes=["filial", "mes"],
                periodo={"tipo": "relativo", "unidade": "mes", "quantidade": 6})
    linhas = como_dict(res)
    assert len(linhas) == 5 * 6  # 5 filiais × 6 meses
    assert res["fatos"] == ["vendas", "metas"]
    for l in linhas[:3]:
        fat = con.execute("""SELECT ROUND(SUM(v.valor_total), 2) FROM venda v JOIN filial f ON f.id = v.filial_id
                             WHERE v.status = 'FATURADA' AND f.nome = ? AND strftime('%Y-%m', v.data_emissao) = ?""",
                          (l["filial"], l["mes"])).fetchone()[0]
        meta = con.execute("""SELECT m.valor_meta FROM meta_venda m JOIN filial f ON f.id = m.filial_id
                              WHERE f.nome = ? AND m.ano_mes = ?""", (l["filial"], l["mes"])).fetchone()[0]
        assert (l["faturamento"], l["meta_faturamento"]) == (fat, meta)


def test_fatos_sem_dimensoes_viram_uma_linha(ro, cat):
    res = rodar(ro, cat, metricas=["faturamento", "meta_faturamento", "valor_compras"],
                periodo={"tipo": "absoluto", "de": "2026-01-01", "ate": "2026-06-30"})
    assert len(res["linhas"]) == 1 and all(v > 0 for v in res["linhas"][0])


def test_estoque_fecha_com_compras_menos_vendas(ro, cat):
    comprado = rodar(ro, cat, metricas=["metros_comprados"])["linhas"][0][0]
    vendido = rodar(ro, cat, metricas=["metros_vendidos"])["linhas"][0][0]
    estoque = rodar(ro, cat, metricas=["metros_em_estoque"])["linhas"][0][0]
    assert comprado == pytest.approx(vendido + estoque, abs=0.01)


def test_filtros_e_periodo(ro, cat, con):
    res = rodar(ro, cat, metricas=["quantidade_vendas"], dimensoes=["regiao"],
                filtros=[{"dimensao": "regiao", "operador": "em", "valores": ["Sul", "Nordeste"]}],
                periodo={"tipo": "absoluto", "de": "2026-03-01", "ate": "2026-03-31"})
    manual = dict(con.execute("""SELECT f.regiao, COUNT(*) FROM venda v JOIN filial f ON f.id = v.filial_id
                                 WHERE v.status = 'FATURADA' AND f.regiao IN ('Sul', 'Nordeste')
                                   AND v.data_emissao BETWEEN '2026-03-01' AND '2026-03-31' GROUP BY 1""").fetchall())
    assert dict(map(tuple, res["linhas"])) == manual


def test_ordenacao_e_limite(ro, cat):
    res = rodar(ro, cat, metricas=["faturamento"], dimensoes=["cliente"],
                ordenacao=[{"campo": "faturamento", "direcao": "desc"}], limite=5)
    valores = [l[1] for l in res["linhas"]]
    assert len(valores) == 5 and valores == sorted(valores, reverse=True) and res["truncado"]


def test_parametro_data_referencia_do_bloco(ro, cat):
    b = bloco(metricas=["saldo_vencido"])
    antes = executar({**b, "parametros": {"data_referencia": "2026-06-01"}}, ro, cat)
    depois = executar({**b, "parametros": {"data_referencia": "2026-12-01"}}, ro, cat)
    assert antes["resultados"]["c"]["parametros"]["data_referencia"] == "2026-06-01"
    assert antes["resultados"]["c"]["linhas"] != depois["resultados"]["c"]["linhas"]


# ---------------------------------------------------------------- segurança
def test_valor_de_filtro_nao_injeta_sql(ro, cat):
    ataque = "x' OR '1'='1"
    res = rodar(ro, cat, metricas=["faturamento"], dimensoes=["cliente"],
                filtros=[{"dimensao": "cliente", "operador": "igual", "valor": ataque}])
    assert res["linhas"] == []                       # tratado como texto literal
    assert ataque not in res["sql"]                  # nunca concatenado
    assert ataque in res["parametros"].values()      # vai como parâmetro


def test_conexao_e_somente_leitura(ro):
    with pytest.raises(sqlite3.OperationalError):
        ro.execute("DELETE FROM venda")


def test_bloco_invalido_nao_compila(cat):
    with pytest.raises(BlocoInvalido) as e:
        compilar(bloco(metricas=["saldo_vencido"], dimensoes=["categoria"]), cat)
    assert "categoria" in str(e.value)
