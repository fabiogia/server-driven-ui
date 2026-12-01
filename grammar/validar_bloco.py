"""Valida um bloco de consulta em duas camadas.

Uso (na raiz do projeto):  python -m grammar.validar_bloco grammar/exemplos/*.json

Camada 1 — estrutura (JSON Schema): campos, tipos, nomes de métricas/dimensões.
Camada 2 — semântica (catálogo): regras que dependem do significado:
  * toda dimensão usada (agrupamento ou filtro) precisa ser compatível com o fato
    de TODAS as métricas da consulta;
  * métricas com `exige_dimensao_uma_de` recebem a dimensão exigida;
  * a ordenação só pode usar campos da própria consulta;
  * valores de filtro pertencem ao domínio da dimensão (com sugestão de correção);
  * datas e períodos são coerentes.

As mensagens são escritas para que o agente de IA (etapa 5) consiga se
corrigir sozinho: dizem o que está errado e o que seria aceito.
"""

from __future__ import annotations

import difflib
import json
import re
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from jsonschema import Draft202012Validator
from jsonschema.exceptions import best_match

from semantic.catalogo import Catalogo

SCHEMA_PATH = Path(__file__).resolve().parent / "bloco.schema.json"

FORMATO_TEMPO = {
    "dia": re.compile(r"^\d{4}-\d{2}-\d{2}$"),
    "mes": re.compile(r"^\d{4}-(0[1-9]|1[0-2])$"),
    "trimestre": re.compile(r"^\d{4}-T[1-4]$"),
    "ano": re.compile(r"^\d{4}$"),
}
OPERADORES_ORDEM = {"maior", "maior_igual", "menor", "menor_igual", "entre"}


@dataclass
class Erro:
    caminho: str
    mensagem: str
    camada: str  # "estrutura" | "semantica"

    def __str__(self) -> str:
        return f"[{self.camada}] {self.caminho}: {self.mensagem}"


def _caminho(partes) -> str:
    out = ""
    for p in partes:
        out += f"[{p}]" if isinstance(p, int) else (f".{p}" if out else str(p))
    return out or "(raiz)"


def validar_estrutura(bloco: dict) -> list[Erro]:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    erros = []
    for e in Draft202012Validator(schema).iter_errors(bloco):
        alvo = best_match(e.context) if e.context else e  # oneOf: mostra a alternativa mais próxima
        erros.append(Erro(_caminho(alvo.absolute_path), alvo.message, "estrutura"))
    return erros


def _sugestao(valor, opcoes) -> str:
    perto = difflib.get_close_matches(str(valor), [str(o) for o in opcoes], n=1, cutoff=0.5)
    return f" Você quis dizer '{perto[0]}'?" if perto else ""


def _validar_valor_dimensao(cat: Catalogo, nd: str, valor, caminho: str, erros: list[Erro]) -> None:
    d = cat.dimensoes[nd]
    if d.get("tipo") == "tempo":
        if not FORMATO_TEMPO[d["granularidade"]].match(str(valor)):
            erros.append(Erro(caminho, f"'{valor}' não está no formato da dimensão '{nd}' ({d['formato_valor']}).",
                              "semantica"))
    elif "valores" in d and valor not in d["valores"]:
        erros.append(Erro(caminho, f"'{valor}' não é um valor de '{nd}'. Aceitos: {d['valores']}."
                                   + _sugestao(valor, d["valores"]), "semantica"))


def validar_semantica(bloco: dict, cat: Catalogo) -> list[Erro]:
    erros: list[Erro] = []

    ref = bloco.get("parametros", {}).get("data_referencia")
    if ref:
        try:
            date.fromisoformat(ref)
        except ValueError:
            erros.append(Erro("parametros.data_referencia", f"'{ref}' não é uma data válida.", "semantica"))

    for cid, c in bloco["consultas"].items():
        base = f"consultas.{cid}"
        metricas = c["metricas"]
        dimensoes = c.get("dimensoes", [])
        fatos = list(dict.fromkeys(cat.metricas[m]["fato"] for m in metricas))

        # dimensões (agrupamento e filtros) x fatos das métricas
        usadas = [(f"{base}.dimensoes[{i}]", nd) for i, nd in enumerate(dimensoes)]
        usadas += [(f"{base}.filtros[{i}].dimensao", f["dimensao"]) for i, f in enumerate(c.get("filtros", []))]
        for caminho, nd in usadas:
            for fato in fatos:
                ok, motivo = cat.dimensao_compativel(nd, fato)
                if not ok:
                    das_metricas = [m for m in metricas if cat.metricas[m]["fato"] == fato]
                    aceitas = cat.dimensoes_compativeis(fato)
                    erros.append(Erro(caminho,
                                      f"a dimensão '{nd}' não combina com {das_metricas} (fato '{fato}'): {motivo}. "
                                      f"Dimensões aceitas por esse fato: {aceitas}.", "semantica"))

        # dimensão exigida por métrica
        for i, m in enumerate(metricas):
            exigidas = cat.metricas[m].get("exige_dimensao_uma_de")
            if exigidas and not set(exigidas) & set(dimensoes):
                erros.append(Erro(f"{base}.metricas[{i}]",
                                  f"a métrica '{m}' só faz sentido agrupada por uma destas dimensões: {exigidas}.",
                                  "semantica"))

        # ordenação
        campos = set(metricas) | set(dimensoes)
        for i, o in enumerate(c.get("ordenacao", [])):
            if o["campo"] not in campos:
                erros.append(Erro(f"{base}.ordenacao[{i}].campo",
                                  f"'{o['campo']}' não está na consulta. Use um de: {sorted(campos)}."
                                  + _sugestao(o["campo"], campos), "semantica"))

        # valores de filtro
        for i, f in enumerate(c.get("filtros", [])):
            nd, op, cam = f["dimensao"], f["operador"], f"{base}.filtros[{i}]"
            d = cat.dimensoes[nd]
            if op in OPERADORES_ORDEM and d.get("tipo") != "tempo":
                erros.append(Erro(f"{cam}.operador",
                                  f"o operador '{op}' compara ordem e só vale para dimensões de tempo; "
                                  f"para '{nd}' use 'igual', 'em' ou 'contem'.", "semantica"))
                continue
            if op == "contem":
                continue  # busca por trecho de texto: qualquer valor é aceito
            if "valor" in f:
                _validar_valor_dimensao(cat, nd, f["valor"], f"{cam}.valor", erros)
            for j, v in enumerate(f.get("valores", [])):
                _validar_valor_dimensao(cat, nd, v, f"{cam}.valores[{j}]", erros)
            if op == "entre":
                _validar_valor_dimensao(cat, nd, f["de"], f"{cam}.de", erros)
                _validar_valor_dimensao(cat, nd, f["ate"], f"{cam}.ate", erros)
                if str(f["de"]) > str(f["ate"]):
                    erros.append(Erro(cam, f"intervalo invertido: de '{f['de']}' > ate '{f['ate']}'.", "semantica"))

        # período
        p = c.get("periodo")
        if p and p["tipo"] == "absoluto":
            try:
                de, ate = date.fromisoformat(p["de"]), date.fromisoformat(p["ate"])
                if de > ate:
                    erros.append(Erro(f"{base}.periodo", f"'de' ({de}) é posterior a 'ate' ({ate}).", "semantica"))
            except ValueError as e:
                erros.append(Erro(f"{base}.periodo", f"data inválida: {e}.", "semantica"))
        if p and p["tipo"] == "relativo" and p["unidade"] == "dia":
            for fato in fatos:
                if cat.fatos[fato].get("granularidade_tempo", "dia") != "dia":
                    erros.append(Erro(f"{base}.periodo.unidade",
                                      f"o fato '{fato}' tem granularidade '{cat.fatos[fato]['granularidade_tempo']}'; "
                                      f"use período em 'mes' ou 'ano'.", "semantica"))
    return erros


FICHA_ROLO_METRICAS = {"rendimento_medio", "metros_em_estoque", "kg_em_estoque"}


def validar_view(bloco: dict, cat: Catalogo) -> list[Erro]:
    """Regras da view: cada widget aponta para uma consulta e só usa campos que ela devolve."""
    erros: list[Erro] = []
    consultas = bloco["consultas"]
    for i, w in enumerate(bloco.get("view", {}).get("widgets", [])):
        base = f"view.widgets[{i}]"
        c = consultas.get(w["consulta"])
        if c is None:
            erros.append(Erro(f"{base}.consulta", f"a consulta '{w['consulta']}' não existe. "
                              f"Consultas do bloco: {sorted(consultas)}." + _sugestao(w["consulta"], consultas),
                              "semantica"))
            continue
        metricas, dims = c["metricas"], c.get("dimensoes", [])

        def exige(campo: str, valor: str, lista: list[str], papel: str) -> None:
            if valor not in lista:
                erros.append(Erro(f"{base}.{campo}", f"'{valor}' não é {papel} da consulta '{w['consulta']}'. "
                                  f"Disponíveis: {lista}." + _sugestao(valor, lista), "semantica"))

        tipo = w["tipo"]
        if tipo == "kpi":
            exige("metrica", w["metrica"], metricas, "métrica")
            if "comparar_com" in w:
                exige("comparar_com", w["comparar_com"], metricas, "métrica")
            if dims:
                erros.append(Erro(base, f"um KPI mostra um único número, mas a consulta '{w['consulta']}' tem "
                                        f"dimensões {dims} (várias linhas). Use uma consulta sem dimensões.",
                                  "semantica"))
        elif tipo in ("barras", "linhas"):
            exige("eixo", w["eixo"], dims, "dimensão")
            for j, s in enumerate(w["series"]):
                exige(f"series[{j}]", s, metricas, "métrica")
            usadas = {w["eixo"]}
            for campo in ("quebra", "cor_por"):
                if campo in w:
                    exige(campo, w[campo], dims, "dimensão")
                    usadas.add(w[campo])
            if "quebra" in w and len(w["series"]) > 1:
                erros.append(Erro(f"{base}.quebra", "com 'quebra' o gráfico mostra uma série por valor da "
                                                    "dimensão; use uma única métrica em 'series'.", "semantica"))
            if w.get("quebra") == w["eixo"]:
                erros.append(Erro(f"{base}.quebra", "'quebra' deve ser diferente do 'eixo'.", "semantica"))
            sobra = [d for d in dims if d not in usadas]
            if sobra:
                erros.append(Erro(base, f"a consulta tem dimensões que o gráfico não usa: {sobra}. Cada ponto "
                                        f"do gráfico viraria várias linhas. Use-as em 'quebra'/'cor_por' ou "
                                        f"remova-as da consulta.", "semantica"))
            if tipo == "linhas" and w["eixo"] in cat.dimensoes and cat.dimensoes[w["eixo"]].get("tipo") != "tempo":
                erros.append(Erro(f"{base}.eixo", f"gráfico de linhas mostra evolução no tempo; '{w['eixo']}' não "
                                                  f"é dimensão de tempo. Use 'barras'.", "semantica"))
        elif tipo == "tabela":
            for j, col in enumerate(w.get("colunas", [])):
                exige(f"colunas[{j}]", col, dims + metricas, "coluna")
        elif tipo == "ficha_rolo":
            if "codigo_rolo" not in dims:
                erros.append(Erro(base, "a ficha do rolo precisa da dimensão 'codigo_rolo' na consulta.",
                                  "semantica"))
            faltam = sorted(FICHA_ROLO_METRICAS - set(metricas))
            if faltam:
                erros.append(Erro(base, f"a ficha do rolo precisa das métricas {faltam} na consulta.", "semantica"))
    return erros


def validar(bloco: dict, cat: Catalogo | None = None) -> list[Erro]:
    """Ponto de entrada: estrutura primeiro; semântica só se a estrutura estiver correta."""
    erros = validar_estrutura(bloco)
    if erros:
        return erros
    cat = cat or Catalogo()
    return validar_semantica(bloco, cat) + validar_view(bloco, cat)


def main(arquivos: list[str]) -> int:
    cat = Catalogo()
    falhas = 0
    for arq in arquivos:
        bloco = json.loads(Path(arq).read_text(encoding="utf-8"))
        erros = validar(bloco, cat)
        print(f"{'OK  ' if not erros else 'ERRO'} {arq}")
        for e in erros:
            print(f"     {e}")
        falhas += bool(erros)
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
