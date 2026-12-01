"""Gera grammar/bloco.schema.json a partir do catálogo semântico.

Uso (na raiz do projeto):  python -m grammar.gerar_schema

Por que gerar em vez de escrever à mão?
O schema lista, em `enum`, os nomes exatos de métricas e dimensões do catálogo.
Quando o agente de IA usa Structured Outputs com esse schema, ele fica
fisicamente impedido de inventar uma métrica: só consegue escrever nomes que
existem. Se o catálogo mudar, basta regenerar.

O que o JSON Schema NÃO consegue expressar (ex.: "categoria não combina com
títulos") fica para a segunda camada: grammar/validar_bloco.py.
"""

from __future__ import annotations

import json
from pathlib import Path

from semantic.catalogo import Catalogo

DESTINO = Path(__file__).resolve().parent / "bloco.schema.json"

DATA = {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"}
VALOR = {"type": ["string", "number"]}
ID_CONSULTA = "^[a-z][a-z0-9_]{0,39}$"
SERIES = {"type": "array", "items": {"$ref": "#/$defs/metrica"}, "minItems": 1, "maxItems": 4, "uniqueItems": True}


def _widget(tipo: str, descricao: str, obrigatorios: list[str], props: dict) -> dict:
    """Todo widget tem tipo, consulta, título e largura (1 a 4 colunas da grade)."""
    return {
        "type": "object",
        "description": descricao,
        "additionalProperties": False,
        "required": ["tipo", "consulta", *obrigatorios],
        "properties": {
            "tipo": {"const": tipo},
            "consulta": {"type": "string", "pattern": ID_CONSULTA, "description": "Id de uma consulta do bloco."},
            "titulo": {"type": "string", "maxLength": 80},
            "largura": {"type": "integer", "minimum": 1, "maximum": 4},
            **props,
        },
    }


def gerar(cat: Catalogo) -> dict:
    metricas = list(cat.metricas)
    dimensoes = list(cat.dimensoes)
    ref_dim = {"$ref": "#/$defs/dimensao"}

    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://exemplo.local/sdui/bloco-consulta.v1.schema.json",
        "title": "Bloco de consulta — meta-linguagem v1",
        "description": (
            "Um bloco descreve O QUE consultar, nunca COMO (sem SQL, sem tabelas). "
            "Gerado automaticamente a partir de semantic/catalogo.yaml; não edite à mão."
        ),
        "type": "object",
        "additionalProperties": False,
        "required": ["versao", "titulo", "consultas"],
        "properties": {
            "versao": {"const": 1},
            "titulo": {"type": "string", "minLength": 3, "maxLength": 120},
            "descricao": {"type": "string", "maxLength": 500},
            "parametros": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "data_referencia": {**DATA, "description": "O 'hoje' da análise. Padrão: definido no catálogo."}
                },
            },
            "consultas": {
                "description": "Consultas nomeadas. O id é usado pelos widgets da view.",
                "type": "object",
                "minProperties": 1,
                "maxProperties": 6,
                "propertyNames": {"pattern": ID_CONSULTA},
                "additionalProperties": {"$ref": "#/$defs/consulta"},
            },
            "view": {
                "description": "Como mostrar: widgets em uma grade de 4 colunas, na ordem da lista. "
                               "Sem view, cada consulta vira uma tabela.",
                "type": "object",
                "additionalProperties": False,
                "required": ["widgets"],
                "properties": {
                    "widgets": {"type": "array", "minItems": 1, "maxItems": 12,
                                "items": {"$ref": "#/$defs/widget"}},
                },
            },
        },
        "$defs": {
            "widget": {
                "description": "O 'tipo' define quais campos o widget aceita.",
                "oneOf": [
                    _widget("kpi", "Número em destaque. A consulta deve ter uma linha só (sem dimensões).",
                            ["metrica"], {
                                "metrica": {"$ref": "#/$defs/metrica"},
                                "comparar_com": {"$ref": "#/$defs/metrica",
                                                 "description": "Mostra o % atingido (ex.: faturamento × meta)."},
                            }),
                    _widget("barras", "Barras horizontais: uma categoria por valor do eixo.",
                            ["eixo", "series"], {
                                "eixo": {"$ref": "#/$defs/dimensao"},
                                "series": SERIES,
                                "quebra": {"$ref": "#/$defs/dimensao",
                                           "description": "Uma barra por valor desta dimensão (exige 1 série)."},
                                "cor_por": {"$ref": "#/$defs/dimensao",
                                            "description": "Destaca as categorias pela cor desta dimensão."},
                                "empilhar": {"type": "boolean", "default": False},
                            }),
                    _widget("linhas", "Evolução no tempo. O eixo deve ser uma dimensão de tempo.",
                            ["eixo", "series"], {
                                "eixo": {"$ref": "#/$defs/dimensao"},
                                "series": SERIES,
                                "quebra": {"$ref": "#/$defs/dimensao",
                                           "description": "Uma linha por valor desta dimensão (exige 1 série)."},
                            }),
                    _widget("tabela", "Tabela com todas as colunas (ou só as listadas).", [], {
                        "colunas": {"type": "array", "items": {"type": "string"}, "minItems": 1,
                                    "uniqueItems": True},
                    }),
                    _widget("ficha_rolo", "Cartões de rolos para o cliente: saldo, rendimento, preços e "
                                          "calculadora metro <-> kg.", [], {}),
                ],
            },
            "metrica": {"enum": metricas, "description": "Métrica do catálogo semântico."},
            "dimensao": {"enum": dimensoes, "description": "Dimensão do catálogo semântico."},
            "consulta": {
                "type": "object",
                "additionalProperties": False,
                "required": ["metricas"],
                "properties": {
                    "metricas": {"type": "array", "items": {"$ref": "#/$defs/metrica"},
                                 "minItems": 1, "maxItems": 6, "uniqueItems": True},
                    "dimensoes": {"type": "array", "items": ref_dim, "maxItems": 3, "uniqueItems": True},
                    "filtros": {"type": "array", "items": {"$ref": "#/$defs/filtro"}, "maxItems": 10},
                    "periodo": {"$ref": "#/$defs/periodo"},
                    "ordenacao": {
                        "type": "array", "maxItems": 3,
                        "items": {
                            "type": "object", "additionalProperties": False, "required": ["campo"],
                            "properties": {
                                "campo": {"type": "string", "description": "Uma métrica ou dimensão da própria consulta."},
                                "direcao": {"enum": ["asc", "desc"], "default": "desc"},
                            },
                        },
                    },
                    "limite": {"type": "integer", "minimum": 1, "maximum": 1000},
                },
            },
            "filtro": {
                "description": "Filtro sobre uma dimensão. O formato depende do operador.",
                "oneOf": [
                    {
                        "type": "object", "additionalProperties": False,
                        "required": ["dimensao", "operador", "valor"],
                        "properties": {
                            "dimensao": ref_dim,
                            "operador": {"enum": ["igual", "diferente", "contem",
                                                  "maior", "maior_igual", "menor", "menor_igual"]},
                            "valor": VALOR,
                        },
                    },
                    {
                        "type": "object", "additionalProperties": False,
                        "required": ["dimensao", "operador", "valores"],
                        "properties": {
                            "dimensao": ref_dim,
                            "operador": {"enum": ["em", "nao_em"]},
                            "valores": {"type": "array", "items": VALOR, "minItems": 1, "maxItems": 50},
                        },
                    },
                    {
                        "type": "object", "additionalProperties": False,
                        "required": ["dimensao", "operador", "de", "ate"],
                        "properties": {
                            "dimensao": ref_dim,
                            "operador": {"const": "entre"},
                            "de": VALOR,
                            "ate": VALOR,
                        },
                    },
                ],
            },
            "periodo": {
                "description": "Recorte de tempo aplicado à data principal de cada fato.",
                "oneOf": [
                    {
                        "type": "object", "additionalProperties": False,
                        "required": ["tipo", "unidade", "quantidade"],
                        "properties": {
                            "tipo": {"const": "relativo"},
                            "unidade": {"enum": ["dia", "mes", "ano"]},
                            "quantidade": {"type": "integer", "minimum": 1, "maximum": 60},
                            "incluir_atual": {"type": "boolean", "default": False,
                                              "description": "Inclui o mês/ano corrente (ainda incompleto)."},
                        },
                    },
                    {
                        "type": "object", "additionalProperties": False,
                        "required": ["tipo", "de", "ate"],
                        "properties": {"tipo": {"const": "absoluto"}, "de": DATA, "ate": DATA},
                    },
                ],
            },
        },
    }


def main() -> None:
    schema = gerar(Catalogo())
    DESTINO.write_text(json.dumps(schema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Schema gerado: {DESTINO}")


if __name__ == "__main__":
    main()
