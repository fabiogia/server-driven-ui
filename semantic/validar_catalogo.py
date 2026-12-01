"""Valida o catálogo semântico contra o banco real.

Uso (na raiz do projeto):  python -m semantic.validar_catalogo [caminho_do_banco]

O que é verificado:
  1. Estrutura: campos obrigatórios e formatos conhecidos.
  2. Relacionamentos: as tabelas e colunas existem no banco.
  3. Alcance: quais dimensões cada fato consegue usar (matriz fato x dimensão).
  4. Execução: cada métrica roda sozinha e cada par fato x dimensão compatível roda agrupado.
"""

from __future__ import annotations

import sqlite3
import sys

from semantic.catalogo import ORDEM_GRANULARIDADE, RAIZ, Catalogo

FORMATOS = {"moeda", "percentual", "inteiro", "decimal"}


def main() -> int:
    cat = Catalogo()
    # opcional: caminho de outro banco (ex.: uma cópia gerada para teste)
    con = sqlite3.connect(sys.argv[1] if len(sys.argv) > 1 else RAIZ / cat.dados["banco"])
    params = {k: v["padrao"] for k, v in cat.parametros.items()}
    erros: list[str] = []

    # 1. estrutura -------------------------------------------------------
    vistos: dict[str, str] = {}
    for nf, f in cat.fatos.items():
        for campo in ("tabela", "grao", "data", "metricas"):
            if campo not in f:
                erros.append(f"fato {nf}: falta '{campo}'")
        if f.get("granularidade_tempo", "dia") not in ORDEM_GRANULARIDADE:
            erros.append(f"fato {nf}: granularidade_tempo inválida")
        for nm, m in f["metricas"].items():
            if nm in vistos:
                erros.append(f"métrica '{nm}' duplicada ({vistos[nm]} e {nf})")
            vistos[nm] = nf
            for campo in ("rotulo", "sql", "formato"):
                if campo not in m:
                    erros.append(f"métrica {nf}.{nm}: falta '{campo}'")
            if m.get("formato") not in FORMATOS:
                erros.append(f"métrica {nf}.{nm}: formato '{m.get('formato')}' desconhecido")
            for d in m.get("exige_dimensao_uma_de", []):
                if d not in cat.dimensoes:
                    erros.append(f"métrica {nf}.{nm}: exige dimensão inexistente '{d}'")
    for nd, d in cat.dimensoes.items():
        if nd in vistos:
            erros.append(f"nome '{nd}' usado como métrica e como dimensão")
        if "rotulo" not in d or "sql" not in d:
            erros.append(f"dimensão {nd}: falta 'rotulo' ou 'sql'")
        if d.get("tipo") == "tempo":
            if d.get("granularidade") not in ORDEM_GRANULARIDADE:
                erros.append(f"dimensão {nd}: granularidade inválida")
        elif "tabela" not in d:
            erros.append(f"dimensão {nd}: falta 'tabela'")

    # 2. relacionamentos existem no banco ------------------------------------
    cols = {
        t: {r[1] for r in con.execute(f"PRAGMA table_info({t})")}
        for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }
    for r in cat.dados["relacionamentos"]:
        for lado in ("de", "para"):
            t, c = r[lado].split(".")
            if t not in cols or c not in cols[t]:
                erros.append(f"relacionamento {r}: coluna {t}.{c} não existe no banco")

    # 3. matriz de alcance ----------------------------------------------------
    fatos = list(cat.fatos)
    print("\nDimensões compatíveis por fato (x = pode usar)\n")
    print(f"{'dimensão':<20}" + "".join(f"{f[:12]:>14}" for f in fatos))
    for nd in cat.dimensoes:
        marcas = "".join(f"{'x' if cat.dimensao_compativel(nd, nf)[0] else '.':>14}" for nf in fatos)
        print(f"{nd:<20}{marcas}")

    # 4. execução -------------------------------------------------------------
    print("\nMétricas (valor total no banco)\n")
    n = 0
    for nf, f in cat.fatos.items():
        filtro = cat.sql_no_fato(f["filtro_fixo"], nf) if f.get("filtro_fixo") else None
        for nm, m in f["metricas"].items():
            expr = cat.sql_no_fato(m["sql"], nf)
            try:
                joins = cat.montar_joins(f["tabela"], [expr, filtro or ""])
                sql = f"SELECT {expr} FROM {f['tabela']}\n{joins}\n{'WHERE ' + filtro if filtro else ''}"
                valor = con.execute(sql, params).fetchone()[0]
                n += 1
                print(f"  {nf:<14} {nm:<26} {valor!r:>22}  [{m['formato']}]")
            except Exception as e:  # noqa: BLE001
                erros.append(f"métrica {nf}.{nm} não executou: {e}")

        expr_m = cat.sql_no_fato(next(iter(f["metricas"].values()))["sql"], nf)
        for nd in cat.dimensoes_compativeis(nf):
            expr_d = cat.sql_no_fato(cat.dimensoes[nd]["sql"], nf)
            try:
                joins = cat.montar_joins(f["tabela"], [expr_d, expr_m, filtro or ""])
                sql = (f"SELECT {expr_d} AS d, {expr_m} AS m FROM {f['tabela']}\n{joins}\n"
                       f"{'WHERE ' + filtro if filtro else ''}\nGROUP BY 1 ORDER BY 2 DESC LIMIT 3")
                con.execute(sql, params).fetchall()
                n += 1
            except Exception as e:  # noqa: BLE001
                erros.append(f"fato {nf} x dimensão {nd} não executou: {e}")

    print(f"\n{n} consultas executadas.")
    if erros:
        print(f"\n{len(erros)} ERRO(S):")
        for e in erros:
            print("  -", e)
        return 1
    print("Catálogo válido.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
