"""Gera db/erp_tecidos.db: ERP de tecidos fictício (schema v3 — rolo = item da NF = SKU).

Uso:  python db/gerar_dados.py [destino.db]
O resultado é reproduzível (seed fixa). Apaga e recria o arquivo a cada execução.

Regras de negócio simuladas (docs/conversas/0007 a 0010):
  * Cada item da NF de entrada é um rolo físico único (SKU = fornecedor + código do item na NF).
    O sistema gera o código do rolo. Descrição = a da NF. Qualidade digitada na entrada.
  * Preço de atacado informado pelo usuário por rolo (kg e m, à vista e a prazo).
    O sistema só calcula o varejo = atacado + 10%.
  * O cliente escolhe o rolo. Atacado = leva tudo o que resta. Varejo = corte parcial; se o rolo
    não tem tecido suficiente, o cliente pega outro rolo do mesmo grupo (descrição + qualidade)
    ou o item sai do pedido.
  * O corte é medido e pesado; o saldo do rolo é mantido em cm e em g.
  * Venda cancelada (antes do corte) não altera o rolo.
  * A entrada é editável até a impressão da etiqueta (a última NF fica com etiquetas pendentes).
"""

from __future__ import annotations

import math
import random
import sqlite3
import sys
import unicodedata
from datetime import date, timedelta
from pathlib import Path

SEED = 42
DATA_INICIO = date(2025, 1, 1)
DATA_FIM = date(2026, 11, 30)      # último dia com vendas
DATA_REF = date(2026, 12, 1)       # "hoje" do cenário
DATA_ESTOQUE_INICIAL = date(2024, 12, 16)
N_CLIENTES = 180

AQUI = Path(__file__).resolve().parent
DB_PATH = AQUI / "erp_tecidos.db"
SCHEMA_PATH = AQUI / "schema.sql"

rnd = random.Random(SEED)


# ---------------------------------------------------------------- utilitários
def arred(x: float) -> int:
    """Arredondamento comercial (meio para cima) para inteiros positivos."""
    return int(math.floor(x + 0.5))


def cents(v: float) -> int:
    return arred(v * 100)


def reais(c: int) -> float:
    return round(c / 100, 2)


def cm_de_g(peso_g: int, gramatura: int, largura_cm: int) -> int:
    return arred(peso_g * 10000 / (gramatura * largura_cm))


def g_de_cm(comp_cm: int, gramatura: int, largura_cm: int) -> int:
    return arred(comp_cm * gramatura * largura_cm / 10000)


def rendimento(gramatura: int, largura_cm: int) -> float:
    """m/kg = 1000 / (gramatura × largura_m) = 100000 / (gramatura × largura_cm)."""
    return 100000 / (gramatura * largura_cm)


def slug(txt: str) -> str:
    txt = unicodedata.normalize("NFKD", txt).encode("ascii", "ignore").decode()
    return "".join(ch for ch in txt.lower() if ch.isalnum())


def sem_acento(txt: str) -> str:
    return unicodedata.normalize("NFKD", txt).encode("ascii", "ignore").decode()


def _dv(nums: list[int], pesos: list[int]) -> int:
    r = sum(n * p for n, p in zip(nums, pesos)) % 11
    return 0 if r < 2 else 11 - r


def gerar_cpf() -> str:
    n = [rnd.randint(0, 9) for _ in range(9)]
    n.append(_dv(n, list(range(10, 1, -1))))
    n.append(_dv(n, list(range(11, 1, -1))))
    s = "".join(map(str, n))
    return f"{s[:3]}.{s[3:6]}.{s[6:9]}-{s[9:]}"


def gerar_cnpj() -> str:
    n = [rnd.randint(0, 9) for _ in range(8)] + [0, 0, 0, 1]
    n.append(_dv(n, [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]))
    n.append(_dv(n, [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]))
    s = "".join(map(str, n))
    return f"{s[:2]}.{s[2:5]}.{s[5:8]}/{s[8:12]}-{s[12:]}"


def fator_preco(d: date) -> float:
    """Reajuste gradual de custos (~7% ao longo do período)."""
    meses = max(0, (d.year - DATA_INICIO.year) * 12 + d.month - 1)
    return 0.93 + 0.07 * meses / 23


def sazonalidade(d: date) -> float:
    return {1: 0.70, 2: 0.85, 3: 1.10, 4: 1.15, 5: 1.10, 6: 0.90,
            7: 0.85, 8: 1.00, 9: 1.15, 10: 1.20, 11: 1.25, 12: 0.95}[d.month]


def crescimento(d: date) -> float:
    return 1.0 + 0.18 * (d - DATA_INICIO).days / 700


def poisson(lam: float) -> int:
    l, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rnd.random()
        if p <= l:
            return k
        k += 1


# ---------------------------------------------------------------- dados de referência
FILIAIS = [
    (1, "Matriz São Paulo", "São Paulo", "SP", "Sudeste", 0.30,
     [("São Paulo", "SP"), ("Campinas", "SP"), ("Guarulhos", "SP"), ("Americana", "SP"), ("Sorocaba", "SP")]),
    (2, "Filial Belo Horizonte", "Belo Horizonte", "MG", "Sudeste", 0.17,
     [("Belo Horizonte", "MG"), ("Contagem", "MG"), ("Divinópolis", "MG"), ("Juiz de Fora", "MG")]),
    (3, "Filial Goiânia", "Goiânia", "GO", "Centro-Oeste", 0.20,
     [("Goiânia", "GO"), ("Anápolis", "GO"), ("Jaraguá", "GO"), ("Aparecida de Goiânia", "GO"), ("Brasília", "DF")]),
    (4, "Filial Recife", "Recife", "PE", "Nordeste", 0.15,
     [("Recife", "PE"), ("Caruaru", "PE"), ("Santa Cruz do Capibaribe", "PE"), ("Toritama", "PE"), ("Olinda", "PE")]),
    (5, "Filial Blumenau", "Blumenau", "SC", "Sul", 0.18,
     [("Blumenau", "SC"), ("Brusque", "SC"), ("Joinville", "SC"), ("Jaraguá do Sul", "SC"), ("Florianópolis", "SC")]),
]

VENDEDORES = [
    (1, "Mariana Lopes", 1), (2, "Ricardo Tavares", 1), (3, "Patrícia Nogueira", 1),
    (4, "Eduardo Campos", 2), (5, "Juliana Prado", 2),
    (6, "Thiago Martins", 3), (7, "Larissa Fonseca", 3), (8, "André Siqueira", 3),
    (9, "Camila Barreto", 4), (10, "Felipe Araújo", 4),
    (11, "Renata Schmitt", 5), (12, "Gustavo Kühn", 5),
]

CATEGORIAS = ["Tricoline", "Malha", "Moletom", "Jeans", "Linho", "Viscose",
              "Seda", "Sintético", "Decoração", "Uniformes"]

# código, razão social, cidade, UF, estilo da descrição na NF, prefixo do código do item, categorias
FORNECEDORES = [
    ("F001", "Têxtil Vale do Itajaí S.A.", "Blumenau", "SC", 0, "",    ["Malha", "Moletom", "Tricoline"]),
    ("F002", "Tecelagem Agreste Denim Ltda", "Caruaru", "PE", 1, "DN-", ["Jeans", "Uniformes"]),
    ("F003", "Fiação Paulista de Tecidos Ltda", "Americana", "SP", 2, "FP", ["Tricoline", "Viscose", "Sintético", "Uniformes"]),
    ("F004", "Linhos & Sedas Importadora Ltda", "São Paulo", "SP", 1, "LS.", ["Linho", "Seda", "Sintético"]),
    ("F005", "Decortex Tecidos para Decoração Ltda", "Brusque", "SC", 0, "DX", ["Decoração", "Linho"]),
    ("F006", "Malharia Serra Gaúcha Ltda", "Caxias do Sul", "RS", 2, "MSG", ["Malha", "Moletom"]),
    ("F007", "Tecelagem Minas Uniformes Ltda", "Divinópolis", "MG", 1, "TMU", ["Uniformes", "Jeans"]),
]

# descrição, categoria, composição, gramatura, largura_cm, unidade usual, custo por unidade usual, cores
BASES = [
    ("Tricoline Liso", "Tricoline", "100% algodão", 115, 150, "M", 13.50, ["Branco", "Azul Marinho", "Rosa Bebê", "Verde Militar", "Preto"]),
    ("Tricoline Estampado Floral", "Tricoline", "100% algodão", 120, 150, "M", 16.00, ["Floral Azul", "Floral Rosa", "Floral Amarelo"]),
    ("Malha Penteada 30.1", "Malha", "100% algodão", 160, 180, "KG", 48.00, ["Branco", "Preto", "Mescla Cinza", "Azul Royal"]),
    ("Malha PV", "Malha", "67% poliéster 33% viscose", 170, 180, "KG", 38.00, ["Branco", "Preto", "Vermelho"]),
    ("Ribana 2x1", "Malha", "96% algodão 4% elastano", 220, 120, "KG", 52.00, ["Branco", "Preto"]),
    ("Moletom Flanelado", "Moletom", "50% algodão 50% poliéster", 300, 180, "KG", 45.00, ["Mescla Cinza", "Preto", "Azul Marinho"]),
    ("Denim 12oz Stretch", "Jeans", "98% algodão 2% elastano", 400, 160, "M", 28.00, ["Índigo", "Black"]),
    ("Denim 8oz Leve", "Jeans", "100% algodão", 270, 160, "M", 22.00, ["Índigo Claro", "Índigo"]),
    ("Linho Puro", "Linho", "100% linho", 190, 140, "M", 62.00, ["Natural", "Branco", "Terracota"]),
    ("Linho Misto", "Linho", "55% linho 45% viscose", 180, 140, "M", 34.00, ["Natural", "Areia", "Verde Oliva"]),
    ("Viscose Lisa", "Viscose", "100% viscose", 110, 145, "M", 15.00, ["Preto", "Off White", "Vinho", "Mostarda"]),
    ("Viscose Estampada", "Viscose", "100% viscose", 115, 145, "M", 18.00, ["Tropical", "Poá", "Folhagem"]),
    ("Seda Pura Charmeuse", "Seda", "100% seda", 70, 140, "M", 120.00, ["Marfim", "Champagne", "Preto"]),
    ("Cetim Toque de Seda", "Sintético", "100% poliéster", 95, 150, "M", 12.00, ["Marfim", "Rosé", "Azul Serenity"]),
    ("Crepe Georgette", "Sintético", "100% poliéster", 80, 150, "M", 13.00, ["Preto", "Nude", "Verde Esmeralda"]),
    ("Tule Ilusion", "Sintético", "100% poliamida", 20, 280, "M", 6.50, ["Branco", "Off White", "Nude"]),
    ("Veludo Liso", "Decoração", "100% poliéster", 280, 140, "M", 32.00, ["Verde Musgo", "Bordô", "Cinza Chumbo"]),
    ("Suede Amassado", "Decoração", "100% poliéster", 250, 140, "M", 26.00, ["Caramelo", "Bege", "Marrom"]),
    ("Jacquard Decoração", "Decoração", "70% algodão 30% poliéster", 300, 280, "M", 48.00, ["Arabesco Bege", "Geométrico Azul"]),
    ("Brim Profissional", "Uniformes", "100% algodão", 260, 160, "M", 21.00, ["Azul Royal", "Cáqui", "Laranja"]),
    ("Oxford", "Uniformes", "100% poliéster", 150, 150, "M", 11.00, ["Branco", "Preto", "Azul Marinho", "Vermelho"]),
    ("Gabardine", "Uniformes", "100% poliéster", 180, 150, "M", 14.00, ["Preto", "Cinza", "Azul Marinho"]),
]

QUALIDADES = {"1A": 0.80, "2A": 0.14, "LI": 0.06}
# Comportamento simulado do USUÁRIO ao digitar preços (o sistema não usa a qualidade em cálculo)
DESCONTO_USUARIO_POR_QUALIDADE = {"1A": 1.00, "2A": 0.85, "LI": 0.65}

CONDICOES = [  # id, descrição, parcelas, dias 1ª, dias entre, a prazo
    (1, "À vista", 1, 0, 0, 0),
    (2, "30 dias", 1, 30, 0, 1),
    (3, "30/60", 2, 30, 30, 1),
    (4, "30/60/90", 3, 30, 30, 1),
    (5, "28/56/84/112", 4, 28, 28, 1),
]

SEGMENTOS = {
    "Confecção": dict(pf=0.0, peso=0.30, cats={"Malha": 5, "Moletom": 3, "Jeans": 4, "Viscose": 3, "Tricoline": 3, "Sintético": 1},
                      atacado=0.85, rolos=(1, 5), corte_m=(10, 60), corte_kg=(3, 20),
                      qualid={"1A": 8, "2A": 2, "LI": 1}, conds=[2, 3, 4, 5], porte=(15_000, 90_000)),
    "Varejo de tecidos": dict(pf=0.0, peso=0.22, cats={c: 2 for c in CATEGORIAS},
                              atacado=0.65, rolos=(1, 3), corte_m=(5, 40), corte_kg=(2, 12),
                              qualid={"1A": 5, "2A": 3, "LI": 2}, conds=[2, 3, 4], porte=(8_000, 50_000)),
    "Tapeçaria e decoração": dict(pf=0.1, peso=0.10, cats={"Decoração": 6, "Linho": 3},
                                  atacado=0.40, rolos=(1, 2), corte_m=(3, 40), corte_kg=(1, 8),
                                  qualid={"1A": 7, "2A": 3, "LI": 1}, conds=[1, 2, 3], porte=(5_000, 25_000)),
    "Uniformes": dict(pf=0.0, peso=0.12, cats={"Uniformes": 7, "Malha": 3, "Moletom": 1},
                      atacado=0.85, rolos=(1, 5), corte_m=(10, 60), corte_kg=(3, 15),
                      qualid={"1A": 6, "2A": 3, "LI": 2}, conds=[2, 3, 4, 5], porte=(10_000, 70_000)),
    "Costureira autônoma": dict(pf=1.0, peso=0.16, cats={"Tricoline": 4, "Viscose": 4, "Linho": 2, "Sintético": 2, "Malha": 1},
                                atacado=0.05, rolos=(1, 1), corte_m=(1, 15), corte_kg=(0.5, 4),
                                qualid={"1A": 4, "2A": 3, "LI": 3}, conds=[1, 1, 2], porte=(0, 2_500)),
    "Ateliê": dict(pf=0.5, peso=0.10, cats={"Seda": 4, "Linho": 3, "Sintético": 4, "Viscose": 2},
                   atacado=0.15, rolos=(1, 1), corte_m=(2, 20), corte_kg=(0.5, 5),
                   qualid={"1A": 9, "2A": 1, "LI": 0.2}, conds=[1, 2, 3], porte=(1_500, 12_000)),
}

PRENOMES = ["Ana", "Beatriz", "Carla", "Daniela", "Elaine", "Fernanda", "Gabriela", "Helena", "Isabel", "Joana",
            "Kátia", "Luana", "Márcia", "Natália", "Olívia", "Paula", "Rosana", "Sandra", "Tânia", "Vera",
            "Antônio", "Bruno", "Carlos", "Diego", "Fábio", "José", "Luiz", "Marcos", "Paulo", "Rafael"]
SOBRENOMES = ["Silva", "Santos", "Oliveira", "Souza", "Pereira", "Lima", "Carvalho", "Ferreira", "Rodrigues", "Almeida",
              "Costa", "Gomes", "Martins", "Araújo", "Barbosa", "Ribeiro", "Cardoso", "Teixeira", "Moura", "Cavalcanti"]
PALAVRAS = ["Aurora", "Bela Vista", "Primavera", "Estrela", "Arco-Íris", "Serra Azul", "Nova Era", "Girassol", "Brisa",
            "Trama", "Fio de Ouro", "Ponto Certo", "Alinhavo", "Bordado Fino", "Costura Viva", "Tear", "Lírio", "Jasmim",
            "Ipê", "Cerrado", "Mar Azul", "Capibaribe", "Vale Verde", "Horizonte", "Recanto", "Raiz", "Linha Nobre",
            "Agulha de Prata", "Nó Cego", "Retalho Feliz", "Casa Bonita", "Ambiente", "Fibra", "Moda Sol", "Urbana"]
PADROES_PJ = {
    "Confecção": ["Confecções {p} Ltda", "{p} Moda e Confecção Ltda", "Indústria de Roupas {p} Ltda"],
    "Varejo de tecidos": ["{p} Tecidos e Aviamentos ME", "Casa dos Tecidos {p} Ltda", "Armarinho {p} ME"],
    "Tapeçaria e decoração": ["{p} Decorações Ltda", "Tapeçaria {p} ME", "{p} Estofados e Cortinas Ltda"],
    "Uniformes": ["{p} Uniformes Profissionais Ltda", "Uniformes {p} EIRELI"],
    "Ateliê": ["Ateliê {p} Ltda"],
}


# ---------------------------------------------------------------- linhas de produto dos fornecedores
def descricao_nf(estilo: int, base: tuple, cor: str) -> str:
    desc, _, comp, gram, larg, *_ = base
    if estilo == 0:
        txt = f"{desc} {cor} L{larg / 100:.2f}M".replace(".", ",")
    elif estilo == 1:
        txt = f"TECIDO {desc} COR {cor} - {comp}"
    else:
        txt = f"{desc} {gram}G {cor}"
    return sem_acento(txt).upper()


def gerar_fornecedores_e_linhas():
    """Linha = o que um fornecedor vende com a mesma descrição na NF (cada rolo dela é um SKU)."""
    fornecedores, linhas = [], []
    cat_id = {nome: i for i, nome in enumerate(CATEGORIAS, start=1)}
    for fid, (cod, razao, cidade, uf, *_rest) in enumerate(FORNECEDORES, start=1):
        fornecedores.append(dict(id=fid, codigo=cod, razao_social=razao, cnpj=gerar_cnpj(), cidade=cidade, uf=uf))
    for base in BASES:
        desc, cat, comp, gram, larg, un, custo, cores = base
        opcoes = [i for i, f in enumerate(FORNECEDORES) if cat in f[6]]
        for fi in rnd.sample(opcoes, k=min(len(opcoes), rnd.choice([1, 1, 2]))):
            estilo = FORNECEDORES[fi][4]
            for cor in cores:
                unidade = un if cat == "Seda" or rnd.random() < 0.8 else ("M" if un == "KG" else "KG")
                r = rendimento(gram, larg)
                custo_un = custo if unidade == un else (custo * r if un == "M" else custo / r)
                linhas.append(dict(
                    id=len(linhas) + 1, fornecedor_id=fi + 1, descricao=descricao_nf(estilo, base, cor),
                    categoria_id=cat_id[cat], cat=cat, gram=gram, larg=larg, unidade=unidade,
                    custo=round(custo_un * rnd.uniform(0.94, 1.06), 2), margem=rnd.uniform(1.55, 1.95)))
    return fornecedores, linhas


# ---------------------------------------------------------------- estoque (NF de entrada = rolos)
class Estoque:
    def __init__(self, fornecedores, linhas):
        self.linhas = {l["id"]: l for l in linhas}
        self.linhas_por_cat: dict[str, list[dict]] = {}
        for l in linhas:
            self.linhas_por_cat.setdefault(l["cat"], []).append(l)
        self.num_nf = {f["id"]: rnd.randint(10_000, 60_000) for f in fornecedores}
        self.cod_item = {f["id"]: rnd.randint(1_000, 9_000) for f in fornecedores}
        self.prefixo = {i + 1: f[5] for i, f in enumerate(FORNECEDORES)}
        self.nfs, self.rolos = [], []
        self.disponiveis: dict[int, list[dict]] = {l["id"]: [] for l in linhas}  # rolos com saldo, por linha

    def comprar(self, d: date, pedidos: dict[int, int], imprimir: bool = True) -> None:
        """pedidos: linha_id -> nº de rolos. Uma NF por fornecedor no dia; cada rolo é um item da NF."""
        por_forn: dict[int, list[int]] = {}
        for linha_id in pedidos:
            por_forn.setdefault(self.linhas[linha_id]["fornecedor_id"], []).append(linha_id)
        for forn_id, lista in sorted(por_forn.items()):
            self.num_nf[forn_id] += rnd.randint(3, 40)
            nf = dict(id=len(self.nfs) + 1, fornecedor_id=forn_id, numero=self.num_nf[forn_id], serie="1",
                      data_emissao=d - timedelta(days=rnd.randint(2, 7)), data_entrada=d, _total=0)
            self.nfs.append(nf)
            seq = 0
            for linha_id in sorted(lista):
                for _ in range(pedidos[linha_id]):
                    seq += 1
                    self._criar_rolo(nf, seq, self.linhas[linha_id], d, imprimir)
            nf["valor_total"] = reais(nf["_total"])

    def _criar_rolo(self, nf: dict, seq: int, linha: dict, d: date, imprimir: bool) -> None:
        larg = linha["larg"] + rnd.randint(-2, 2)
        gram = arred(linha["gram"] * rnd.uniform(0.96, 1.04))
        rend = rendimento(gram, larg)
        if linha["unidade"] == "M":
            comp = rnd.randint(30, 100) * 100 + rnd.randint(0, 99)
            peso = g_de_cm(comp, gram, larg)
            medida = comp / 100
        else:
            peso = rnd.randint(10_000, 30_000)
            comp = cm_de_g(peso, gram, larg)
            medida = peso / 1000
        vu = round(linha["custo"] * fator_preco(d) * rnd.uniform(0.98, 1.02), 2)
        custo_c = cents(vu * medida)
        nf["_total"] += custo_c
        qualidade = rnd.choices(list(QUALIDADES), list(QUALIDADES.values()))[0]
        # preço de atacado "digitado" pelo usuário (kg e m, à vista e a prazo)
        custo_kg = vu if linha["unidade"] == "KG" else vu * rend
        custo_m = vu if linha["unidade"] == "M" else vu / rend
        markup = linha["margem"] * rnd.uniform(0.97, 1.03) * DESCONTO_USUARIO_POR_QUALIDADE[qualidade]
        kg_vista, m_vista = round(custo_kg * markup, 2), round(custo_m * markup, 2)
        self.cod_item[nf["fornecedor_id"]] += rnd.randint(1, 5)
        rid = len(self.rolos) + 1
        rolo = dict(
            id=rid, codigo=f"R{rid:07d}", nf_entrada_id=nf["id"], fornecedor_id=nf["fornecedor_id"], sequencia=seq,
            codigo_item=f"{self.prefixo[nf['fornecedor_id']]}{self.cod_item[nf['fornecedor_id']]:06d}",
            descricao=linha["descricao"], categoria_id=linha["categoria_id"], qualidade=qualidade,
            unidade_entrada=linha["unidade"], valor_unitario=vu, custo_total=reais(custo_c),
            largura_cm=larg, gramatura_g_m2=gram, comprimento_inicial_cm=comp, peso_inicial_g=peso,
            comprimento_saldo_cm=comp, peso_saldo_g=peso,
            preco_atacado_kg_vista=kg_vista, preco_atacado_kg_prazo=round(kg_vista * 1.06, 2),
            preco_atacado_m_vista=m_vista, preco_atacado_m_prazo=round(m_vista * 1.06, 2),
            etiqueta_impressa_em=d if imprimir else None,
            _linha=linha["id"], _custo_c=custo_c, _custo_saldo_c=custo_c)
        self.rolos.append(rolo)
        self.disponiveis[linha["id"]].append(rolo)

    def repor(self, d: date) -> None:
        pedidos = {}
        for linha_id, lista in self.disponiveis.items():
            lista[:] = [r for r in lista if r["peso_saldo_g"] > 0 and r["comprimento_saldo_cm"] > 0]
            if len(lista) < 3:
                pedidos[linha_id] = rnd.randint(5, 12)
        if pedidos:
            self.comprar(d, pedidos)


# ---------------------------------------------------------------- clientes
def gerar_clientes():
    clientes, usados_nome, usados_doc = [], set(), set()
    segs = list(SEGMENTOS)
    pesos_seg = [SEGMENTOS[s]["peso"] for s in segs]
    pesos_fil = [f[5] for f in FILIAIS]
    for cid in range(1, N_CLIENTES + 1):
        seg = rnd.choices(segs, pesos_seg)[0]
        perfil = SEGMENTOS[seg]
        filial = rnd.choices(FILIAIS, pesos_fil)[0]
        cidade, uf = rnd.choice(filial[6])
        pf = rnd.random() < perfil["pf"]
        while True:
            if pf:
                nome = f"{rnd.choice(PRENOMES)} {rnd.choice(SOBRENOMES)} {rnd.choice(SOBRENOMES)}"
                fantasia = None if seg != "Ateliê" else f"Ateliê {nome.split()[0]}"
            else:
                p = rnd.choice(PALAVRAS)
                nome = rnd.choice(PADROES_PJ[seg]).format(p=p)
                fantasia = p
            if nome not in usados_nome:
                usados_nome.add(nome)
                break
        while True:
            doc = gerar_cpf() if pf else gerar_cnpj()
            if doc not in usados_doc:
                usados_doc.add(doc)
                break
        if rnd.random() < 0.6:
            cadastro = date(2022, 1, 1) + timedelta(days=rnd.randint(0, (DATA_INICIO - date(2022, 1, 1)).days - 1))
        else:
            cadastro = DATA_INICIO + timedelta(days=rnd.randint(0, (DATA_FIM - DATA_INICIO).days - 30))
        lo, hi = perfil["porte"]
        base = (nome.split()[0] if pf else fantasia) or nome
        clientes.append(dict(
            id=cid, tipo_pessoa="PF" if pf else "PJ", nome=nome, nome_fantasia=fantasia, cpf_cnpj=doc, segmento=seg,
            email=f"{slug(base)}{cid}@exemplo.com.br",
            telefone=f"({rnd.randint(11, 99)}) 9{rnd.randint(1000, 9999)}-{rnd.randint(1000, 9999)}",
            cidade=cidade, uf=uf, limite_credito=float(round(rnd.uniform(lo, hi), -2)), data_cadastro=cadastro,
            ativo=0 if rnd.random() < 0.05 else 1,
            _filial=filial[0], _peso=rnd.paretovariate(1.4),
            _pagador=rnd.choices(["pontual", "atrasa", "inadimplente"], [0.70, 0.22, 0.08])[0],
        ))
    return clientes


# ---------------------------------------------------------------- venda
def preco_do_rolo(r: dict, unidade: str, a_prazo: bool, modalidade: str) -> float:
    """Atacado = preço digitado no rolo. Varejo = atacado + 10% (único cálculo do sistema)."""
    p = r[f"preco_atacado_{unidade.lower()}_{'prazo' if a_prazo else 'vista'}"]
    return preco_varejo(p) if modalidade == "VAREJO" else p


def preco_varejo(atacado: float) -> float:
    """Atacado + 10%, em centavos inteiros com arredondamento meio-para-cima.
    (38,75 × 1,10 = 42,625 em ponto flutuante vira 42,6249999… e arredondaria para baixo.)"""
    return reais((cents(atacado) * 11 + 5) // 10)


def medir_corte(r: dict, unidade: str, pedido: float) -> tuple[int, int]:
    """Corte medido e pesado na separação: devolve (cm, g)."""
    if unidade == "M":
        cm = max(1, arred(pedido * 10) * 10)                       # pedido em metros, ao decímetro
        g = max(1, arred(g_de_cm(cm, r["gramatura_g_m2"], r["largura_cm"]) * rnd.uniform(0.985, 1.015)))
    else:
        g = max(1, arred(pedido * 1000 * rnd.uniform(0.97, 1.03)))
        cm = max(1, arred(cm_de_g(g, r["gramatura_g_m2"], r["largura_cm"]) * rnd.uniform(0.985, 1.015)))
    return cm, g


def montar_itens(cli: dict, est: Estoque, a_prazo: bool, efetivar: bool) -> list[dict]:
    """O cliente escolhe grupos (descrição + qualidade) e, dentro deles, os rolos."""
    perfil = SEGMENTOS[cli["segmento"]]
    cats, pesos = zip(*perfil["cats"].items())
    n_grupos = rnd.choices([1, 2, 3, 4], [40, 32, 18, 10])[0]
    itens, usados = [], set()
    for _ in range(n_grupos):
        cat = rnd.choices(cats, pesos)[0]
        linhas = [l for l in est.linhas_por_cat[cat]
                  if any(r["id"] not in usados and r["peso_saldo_g"] > 0 for r in est.disponiveis[l["id"]])]
        if not linhas:
            continue
        linha = rnd.choice(linhas)
        rolos = [r for r in est.disponiveis[linha["id"]] if r["id"] not in usados and r["peso_saldo_g"] > 0]
        qualidades = sorted({r["qualidade"] for r in rolos})
        qualidade = rnd.choices(qualidades, [perfil["qualid"][q] for q in qualidades])[0]
        grupo = [r for r in rolos if r["qualidade"] == qualidade]
        unidade = linha["unidade"] if rnd.random() < 0.8 else ("M" if linha["unidade"] == "KG" else "KG")

        cortes: list[tuple[dict, str, int, int]] = []
        if rnd.random() < perfil["atacado"]:
            n = min(len(grupo), rnd.randint(*perfil["rolos"]))
            # prefere rolos inteiros, mas às vezes leva o restante de um rolo já cortado
            grupo.sort(key=lambda r: (r["peso_saldo_g"] != r["peso_inicial_g"]) - 1.3 * rnd.random())
            cortes = [(r, "ATACADO", r["comprimento_saldo_cm"], r["peso_saldo_g"]) for r in grupo[:n]]
        else:
            lo, hi = perfil["corte_m"] if unidade == "M" else perfil["corte_kg"]
            pedido = rnd.triangular(lo, hi, lo + (hi - lo) * 0.2)
            rnd.shuffle(grupo)
            for r in grupo:  # o cliente escolhe um rolo; se faltar tecido, tenta outro do mesmo grupo
                cm, g = medir_corte(r, unidade, pedido)
                if cm < r["comprimento_saldo_cm"] and g < r["peso_saldo_g"]:
                    cortes = [(r, "VAREJO", cm, g)]
                    break
            # nenhum rolo do grupo atende: o item sai do pedido

        for r, modalidade, cm, g in cortes:
            usados.add(r["id"])
            preco = preco_do_rolo(r, unidade, a_prazo, modalidade)
            qtd = cm / 100 if unidade == "M" else g / 1000
            bruto = cents(qtd * preco)
            pct = rnd.choice([0, 0, 0.02, 0.03, 0.05]) if modalidade == "ATACADO" and bruto > cents(3000) else 0
            desc = arred(bruto * pct)
            if modalidade == "ATACADO":
                custo_c = r["_custo_saldo_c"]
            else:
                custo_c = arred(r["_custo_c"] * g / r["peso_inicial_g"])
            if efetivar:
                r["comprimento_saldo_cm"] -= cm
                r["peso_saldo_g"] -= g
                r["_custo_saldo_c"] -= custo_c
            itens.append(dict(rolo_id=r["id"], modalidade=modalidade, unidade_venda=unidade,
                              comprimento_cm=cm, peso_g=g, preco_unitario=preco,
                              bruto=bruto, desconto=desc, custo=custo_c))
    return itens


def simular_pagamentos(titulo: dict, perfil_pagador: str, rec_id_ini: int):
    venc = titulo["data_vencimento"]
    valor = titulo["_valor_c"]
    if titulo["_avista"]:
        return [dict(id=rec_id_ini, titulo_id=titulo["id"], data_pagamento=venc, valor_pago=reais(valor), valor_juros=0.0)]
    if perfil_pagador == "pontual":
        atraso = rnd.choices([rnd.randint(-5, 0), rnd.randint(1, 5), rnd.randint(6, 20)], [75, 20, 5])[0]
        nunca = rnd.random() < 0.01
    elif perfil_pagador == "atrasa":
        atraso = rnd.choices([rnd.randint(-2, 3), rnd.randint(5, 30), rnd.randint(31, 75)], [25, 55, 20])[0]
        nunca = rnd.random() < 0.05
    else:
        atraso = rnd.randint(20, 120)
        nunca = rnd.random() < 0.55
    if nunca:
        return []
    dt = venc + timedelta(days=atraso)
    if dt > DATA_FIM:
        return []

    def juros(c: int, dias: int) -> float:
        return reais(arred(c * (0.02 + 0.00033 * dias))) if dias > 0 else 0.0

    recebs, rid = [], rec_id_ini
    if rnd.random() < 0.06:
        parte = arred(valor * rnd.uniform(0.4, 0.8))
        recebs.append(dict(id=rid, titulo_id=titulo["id"], data_pagamento=dt, valor_pago=reais(parte),
                           valor_juros=juros(parte, (dt - venc).days)))
        rid += 1
        dt2 = dt + timedelta(days=rnd.randint(10, 60))
        if rnd.random() < 0.6 and dt2 <= DATA_FIM:
            resto = valor - parte
            recebs.append(dict(id=rid, titulo_id=titulo["id"], data_pagamento=dt2, valor_pago=reais(resto),
                               valor_juros=juros(resto, (dt2 - venc).days)))
    else:
        recebs.append(dict(id=rid, titulo_id=titulo["id"], data_pagamento=dt, valor_pago=reais(valor),
                           valor_juros=juros(valor, (dt - venc).days)))
    return recebs


def gerar_vendas(clientes, est: Estoque):
    vend_por_filial: dict[int, list[int]] = {}
    for vid, _, fid in VENDEDORES:
        vend_por_filial.setdefault(fid, []).append(vid)
    cli_por_filial: dict[int, list[dict]] = {}
    for c in clientes:
        cli_por_filial.setdefault(c["_filial"], []).append(c)
    pesos_fil = [f[5] for f in FILIAIS]

    vendas, itens, titulos, recebs = [], [], [], []
    seq_item = seq_tit = seq_rec = 0
    est.comprar(DATA_ESTOQUE_INICIAL, {lid: rnd.randint(6, 12) for lid in est.linhas})
    d = DATA_INICIO
    while d <= DATA_FIM:
        wd = d.weekday()
        if wd == 6:
            d += timedelta(days=1)
            continue
        est.repor(d)
        lam = 8.5 * sazonalidade(d) * crescimento(d) * (0.35 if wd == 5 else 1.0)
        for _ in range(poisson(lam)):
            fid = rnd.choices(FILIAIS, pesos_fil)[0][0]
            pool_fid = fid if rnd.random() > 0.08 else rnd.choice(FILIAIS)[0]
            candidatos = [c for c in cli_por_filial.get(pool_fid, []) if c["data_cadastro"] <= d]
            if not candidatos:
                continue
            cli = rnd.choices(candidatos, [c["_peso"] for c in candidatos])[0]
            cond_id = rnd.choice(SEGMENTOS[cli["segmento"]]["conds"])
            _, _, n_parc, d_prim, d_entre, a_prazo = CONDICOES[cond_id - 1]
            status = "CANCELADA" if rnd.random() < 0.03 else "FATURADA"
            its = montar_itens(cli, est, bool(a_prazo), efetivar=(status == "FATURADA"))
            if not its:
                continue
            vid = len(vendas) + 1
            bruto = sum(i["bruto"] for i in its)
            desc = sum(i["desconto"] for i in its)
            total = bruto - desc
            if cond_id == 1:
                forma = rnd.choices(["PIX", "CARTAO", "DINHEIRO"], [60, 30, 10])[0]
            else:
                forma = rnd.choices(["BOLETO", "CARTAO"], [85, 15])[0]
            vendas.append(dict(
                id=vid, numero=f"PV-{d.year}-{vid:06d}", data_emissao=d, cliente_id=cli["id"],
                filial_id=fid, vendedor_id=rnd.choice(vend_por_filial[fid]), condicao_pagamento_id=cond_id,
                forma_cobranca=forma, status=status, valor_bruto=reais(bruto), valor_desconto=reais(desc),
                valor_total=reais(total),
            ))
            for s, it in enumerate(its, start=1):
                seq_item += 1
                itens.append(dict(
                    id=seq_item, venda_id=vid, sequencia=s, rolo_id=it["rolo_id"], modalidade=it["modalidade"],
                    unidade_venda=it["unidade_venda"], comprimento_cm=it["comprimento_cm"], peso_g=it["peso_g"],
                    preco_unitario=it["preco_unitario"], valor_desconto=reais(it["desconto"]),
                    valor_total=reais(it["bruto"] - it["desconto"]), custo_total=reais(it["custo"]),
                ))
            base_parc = total // n_parc
            for p in range(1, n_parc + 1):
                seq_tit += 1
                valor_c = base_parc if p < n_parc else total - base_parc * (n_parc - 1)
                venc = d + timedelta(days=d_prim + (p - 1) * d_entre)
                t = dict(id=seq_tit, venda_id=vid, cliente_id=cli["id"], parcela=p, total_parcelas=n_parc,
                         data_emissao=d, data_vencimento=venc, valor_original=reais(valor_c),
                         _valor_c=valor_c, _avista=(cond_id == 1))
                rs = [] if status == "CANCELADA" else simular_pagamentos(t, cli["_pagador"], seq_rec + 1)
                seq_rec += len(rs)
                recebs.extend(rs)
                pago_c = sum(cents(r["valor_pago"]) for r in rs)
                if status == "CANCELADA":
                    t["status"] = "CANCELADO"
                elif pago_c == 0:
                    t["status"] = "ABERTO"
                elif pago_c >= valor_c:
                    t["status"] = "PAGO"
                else:
                    t["status"] = "PARCIAL"
                t["valor_recebido"] = reais(pago_c)
                titulos.append(t)
        d += timedelta(days=1)
    # NF que chegou "hoje": entrada ainda editável (etiquetas não impressas)
    hoje = rnd.sample(sorted(est.linhas), k=4)
    est.comprar(DATA_REF, {lid: rnd.randint(3, 6) for lid in hoje}, imprimir=False)
    return vendas, itens, titulos, recebs


def gerar_metas(vendas):
    real = {}
    for v in vendas:
        if v["status"] != "FATURADA":
            continue
        k = (v["filial_id"], v["data_emissao"].strftime("%Y-%m"))
        real[k] = real.get(k, 0) + cents(v["valor_total"])
    metas = []
    meses = sorted({k[1] for k in real}) + ["2026-12"]
    for f in FILIAIS:
        fid = f[0]
        for am in meses:
            ano, mes = map(int, am.split("-"))
            anterior = real.get((fid, f"{ano - 1}-{mes:02d}"))
            if anterior:
                meta = anterior * rnd.uniform(1.08, 1.15)
            else:
                meta = real.get((fid, am), 0) * rnd.uniform(0.92, 1.12)
            metas.append(dict(filial_id=fid, ano_mes=am, valor_meta=reais(int(round(meta, -4)))))
    return metas


# ---------------------------------------------------------------- gravação
def inserir(con, tabela, linhas, colunas):
    sql = f"INSERT INTO {tabela} ({', '.join(colunas)}) VALUES ({', '.join('?' * len(colunas))})"

    def conv(v):
        return v.isoformat() if isinstance(v, date) else v
    con.executemany(sql, [tuple(conv(l[c]) for c in colunas) for l in linhas])


def main(destino: Path = DB_PATH):
    if destino.exists():
        destino.unlink()
    fornecedores, linhas = gerar_fornecedores_e_linhas()
    est = Estoque(fornecedores, linhas)
    clientes = gerar_clientes()
    vendas, itens, titulos, recebs = gerar_vendas(clientes, est)
    metas = gerar_metas(vendas)

    con = sqlite3.connect(destino)
    con.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    with con:
        con.executemany("INSERT INTO filial VALUES (?,?,?,?,?)", [f[:5] for f in FILIAIS])
        con.executemany("INSERT INTO vendedor (id, nome, filial_id) VALUES (?,?,?)", VENDEDORES)
        con.executemany("INSERT INTO categoria_tecido VALUES (?,?)", list(enumerate(CATEGORIAS, start=1)))
        con.executemany("INSERT INTO condicao_pagamento VALUES (?,?,?,?,?,?)", CONDICOES)
        inserir(con, "fornecedor", fornecedores, ["id", "codigo", "razao_social", "cnpj", "cidade", "uf"])
        inserir(con, "nf_entrada", est.nfs, ["id", "fornecedor_id", "numero", "serie", "data_emissao",
                                             "data_entrada", "valor_total"])
        inserir(con, "rolo", est.rolos, [
            "id", "codigo", "nf_entrada_id", "fornecedor_id", "sequencia", "codigo_item", "descricao",
            "categoria_id", "qualidade", "unidade_entrada", "valor_unitario", "custo_total", "largura_cm",
            "gramatura_g_m2", "comprimento_inicial_cm", "peso_inicial_g", "comprimento_saldo_cm", "peso_saldo_g",
            "preco_atacado_kg_vista", "preco_atacado_kg_prazo", "preco_atacado_m_vista", "preco_atacado_m_prazo",
            "etiqueta_impressa_em"])
        inserir(con, "cliente", clientes, ["id", "tipo_pessoa", "nome", "nome_fantasia", "cpf_cnpj", "segmento",
                                           "email", "telefone", "cidade", "uf", "limite_credito", "data_cadastro",
                                           "ativo"])
        inserir(con, "venda", vendas, ["id", "numero", "data_emissao", "cliente_id", "filial_id", "vendedor_id",
                                       "condicao_pagamento_id", "forma_cobranca", "status", "valor_bruto",
                                       "valor_desconto", "valor_total"])
        inserir(con, "venda_item", itens, ["id", "venda_id", "sequencia", "rolo_id", "modalidade", "unidade_venda",
                                           "comprimento_cm", "peso_g", "preco_unitario", "valor_desconto",
                                           "valor_total", "custo_total"])
        inserir(con, "titulo_receber", titulos, ["id", "venda_id", "cliente_id", "parcela", "total_parcelas",
                                                 "data_emissao", "data_vencimento", "valor_original",
                                                 "valor_recebido", "status"])
        inserir(con, "recebimento", recebs, ["id", "titulo_id", "data_pagamento", "valor_pago", "valor_juros"])
        inserir(con, "meta_venda", metas, ["filial_id", "ano_mes", "valor_meta"])
    con.close()
    print(f"Banco gerado: {destino}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else DB_PATH)
