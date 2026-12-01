"""Servidor (SDUI): bloco -> consultas executadas -> JSON de TELA.

O JSON de tela é o contrato com o front. Cada widget leva:
  * a descrição visual (tipo, título, largura, eixo, séries...), vinda da `view`;
  * os dados já prontos (colunas com rótulo e formato + linhas).

O front não conhece SQL, tabelas nem o catálogo: só sabe desenhar tipos de widget.
Trocar o visual de uma tela = mudar o JSON no servidor, sem publicar front novo.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime

from compiler.compilador import executar
from semantic.catalogo import Catalogo

VERSAO_TELA = 1
LARGURA_PADRAO = {"kpi": 1, "barras": 2, "linhas": 2, "tabela": 4, "ficha_rolo": 4}


def _rotulo(cat: Catalogo, nome: str) -> str:
    if nome in cat.metricas:
        return cat.metricas[nome]["rotulo"]
    return cat.dimensoes[nome]["rotulo"] if nome in cat.dimensoes else nome


def _titulo_padrao(w: dict, cat: Catalogo) -> str:
    t = w["tipo"]
    if t == "kpi":
        return _rotulo(cat, w["metrica"])
    if t in ("barras", "linhas"):
        titulo = " × ".join(_rotulo(cat, s) for s in w["series"]) + " por " + _rotulo(cat, w["eixo"]).lower()
        if "quebra" in w:
            titulo += " e " + _rotulo(cat, w["quebra"]).lower()
        return titulo
    if t == "ficha_rolo":
        return "Rolos disponíveis"
    return w["consulta"].replace("_", " ").capitalize()


def montar_tela(bloco: dict, con: sqlite3.Connection, cat: Catalogo | None = None) -> dict:
    cat = cat or Catalogo()
    saida = executar(bloco, con, cat)  # valida (inclusive a view), compila e executa
    resultados = saida["resultados"]
    widgets_view = bloco.get("view", {}).get("widgets") or [
        {"tipo": "tabela", "consulta": cid} for cid in bloco["consultas"]]  # sem view: uma tabela por consulta

    widgets = []
    for i, w in enumerate(widgets_view):
        r = resultados[w["consulta"]]
        widgets.append({
            **w,
            "id": f"w{i}",
            "titulo": w.get("titulo") or _titulo_padrao(w, cat),
            "largura": w.get("largura", LARGURA_PADRAO.get(w["tipo"], 2)),
            "dados": {"colunas": r["colunas"], "linhas": r["linhas"], "truncado": r["truncado"]},
            "fonte": {"fatos": r["fatos"], "tempo_ms": r["tempo_ms"]},
        })
    ref = next(iter(resultados.values()))["parametros"]["data_referencia"]
    return {
        "versao_tela": VERSAO_TELA,
        "titulo": bloco["titulo"],
        "descricao": bloco.get("descricao", ""),
        "data_referencia": ref,
        "gerado_em": datetime.now().isoformat(timespec="seconds"),
        "widgets": widgets,
    }
