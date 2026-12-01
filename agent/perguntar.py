"""Pergunte em português e receba a tela pronta.

Uso (na raiz do projeto; precisa da variável GEMINI_API_KEY):
  python -m agent.perguntar "faturamento por segmento de cliente nos últimos 12 meses"
  python -m agent.perguntar "..." --modelo gemini-2.5-pro --tentativas 4

Grava em saida/agente/:  <nome>.json (o bloco gerado) e <nome>.html (a tela).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

from agent.agente import MAX_TENTATIVAS, MODELO_PADRAO, AgenteFalhou, ModeloGemini, gerar_bloco
from compiler.compilador import conectar_somente_leitura
from render.gerar_html import gerar_html
from render.montar_tela import montar_tela
from semantic.catalogo import RAIZ, Catalogo


def nome_de_arquivo(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:60] or "bloco"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pedido")
    ap.add_argument("--modelo", default=MODELO_PADRAO)
    ap.add_argument("--tentativas", type=int, default=MAX_TENTATIVAS)
    ap.add_argument("--db")
    ap.add_argument("--saida", default=str(RAIZ / "saida" / "agente"))
    args = ap.parse_args()

    cat = Catalogo()
    try:
        resultado = gerar_bloco(args.pedido, ModeloGemini(args.modelo), cat, args.tentativas)
    except AgenteFalhou as e:
        print(e)
        return 1
    for i, t in enumerate(resultado.tentativas, 1):
        print(f"Tentativa {i}: " + ("OK" if not t.erros else f"{len(t.erros)} erro(s)"))
        for e in t.erros:
            print("   ", e)

    pasta = Path(args.saida)
    pasta.mkdir(parents=True, exist_ok=True)
    nome = nome_de_arquivo(args.pedido)
    (pasta / f"{nome}.json").write_text(json.dumps(resultado.bloco, ensure_ascii=False, indent=2) + "\n",
                                        encoding="utf-8")
    tela = montar_tela(resultado.bloco, conectar_somente_leitura(args.db, cat), cat)
    (pasta / f"{nome}.html").write_text(gerar_html(tela), encoding="utf-8")
    print(f"Bloco: {pasta / (nome + '.json')}\nTela:  {pasta / (nome + '.html')}  ({len(tela['widgets'])} widgets)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
