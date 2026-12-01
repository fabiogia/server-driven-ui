"""Gera páginas HTML a partir de blocos: executa as consultas, monta o JSON de tela
e o injeta no renderizador genérico (render/template.html).

Uso (na raiz do projeto):
  python -m render.gerar_html grammar/exemplos/*.json          # grava em saida/<nome>.html
  python -m render.gerar_html <bloco.json> --db outro.db --saida pasta/
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

from compiler.compilador import BlocoInvalido, conectar_somente_leitura
from render.montar_tela import montar_tela
from semantic.catalogo import RAIZ, Catalogo

TEMPLATE = Path(__file__).resolve().parent / "template.html"


def gerar_html(tela: dict) -> str:
    # "</" dentro do JSON fecharia a tag <script>; "<\/" é o mesmo texto para o JSON.
    dados = json.dumps(tela, ensure_ascii=False).replace("</", "<\\/")
    return (TEMPLATE.read_text(encoding="utf-8")
            .replace("__TITULO__", html.escape(tela["titulo"]))
            .replace("__TELA_JSON__", dados))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("blocos", nargs="+")
    ap.add_argument("--db")
    ap.add_argument("--saida", default=str(RAIZ / "saida"))
    args = ap.parse_args()

    cat = Catalogo()
    con = conectar_somente_leitura(args.db, cat)
    pasta = Path(args.saida)
    pasta.mkdir(parents=True, exist_ok=True)
    falhou = False
    for arq in args.blocos:
        bloco = json.loads(Path(arq).read_text(encoding="utf-8"))
        try:
            tela = montar_tela(bloco, con, cat)
        except BlocoInvalido as e:
            print(f"ERRO {arq}\n{e}")
            falhou = True
            continue
        destino = pasta / (Path(arq).stem + ".html")
        destino.write_text(gerar_html(tela), encoding="utf-8")
        print(f"OK   {destino}  ({len(tela['widgets'])} widgets)")
    return 1 if falhou else 0


if __name__ == "__main__":
    sys.exit(main())
