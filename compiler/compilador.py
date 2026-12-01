"""Compilador: bloco de consulta (JSON) -> SQL parametrizado -> resultado (JSON).

Princípios de segurança (por que a IA nunca escreve SQL):
  1. Todo trecho de SQL vem do CATÁLOGO. Do bloco só saem NOMES (já validados
     contra o catálogo) e VALORES.
  2. Valores entram como parâmetros nomeados (:f0, :periodo_de...), nunca
     concatenados no texto: não há como injetar SQL por um filtro.
  3. A conexão é aberta em modo somente leitura.

Como os fatos são combinados:
  * Métricas de UM fato  -> um SELECT ... GROUP BY.
  * Métricas de VÁRIOS fatos (ex.: faturamento × meta) -> cada fato vira uma CTE
    já agregada pelas mesmas dimensões, e as CTEs são unidas pelas dimensões.
    Nunca se faz JOIN entre tabelas de fatos antes de agregar (isso multiplicaria
    linhas e inflaria os totais).
"""

from __future__ import annotations

import calendar
import sqlite3
import time
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from grammar.validar_bloco import Erro, validar
from semantic.catalogo import RAIZ, Catalogo

LIMITE_MAXIMO = 1000
CASAS = {"moeda": 2, "percentual": 4, "decimal": 3}

OPERADORES_SIMPLES = {
    "igual": "=", "diferente": "<>",
    "maior": ">", "maior_igual": ">=", "menor": "<", "menor_igual": "<=",
}


class BlocoInvalido(Exception):
    def __init__(self, erros: list[Erro]):
        self.erros = erros
        super().__init__("\n".join(str(e) for e in erros))


@dataclass
class ConsultaCompilada:
    id: str
    sql: str
    parametros: dict
    colunas: list[dict]          # [{nome, rotulo, papel: dimensao|metrica, formato|tipo}]
    limite: int
    fatos: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- período
def _soma_meses(d: date, meses: int) -> date:
    total = d.year * 12 + (d.month - 1) + meses
    return date(total // 12, total % 12 + 1, 1)


def _fim_do_mes(d: date) -> date:
    return date(d.year, d.month, calendar.monthrange(d.year, d.month)[1])


def intervalo_do_periodo(periodo: dict, ref: date) -> tuple[date, date]:
    """Converte o período do bloco em [de, ate] (datas inclusivas).

    Relativo, sem incluir o atual: os N meses/anos/dias COMPLETOS antes da data de referência.
    Ex.: ref = 01/12/2026, últimos 6 meses -> 01/06/2026 a 30/11/2026.
    """
    if periodo["tipo"] == "absoluto":
        return date.fromisoformat(periodo["de"]), date.fromisoformat(periodo["ate"])
    n, atual = periodo["quantidade"], periodo.get("incluir_atual", False)
    if periodo["unidade"] == "dia":
        ate = ref if atual else ref - timedelta(days=1)
        return ate - timedelta(days=n - 1), ate
    if periodo["unidade"] == "mes":
        inicio_mes_ref = date(ref.year, ref.month, 1)
        if atual:
            return _soma_meses(inicio_mes_ref, -(n - 1)), _fim_do_mes(ref)
        return _soma_meses(inicio_mes_ref, -n), inicio_mes_ref - timedelta(days=1)
    # ano
    if atual:
        return date(ref.year - (n - 1), 1, 1), date(ref.year, 12, 31)
    return date(ref.year - n, 1, 1), date(ref.year - 1, 12, 31)


# ---------------------------------------------------------------- filtros
def _sql_filtro(expr: str, f: dict, i: int, params: dict) -> str:
    op = f["operador"]
    if op in OPERADORES_SIMPLES:
        params[f"f{i}"] = f["valor"]
        return f"{expr} {OPERADORES_SIMPLES[op]} :f{i}"
    if op == "contem":
        params[f"f{i}"] = str(f["valor"])
        return f"instr(lower({expr}), lower(:f{i})) > 0"
    if op in ("em", "nao_em"):
        nomes = []
        for j, v in enumerate(f["valores"]):
            params[f"f{i}_{j}"] = v
            nomes.append(f":f{i}_{j}")
        return f"{expr} {'IN' if op == 'em' else 'NOT IN'} ({', '.join(nomes)})"
    if op == "entre":
        params[f"f{i}_de"], params[f"f{i}_ate"] = f["de"], f["ate"]
        return f"{expr} BETWEEN :f{i}_de AND :f{i}_ate"
    raise ValueError(f"operador desconhecido: {op}")  # o schema já impede


# ---------------------------------------------------------------- SQL de um fato
def _sql_do_fato(cat: Catalogo, fato: str, metricas: list[str], dimensoes: list[str],
                 consulta: dict, params: dict, tem_periodo: bool) -> str:
    f = cat.fatos[fato]
    no_fato = lambda s: cat.sql_no_fato(s, fato)  # noqa: E731

    selecao = [f'{no_fato(cat.dimensoes[d]["sql"])} AS "{d}"' for d in dimensoes]
    selecao += [f'{no_fato(cat.metricas[m]["sql"])} AS "{m}"' for m in metricas]

    where = []
    if f.get("filtro_fixo"):
        where.append(no_fato(f["filtro_fixo"]))
    for i, filtro in enumerate(consulta.get("filtros", [])):
        where.append(_sql_filtro(no_fato(cat.dimensoes[filtro["dimensao"]]["sql"]), filtro, i, params))
    if tem_periodo:
        where.append(f"{f['data']} BETWEEN :periodo_de AND :periodo_ate")

    joins = cat.montar_joins(f["tabela"], selecao + where)
    sql = f"SELECT {', '.join(selecao)}\nFROM {f['tabela']}"
    if joins:
        sql += "\n" + joins
    if where:
        sql += "\nWHERE " + "\n  AND ".join(f"({w})" for w in where)
    if dimensoes:
        sql += "\nGROUP BY " + ", ".join(str(i) for i in range(1, len(dimensoes) + 1))
    return sql


def _ordem_e_limite(consulta: dict, dimensoes: list[str]) -> tuple[str, int]:
    ordem = consulta.get("ordenacao") or [{"campo": d, "direcao": "asc"} for d in dimensoes]
    sql = ""
    if ordem:
        sql = "\nORDER BY " + ", ".join(f'"{o["campo"]}" {o.get("direcao", "desc").upper()}' for o in ordem)
    limite = min(consulta.get("limite", LIMITE_MAXIMO), LIMITE_MAXIMO)
    return sql + "\nLIMIT :limite_mais_um", limite


# ---------------------------------------------------------------- compilação
def compilar_consulta(cid: str, consulta: dict, cat: Catalogo, ref: date) -> ConsultaCompilada:
    metricas = consulta["metricas"]
    dimensoes = consulta.get("dimensoes", [])
    fatos = list(dict.fromkeys(cat.metricas[m]["fato"] for m in metricas))
    params: dict = {"data_referencia": ref.isoformat()}

    tem_periodo = "periodo" in consulta
    if tem_periodo:
        de, ate = intervalo_do_periodo(consulta["periodo"], ref)
        params["periodo_de"], params["periodo_ate"] = de.isoformat(), ate.isoformat()

    por_fato = {f: [m for m in metricas if cat.metricas[m]["fato"] == f] for f in fatos}
    ordem_sql, limite = _ordem_e_limite(consulta, dimensoes)
    params["limite_mais_um"] = limite + 1  # 1 a mais para saber se o resultado foi cortado

    if len(fatos) == 1:
        sql = _sql_do_fato(cat, fatos[0], metricas, dimensoes, consulta, params, tem_periodo) + ordem_sql
    else:
        ctes = [f'"f_{f}" AS (\n{_sql_do_fato(cat, f, ms, dimensoes, consulta, params, tem_periodo)}\n)'
                for f, ms in por_fato.items()]
        cols_m = [f'"f_{cat.metricas[m]["fato"]}"."{m}" AS "{m}"' for m in metricas]
        if dimensoes:
            lista = ", ".join(f'"{d}"' for d in dimensoes)
            ctes.append('"chaves" AS (\n' + "\nUNION\n".join(f'SELECT {lista} FROM "f_{f}"' for f in fatos) + "\n)")
            cols = [f'k."{d}" AS "{d}"' for d in dimensoes] + cols_m
            juncoes = "\n".join(
                f'LEFT JOIN "f_{f}" ON ' + " AND ".join(f'k."{d}" IS "f_{f}"."{d}"' for d in dimensoes)
                for f in fatos)
            corpo = f'SELECT {", ".join(cols)}\nFROM "chaves" k\n{juncoes}'
        else:  # sem dimensões: cada CTE tem uma única linha
            corpo = f'SELECT {", ".join(cols_m)}\nFROM ' + " CROSS JOIN ".join(f'"f_{f}"' for f in fatos)
        sql = "WITH " + ",\n".join(ctes) + "\n" + corpo + ordem_sql

    colunas = []
    for d in dimensoes:
        dd = cat.dimensoes[d]
        colunas.append({"nome": d, "rotulo": dd["rotulo"], "papel": "dimensao",
                        "tipo": "tempo" if dd.get("tipo") == "tempo" else "texto"})
    for m in metricas:
        mm = cat.metricas[m]
        colunas.append({"nome": m, "rotulo": mm["rotulo"], "papel": "metrica", "formato": mm["formato"]})
    return ConsultaCompilada(cid, sql, params, colunas, limite, fatos)


def compilar(bloco: dict, cat: Catalogo | None = None) -> dict[str, ConsultaCompilada]:
    cat = cat or Catalogo()
    erros = validar(bloco, cat)
    if erros:
        raise BlocoInvalido(erros)
    ref = date.fromisoformat(bloco.get("parametros", {}).get("data_referencia")
                             or cat.parametros["data_referencia"]["padrao"])
    return {cid: compilar_consulta(cid, c, cat, ref) for cid, c in bloco["consultas"].items()}


# ---------------------------------------------------------------- execução
def conectar_somente_leitura(caminho: Path | str | None = None, cat: Catalogo | None = None) -> sqlite3.Connection:
    caminho = Path(caminho) if caminho else RAIZ / (cat or Catalogo()).dados["banco"]
    con = sqlite3.connect(f"{caminho.resolve().as_uri()}?mode=ro", uri=True)
    con.execute("PRAGMA query_only = ON")
    return con


def _arredondar(valor, formato: str):
    if valor is None:
        return None
    if formato == "inteiro":
        return int(round(valor))
    return round(valor, CASAS.get(formato, 6))


def executar_consulta(con: sqlite3.Connection, cc: ConsultaCompilada) -> dict:
    inicio = time.perf_counter()
    linhas = con.execute(cc.sql, cc.parametros).fetchall()
    ms = round((time.perf_counter() - inicio) * 1000, 1)
    truncado = len(linhas) > cc.limite
    linhas = linhas[: cc.limite]
    formatos = [c.get("formato") for c in cc.colunas]
    linhas = [[_arredondar(v, f) if f else v for v, f in zip(l, formatos)] for l in linhas]
    return {"consulta": cc.id, "colunas": cc.colunas, "linhas": linhas, "truncado": truncado,
            "fatos": cc.fatos, "sql": cc.sql, "parametros": cc.parametros, "tempo_ms": ms}


def executar(bloco: dict, con: sqlite3.Connection, cat: Catalogo | None = None) -> dict:
    """Valida, compila e executa todas as consultas do bloco."""
    compiladas = compilar(bloco, cat)
    return {"titulo": bloco["titulo"],
            "resultados": {cid: executar_consulta(con, cc) for cid, cc in compiladas.items()}}
