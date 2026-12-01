"""Modelo de IA falso, compartilhado pelos testes do agente e da API."""

from __future__ import annotations

import copy
import json


class ModeloRoteirizado:
    """Devolve respostas pré-definidas, uma por chamada, e guarda o que recebeu."""

    def __init__(self, *respostas):
        self.respostas = list(respostas)
        self.chamadas = []

    def gerar(self, instrucoes, conversa, schema):
        self.chamadas.append(copy.deepcopy(conversa))
        r = self.respostas.pop(0)
        return r if isinstance(r, str) else json.dumps(r, ensure_ascii=False)
