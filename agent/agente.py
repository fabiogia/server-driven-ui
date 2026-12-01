"""Agente de IA: pedido em português -> bloco JSON válido (consultas + view).

O laço é o coração da etapa 5:

    pedido ─► modelo ─► JSON ─► validador ──ok──► bloco
                 ▲                  │
                 └── erros (texto) ◄┘   (até N tentativas)

* O modelo recebe o catálogo e as regras (agent/contexto.py) e responde em JSON
  restrito ao schema (Structured Outputs do Gemini).
* O schema impede nomes inventados; o validador semântico pega o resto
  (dimensão que não combina com o fato, widget mal montado...). As mensagens
  de erro já foram escritas, nas etapas 2 e 4, para a IA conseguir se corrigir.
* A IA nunca produz SQL: o bloco aprovado segue para o compilador
  (SQL parametrizado, conexão somente leitura). Um pedido malicioso, no pior
  caso, gera um bloco válido do catálogo ou é recusado.

O modelo é uma dependência trocável (qualquer objeto com `.gerar(...)`),
por isso os testes usam um modelo falso e rodam sem rede.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Protocol

from grammar.validar_bloco import Erro, validar
from semantic.catalogo import Catalogo

from agent.contexto import montar_instrucoes, schema_para_modelo

MODELO_PADRAO = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
MAX_TENTATIVAS = 3


class Modelo(Protocol):
    def gerar(self, instrucoes: str, conversa: list[dict], schema: dict) -> str:
        """conversa = [{"papel": "usuario"|"modelo", "texto": ...}]; devolve o texto da resposta."""


@dataclass
class Tentativa:
    resposta: str
    erros: list[str]


@dataclass
class Resultado:
    bloco: dict
    tentativas: list[Tentativa] = field(default_factory=list)


class AgenteFalhou(Exception):
    def __init__(self, tentativas: list[Tentativa]):
        self.tentativas = tentativas
        ultimos = "\n".join("  " + e for e in tentativas[-1].erros)
        super().__init__(f"O modelo não chegou a um bloco válido em {len(tentativas)} tentativa(s). "
                         f"Últimos erros:\n{ultimos}")


def _ler_json(texto: str) -> dict:
    t = texto.strip()
    if t.startswith("```"):  # alguns modelos embrulham em ```json ... ```
        t = t.split("\n", 1)[1].rsplit("```", 1)[0]
    obj = json.loads(t)
    if not isinstance(obj, dict):
        raise ValueError("a resposta precisa ser um objeto JSON")
    return obj


def mensagem_de_correcao(erros: list[str]) -> str:
    return ("O bloco foi recusado pelo validador. Corrija TODOS os erros abaixo e devolva o bloco completo "
            "(não só a parte alterada):\n" + "\n".join(f"- {e}" for e in erros))


def gerar_bloco(pedido: str, modelo: Modelo, cat: Catalogo | None = None,
                max_tentativas: int = MAX_TENTATIVAS) -> Resultado:
    cat = cat or Catalogo()
    instrucoes = montar_instrucoes(cat)
    schema = schema_para_modelo()
    conversa = [{"papel": "usuario", "texto": pedido}]
    tentativas: list[Tentativa] = []

    for _ in range(max_tentativas):
        resposta = modelo.gerar(instrucoes, conversa, schema)
        try:
            bloco = _ler_json(resposta)
            erros = [str(e) for e in validar(bloco, cat)]
        except (ValueError, json.JSONDecodeError) as e:
            bloco, erros = None, [f"[estrutura] (raiz): a resposta não é um JSON válido ({e})."]
        tentativas.append(Tentativa(resposta, erros))
        if not erros:
            return Resultado(bloco, tentativas)
        conversa += [{"papel": "modelo", "texto": resposta},
                     {"papel": "usuario", "texto": mensagem_de_correcao(erros)}]
    raise AgenteFalhou(tentativas)


# ---------------------------------------------------------------- Google Gemini
class ModeloGemini:
    """Gemini via SDK google-genai. A chave vem de GEMINI_API_KEY (ou GOOGLE_API_KEY)."""

    def __init__(self, modelo: str = MODELO_PADRAO, temperatura: float = 0.2):
        from google import genai  # importado aqui para os testes não dependerem do SDK

        if not (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")):
            raise RuntimeError("Defina a variável de ambiente GEMINI_API_KEY com a sua chave do Google AI Studio.")
        self.cliente = genai.Client()
        self.modelo = modelo
        self.temperatura = temperatura
        self.usar_schema = True

    def gerar(self, instrucoes: str, conversa: list[dict], schema: dict) -> str:
        from google.genai import errors, types

        conteudo = [types.Content(role="user" if m["papel"] == "usuario" else "model",
                                  parts=[types.Part(text=m["texto"])]) for m in conversa]

        def chamar(com_schema: bool) -> str:
            config = types.GenerateContentConfig(
                system_instruction=instrucoes,
                temperature=self.temperatura,
                response_mime_type="application/json",
                response_json_schema=schema if com_schema else None,
            )
            return self.cliente.models.generate_content(model=self.modelo, contents=conteudo, config=config).text

        if self.usar_schema:
            try:
                return chamar(True)
            except errors.ClientError as e:  # schema recusado pela API: segue só com JSON + validador
                if e.code != 400:
                    raise
                print(f"[aviso] o Gemini recusou o schema ({e.message}); seguindo só com JSON + validador.")
                self.usar_schema = False
        return chamar(False)
