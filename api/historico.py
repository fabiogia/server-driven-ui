"""Histórico das perguntas feitas pelo chat.

Fica num SQLite separado (db/historico.db): o banco do ERP continua somente
leitura. Guardamos o BLOCO, não os dados: ao reabrir uma conversa antiga, o
bloco é recompilado e a tela mostra os dados atuais, sem chamar a IA de novo.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

from semantic.catalogo import RAIZ

CAMINHO_PADRAO = RAIZ / "db" / "historico.db"

DDL = """
CREATE TABLE IF NOT EXISTS pergunta (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido          TEXT NOT NULL,
    criado_em       TEXT NOT NULL,
    status          TEXT NOT NULL CHECK (status IN ('ok', 'falhou')),
    titulo          TEXT,
    bloco_json      TEXT,
    tentativas_json TEXT NOT NULL
)
"""


class Historico:
    def __init__(self, caminho: Path | str = CAMINHO_PADRAO):
        self.caminho = Path(caminho)
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        with self._con() as con:
            con.execute(DDL)

    def _con(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.caminho)
        con.row_factory = sqlite3.Row
        return con

    def salvar(self, pedido: str, status: str, tentativas: list[dict], bloco: dict | None = None) -> dict:
        criado_em = datetime.now().isoformat(timespec="seconds")
        titulo = bloco.get("titulo") if bloco else None
        with self._con() as con:
            cur = con.execute(
                "INSERT INTO pergunta (pedido, criado_em, status, titulo, bloco_json, tentativas_json) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (pedido, criado_em, status, titulo,
                 json.dumps(bloco, ensure_ascii=False) if bloco else None,
                 json.dumps(tentativas, ensure_ascii=False)))
        return self.obter(cur.lastrowid)

    def listar(self, limite: int = 100) -> list[dict]:
        with self._con() as con:
            linhas = con.execute("SELECT * FROM pergunta ORDER BY id DESC LIMIT ?", (limite,)).fetchall()
        return [self._registro(l) for l in linhas]

    def obter(self, id_: int) -> dict | None:
        with self._con() as con:
            l = con.execute("SELECT * FROM pergunta WHERE id = ?", (id_,)).fetchone()
        return self._registro(l) if l else None

    @staticmethod
    def _registro(l: sqlite3.Row) -> dict:
        return {
            "id": l["id"], "pedido": l["pedido"], "criado_em": l["criado_em"], "status": l["status"],
            "titulo": l["titulo"],
            "bloco": json.loads(l["bloco_json"]) if l["bloco_json"] else None,
            "tentativas": json.loads(l["tentativas_json"]),
        }
