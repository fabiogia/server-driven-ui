"""Executa blocos de consulta e mostra o SQL gerado e o resultado.

Uso (na raiz do projeto):
  python -m compiler.executar grammar/exemplos/01-faturamento-vs-meta-por-filial.json
  python -m compiler.executar <bloco.json> --sql          # mostra o SQL e os parâmetros
  python -m compiler.executar <bloco.json> --json         # resultado completo em JSON
  python -m compiler.executar <bloco.json> --db outro.db  # usa outro arquivo de banco
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from compiler.compilador import BlocoInvalido, conectar_somente_leitura, executar
from semantic.catalogo import Catalogo


def _fmt(valor, coluna: dict) -> str:
    if valor is None:
        return "—"
    f = coluna.get("formato")
    if f == "moeda":
        return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if f == "percentual":
        return f"{valor * 100:.1f}%".replace(".", ",")
    if f == "decimal":
        return f"{valor:,.3f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if f == "inteiro":
        return f"{valor:,}".replace(",", ".")
    return str(valor)


def imprimir_tabela(res: dict, max_linhas: int = 15) -> None:
    cols = res["colunas"]
    linhas = [[_fmt(v, c) for v, c in zip(l, cols)] for l in res["linhas"][:max_linhas]]
    larg = [max([len(c["rotulo"])] + [len(l[i]) for l in linhas]) for i, c in enumerate(cols)]
    alinha = lambda txt, i: txt.rjust(larg[i]) if cols[i]["papel"] == "metrica" else txt.ljust(larg[i])  # noqa: E731
    print("  " + " | ".join(alinha(c["rotulo"], i) for i, c in enumerate(cols)))
    print("  " + "-+-".join("-" * w for w in larg))
    for l in linhas:
        print("  " + " | ".join(alinha(v, i) for i, v in enumerate(l)))
    resto = len(res["linhas"]) - max_linhas
    extra = f"  (+{resto} linhas)" if resto > 0 else ""
    corte = "  [cortado pelo limite]" if res["truncado"] else ""
    print(f"  {len(res['linhas'])} linha(s) em {res['tempo_ms']} ms; fatos: {', '.join(res['fatos'])}{extra}{corte}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("blocos", nargs="+")
    ap.add_argument("--sql", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--db")
    args = ap.parse_args()

    cat = Catalogo()
    con = conectar_somente_leitura(args.db, cat)
    falhou = False
    for arq in args.blocos:
        bloco = json.loads(Path(arq).read_text(encoding="utf-8"))
        try:
            saida = executar(bloco, con, cat)
        except BlocoInvalido as e:
            print(f"ERRO {arq}\n{e}")
            falhou = True
            continue
        if args.json:
            print(json.dumps(saida, ensure_ascii=False, indent=2, default=str))
            continue
        print(f"\n=== {saida['titulo']}  ({arq})")
        for cid, res in saida["resultados"].items():
            print(f"\n[{cid}]")
            if args.sql:
                print("  SQL:\n    " + res["sql"].replace("\n", "\n    "))
                print(f"  parâmetros: {res['parametros']}\n")
            imprimir_tabela(res)
    return 1 if falhou else 0


if __name__ == "__main__":
    sys.exit(main())
