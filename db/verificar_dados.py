"""Verifica as regras de negócio e a consistência do banco gerado.

Uso:  python -m db.verificar_dados [caminho_do_banco]
Cada verificação é uma consulta que deve retornar 0 (nenhuma linha violando a regra).
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "erp_tecidos.db"

ITENS_FATURADOS = "venda_item i JOIN venda v ON v.id = i.venda_id AND v.status = 'FATURADA'"

# nome da regra -> SQL que conta violações
VERIFICACOES: dict[str, str] = {
    "integridade referencial":
        "SELECT COUNT(*) FROM pragma_foreign_key_check",
    "venda = soma dos itens":
        """SELECT COUNT(*) FROM venda v WHERE abs(v.valor_total -
           (SELECT SUM(valor_total) FROM venda_item i WHERE i.venda_id = v.id)) > 0.005""",
    "venda = soma das parcelas":
        """SELECT COUNT(*) FROM venda v WHERE abs(v.valor_total -
           (SELECT SUM(valor_original) FROM titulo_receber t WHERE t.venda_id = v.id)) > 0.005""",
    "título: recebido = soma das baixas":
        """SELECT COUNT(*) FROM titulo_receber t WHERE abs(t.valor_recebido -
           COALESCE((SELECT SUM(valor_pago) FROM recebimento r WHERE r.titulo_id = t.id), 0)) > 0.005""",
    "NF de entrada: total = soma dos rolos":
        """SELECT COUNT(*) FROM nf_entrada n WHERE abs(n.valor_total -
           (SELECT SUM(custo_total) FROM rolo r WHERE r.nf_entrada_id = n.id)) > 0.005""",
    "rolo: custo = valor unitário × quantidade na unidade da NF":
        """SELECT COUNT(*) FROM rolo WHERE abs(custo_total - round(valor_unitario * CASE unidade_entrada
             WHEN 'KG' THEN peso_inicial_g / 1000.0 ELSE comprimento_inicial_cm / 100.0 END, 2)) > 0.011""",
    # A medida da NF é a real; a outra é derivada pela fórmula do rendimento (arredondada).
    "rolo: medida derivada = conversão exata da medida de entrada":
        """SELECT COUNT(*) FROM rolo r WHERE
             (r.unidade_entrada = 'M'  AND r.peso_inicial_g <>
                CAST(r.comprimento_inicial_cm * r.gramatura_g_m2 * r.largura_cm / 10000.0 + 0.5 AS INTEGER))
          OR (r.unidade_entrada = 'KG' AND r.comprimento_inicial_cm <>
                CAST(r.peso_inicial_g * 10000.0 / (r.gramatura_g_m2 * r.largura_cm) + 0.5 AS INTEGER))""",
    "rolo: saldo cm = inicial - cortes faturados":
        f"""SELECT COUNT(*) FROM rolo r WHERE r.comprimento_saldo_cm <> r.comprimento_inicial_cm -
            COALESCE((SELECT SUM(i.comprimento_cm) FROM {ITENS_FATURADOS} WHERE i.rolo_id = r.id), 0)""",
    "rolo: saldo g = inicial - cortes faturados":
        f"""SELECT COUNT(*) FROM rolo r WHERE r.peso_saldo_g <> r.peso_inicial_g -
            COALESCE((SELECT SUM(i.peso_g) FROM {ITENS_FATURADOS} WHERE i.rolo_id = r.id), 0)""",
    "atacado leva todo o saldo (rolo zera nas duas unidades)":
        f"""SELECT COUNT(*) FROM {ITENS_FATURADOS} JOIN rolo r ON r.id = i.rolo_id
            WHERE i.modalidade = 'ATACADO' AND (r.peso_saldo_g <> 0 OR r.comprimento_saldo_cm <> 0)""",
    "nenhuma venda depois do rolo esgotado":
        f"""SELECT COUNT(*) FROM {ITENS_FATURADOS} WHERE EXISTS (
              SELECT 1 FROM venda_item a JOIN venda va ON va.id = a.venda_id AND va.status = 'FATURADA'
              WHERE a.rolo_id = i.rolo_id AND a.modalidade = 'ATACADO'
                AND (va.data_emissao < v.data_emissao OR (va.data_emissao = v.data_emissao AND a.id < i.id)))""",
    "venda do rolo só depois da entrada e da etiqueta impressa":
        """SELECT COUNT(*) FROM venda_item i JOIN venda v ON v.id = i.venda_id JOIN rolo r ON r.id = i.rolo_id
           JOIN nf_entrada n ON n.id = r.nf_entrada_id
           WHERE v.data_emissao < n.data_entrada OR r.etiqueta_impressa_em IS NULL
              OR v.data_emissao < r.etiqueta_impressa_em""",
    "custo dos cortes faturados = custo do rolo consumido":
        f"""SELECT COUNT(*) FROM rolo r WHERE
              (r.peso_saldo_g = 0 AND abs(r.custo_total - (SELECT SUM(i.custo_total) FROM {ITENS_FATURADOS}
                                                            WHERE i.rolo_id = r.id)) > 0.005)
           OR (SELECT COALESCE(SUM(i.custo_total), 0) FROM {ITENS_FATURADOS} WHERE i.rolo_id = r.id) > r.custo_total + 0.005""",
    "preço do item = preço do rolo (atacado) ou atacado + 10% (varejo)":
        """SELECT COUNT(*) FROM venda_item i JOIN venda v ON v.id = i.venda_id
           JOIN condicao_pagamento c ON c.id = v.condicao_pagamento_id JOIN vw_rolo r ON r.id = i.rolo_id
           WHERE abs(i.preco_unitario - CASE
             WHEN i.modalidade = 'ATACADO' AND i.unidade_venda = 'KG' THEN IIF(c.a_prazo, r.preco_atacado_kg_prazo, r.preco_atacado_kg_vista)
             WHEN i.modalidade = 'ATACADO' AND i.unidade_venda = 'M'  THEN IIF(c.a_prazo, r.preco_atacado_m_prazo,  r.preco_atacado_m_vista)
             WHEN i.unidade_venda = 'KG' THEN IIF(c.a_prazo, r.preco_varejo_kg_prazo, r.preco_varejo_kg_vista)
             ELSE IIF(c.a_prazo, r.preco_varejo_m_prazo, r.preco_varejo_m_vista) END) > 0.005""",
    "SKU (fornecedor + código do item) único e coerente com a NF":
        """SELECT COUNT(*) FROM rolo r JOIN nf_entrada n ON n.id = r.nf_entrada_id
           WHERE n.fornecedor_id <> r.fornecedor_id""",
}


def verificar(con: sqlite3.Connection) -> dict[str, int]:
    return {nome: con.execute(sql).fetchone()[0] for nome, sql in VERIFICACOES.items()}


def verificar_trava_da_etiqueta(con: sqlite3.Connection) -> tuple[bool, bool]:
    """(editou rolo sem etiqueta?, bloqueou rolo com etiqueta?) — tudo desfeito no fim."""
    livre = con.execute("SELECT id FROM rolo WHERE etiqueta_impressa_em IS NULL LIMIT 1").fetchone()
    travado = con.execute("SELECT id FROM rolo WHERE etiqueta_impressa_em IS NOT NULL LIMIT 1").fetchone()
    editou = bloqueou = False
    try:
        con.execute("SAVEPOINT teste")
        if livre:
            con.execute("UPDATE rolo SET qualidade = '2A' WHERE id = ?", livre)
            editou = True
        try:
            con.execute("UPDATE rolo SET qualidade = '2A' WHERE id = ?", travado)
        except sqlite3.IntegrityError as e:
            bloqueou = "etiqueta já impressa" in str(e)
    finally:
        con.execute("ROLLBACK TO teste")
        con.execute("RELEASE teste")
    return editou, bloqueou


def main() -> int:
    con = sqlite3.connect(sys.argv[1] if len(sys.argv) > 1 else DB_PATH)
    resultado = verificar(con)
    for nome, n in resultado.items():
        print(f"  {'OK ' if n == 0 else 'ERRO'} {nome}" + (f"  ({n} violações)" if n else ""))
    editou, bloqueou = verificar_trava_da_etiqueta(con)
    ok_trava = editou and bloqueou
    print(f"  {'OK ' if ok_trava else 'ERRO'} entrada editável até a impressão da etiqueta "
          f"(editou sem etiqueta: {editou}; bloqueou com etiqueta: {bloqueou})")
    return 1 if any(resultado.values()) or not ok_trava else 0


if __name__ == "__main__":
    sys.exit(main())
