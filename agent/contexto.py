"""Monta o que o agente de IA precisa saber: o catálogo em texto e o schema de saída.

O modelo NÃO vê o banco nem o SQL. Ele vê só o vocabulário de negócio
(fatos, métricas, dimensões, quais combinam) e as regras da view. É o mesmo
princípio da camada semântica: a IA escolhe "o quê", o compilador decide "como".
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

from semantic.catalogo import Catalogo

RAIZ = Path(__file__).resolve().parent.parent
SCHEMA_PATH = RAIZ / "grammar" / "bloco.schema.json"
EXEMPLOS = RAIZ / "grammar" / "exemplos"
EXEMPLOS_NO_PROMPT = ["01-faturamento-vs-meta-por-filial.json", "05-ficha-dos-rolos-para-o-cliente.json"]

REGRAS = """\
REGRAS DO BLOCO
1. Responda SOMENTE com um objeto JSON no formato do schema (versao=1, titulo, descricao, consultas, view).
2. Use apenas nomes de métricas e dimensões do catálogo abaixo. Não invente nomes.
3. Numa consulta, toda dimensão (de agrupamento ou de filtro) precisa combinar com o fato de TODAS as métricas.
   Métricas de fatos diferentes podem ficar juntas se as dimensões combinarem com todos os fatos.
4. Período: {"tipo":"relativo","unidade":"mes","quantidade":6} = os 6 meses completos antes da data de referência;
   ou {"tipo":"absoluto","de":"AAAA-MM-DD","ate":"AAAA-MM-DD"}. Sem período = todo o histórico / posição atual.
5. Filtros: {"dimensao":..., "operador": "igual|diferente|em|nao_em|contem|maior|maior_igual|menor|menor_igual|entre",
   "valor": ...} (ou "valores": [...] para em/nao_em/entre). Para dimensões com lista de valores, use um valor da lista.
6. Ordenação só com campos da própria consulta; "limite" até 1000.

REGRAS DA VIEW (widgets; cada um aponta para o id de uma consulta)
- kpi: um número grande. A consulta NÃO pode ter dimensões. "comparar_com" (opcional) = outra métrica da consulta (ex.: meta).
- barras: "eixo" (dimensão), "series" (1 a 4 métricas), "quebra" (opcional, outra dimensão; exige 1 série),
  "cor_por" (opcional, dimensão que agrupa o eixo, ex.: região da filial), "empilhar" (opcional).
  Toda dimensão da consulta precisa aparecer em eixo, quebra ou cor_por.
- linhas: igual a barras, mas o eixo precisa ser de tempo (dia, mes, trimestre, ano).
- tabela: "colunas" opcional (campos da consulta). Bom para detalhes e listas.
- ficha_rolo: cartão por rolo para o cliente; a consulta precisa ter a dimensão codigo_rolo e as métricas
  rendimento_medio, metros_em_estoque e kg_em_estoque.
- Todo widget aceita "titulo" e "largura" (1 a 4 colunas). Monte telas de 2 a 8 widgets: KPIs no topo, gráficos, depois tabela.
"""


def descrever_catalogo(cat: Catalogo) -> str:
    linhas = ["CATÁLOGO SEMÂNTICO (ERP de tecidos)"]
    for nf, f in cat.fatos.items():
        linhas.append(f"\nFATO {nf}: {f['descricao']} (grão: {f['grao']})")
        for nm, m in f["metricas"].items():
            extra = []
            if m.get("descricao"):
                extra.append(m["descricao"])
            if m.get("sinonimos"):
                extra.append("sinônimos: " + ", ".join(m["sinonimos"]))
            if m.get("exige_dimensao_uma_de"):
                extra.append("EXIGE uma destas dimensões: " + ", ".join(m["exige_dimensao_uma_de"]))
            linhas.append(f"  - {nm} ({m['rotulo']}, {m['formato']})" + (": " + "; ".join(extra) if extra else ""))
        compat = cat.dimensoes_compativeis(nf)
        linhas.append("  dimensões que combinam: " + ", ".join(compat))
        if f.get("granularidade_tempo"):
            linhas.append(f"  atenção: dados por {f['granularidade_tempo']}; não use dimensões de tempo mais finas.")
    linhas.append("\nDIMENSÕES")
    for nd, d in cat.dimensoes.items():
        txt = f"  - {nd} ({d['rotulo']})"
        if d.get("tipo") == "tempo":
            txt += f": tempo, valores no formato {d['formato_valor']}"
        if d.get("valores"):
            txt += ": valores " + " | ".join(map(str, d["valores"]))
        if d.get("descricao"):
            txt += f" — {d['descricao']}"
        linhas.append(txt)
    ref = cat.parametros.get("data_referencia", {}).get("padrao")
    if ref:
        linhas.append(f"\nData de referência (o 'hoje' da análise): {ref}")
    return "\n".join(linhas)


def montar_instrucoes(cat: Catalogo) -> str:
    exemplos = []
    for nome in EXEMPLOS_NO_PROMPT:
        b = json.loads((EXEMPLOS / nome).read_text(encoding="utf-8"))
        exemplos.append(json.dumps(b, ensure_ascii=False, separators=(",", ":")))
    return (
        "Você monta telas de análise para um ERP de tecidos. Recebe um pedido em português e devolve um BLOCO JSON "
        "com consultas (no vocabulário do catálogo) e uma view (widgets). Nunca escreva SQL.\n"
        "Se o pedido não puder ser atendido com o catálogo, faça o bloco mais próximo e explique a limitação em 'descricao'.\n\n"
        + REGRAS + "\n" + descrever_catalogo(cat)
        + "\n\nEXEMPLOS DE BLOCOS VÁLIDOS\n" + "\n".join(exemplos)
    )


# ---------------------------------------------------------------- schema para o Gemini
# O Gemini aceita um subconjunto de JSON Schema. Tiramos o que ele não entende;
# o que sair dessa "rede de proteção" é pego pelo nosso validador, que é a autoridade.
_REMOVER = {"$schema", "$id", "pattern", "propertyNames", "uniqueItems", "minLength", "maxLength",
            "minProperties", "maxProperties", "default"}


def schema_para_modelo(schema: dict | None = None) -> dict:
    schema = copy.deepcopy(schema or json.loads(SCHEMA_PATH.read_text(encoding="utf-8")))

    def limpar(x):
        if isinstance(x, list):
            return [limpar(i) for i in x]
        if not isinstance(x, dict):
            return x
        out = {}
        for k, v in x.items():
            if k in _REMOVER:
                continue
            if k in ("properties", "$defs"):
                out[k] = {nome: limpar(sub) for nome, sub in v.items()}
            elif k == "oneOf":
                out["anyOf"] = limpar(v)
            elif k == "const":
                out["enum"] = [v]
            elif k == "type" and isinstance(v, list):
                out["anyOf"] = [{"type": t} for t in v]
            else:
                out[k] = limpar(v)
        return out

    return limpar(schema)
