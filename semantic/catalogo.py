"""Acesso ao catálogo semântico: carga, índices e navegação no grafo de relacionamentos.

Usado pelo validador do catálogo (etapa 1), pelo validador do bloco (etapa 2)
e, na etapa 3, pelo compilador.
"""

from __future__ import annotations

import re
from collections import deque
from functools import cached_property
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
CAMINHO_PADRAO = RAIZ / "semantic" / "catalogo.yaml"
REF_TABELA = re.compile(r"\b([a-z_]+)\.[a-z_]+\b")
ORDEM_GRANULARIDADE = ["dia", "mes", "trimestre", "ano"]


class Catalogo:
    def __init__(self, caminho: Path = CAMINHO_PADRAO):
        self.dados = yaml.safe_load(Path(caminho).read_text(encoding="utf-8"))
        self.fatos: dict = self.dados["fatos"]
        self.dimensoes: dict = self.dados["dimensoes"]
        self.parametros: dict = self.dados.get("parametros", {})

    # ------------------------------------------------------------ índices
    @cached_property
    def metricas(self) -> dict[str, dict]:
        """nome da métrica -> definição (com a chave extra 'fato')."""
        out = {}
        for nf, f in self.fatos.items():
            for nm, m in f["metricas"].items():
                out[nm] = {**m, "fato": nf}
        return out

    @cached_property
    def grafo(self) -> dict[str, list[tuple[str, str, str]]]:
        """tabela origem -> [(tabela destino, coluna origem, coluna destino)] (N:1)."""
        g: dict[str, list] = {}
        for r in self.dados["relacionamentos"]:
            t_de, c_de = r["de"].split(".")
            t_para, c_para = r["para"].split(".")
            g.setdefault(t_de, []).append((t_para, c_de, c_para))
        return g

    # ------------------------------------------------------------ navegação
    def caminhos(self, tabela_origem: str) -> dict[str, tuple[str, str, str] | None]:
        """BFS: tabela alcançável -> (tabela pai, coluna no pai, coluna na tabela)."""
        pais: dict = {tabela_origem: None}
        fila = deque([tabela_origem])
        while fila:
            t = fila.popleft()
            for destino, c_de, c_para in self.grafo.get(t, []):
                if destino not in pais:
                    pais[destino] = (t, c_de, c_para)
                    fila.append(destino)
        return pais

    def dimensao_compativel(self, dimensao: str, fato: str) -> tuple[bool, str]:
        """(compatível?, motivo quando não for)."""
        d, f = self.dimensoes[dimensao], self.fatos[fato]
        if d.get("tipo") == "tempo":
            minimo = f.get("granularidade_tempo", "dia")
            if ORDEM_GRANULARIDADE.index(d["granularidade"]) < ORDEM_GRANULARIDADE.index(minimo):
                return False, f"o fato '{fato}' tem granularidade mínima '{minimo}'"
            return True, ""
        if d["tabela"] in self.caminhos(f["tabela"]):
            return True, ""
        return False, f"a tabela '{d['tabela']}' não é alcançável a partir do fato '{fato}'"

    def dimensoes_compativeis(self, fato: str) -> list[str]:
        return [nd for nd in self.dimensoes if self.dimensao_compativel(nd, fato)[0]]

    def montar_joins(self, tabela_fato: str, trechos_sql: list[str]) -> str:
        """LEFT JOINs necessários para alcançar todas as tabelas citadas nos trechos de SQL."""
        pais = self.caminhos(tabela_fato)
        citadas = {m for s in trechos_sql for m in REF_TABELA.findall(s)}
        necessarias: set[str] = set()
        for t in citadas:
            if t == tabela_fato:
                continue
            if t not in pais:
                raise ValueError(f"tabela '{t}' não é alcançável a partir de '{tabela_fato}'")
            while pais[t] is not None:  # sobe até o fato
                necessarias.add(t)
                t = pais[t][0]

        def profundidade(t: str) -> int:
            n = 0
            while pais[t] is not None:
                t, n = pais[t][0], n + 1
            return n

        ordem = sorted(necessarias, key=lambda t: (profundidade(t), t))
        return "\n".join(f"LEFT JOIN {t} ON {t}.{pais[t][2]} = {pais[t][0]}.{pais[t][1]}" for t in ordem)

    def sql_no_fato(self, sql: str, fato: str) -> str:
        """Substitui {data} pela coluna de data principal do fato."""
        return sql.replace("{data}", self.fatos[fato]["data"])
