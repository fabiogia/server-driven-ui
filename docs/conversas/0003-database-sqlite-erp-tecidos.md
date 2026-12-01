# 0003 — Database SQLite local de um ERP de tecidos

> **Nota:** este registro descreve o banco **v1**. O modelo foi substituído pelo v2 (SKU, rolos, atacado/varejo) em [0009](0009-modelo-v2-rolos-precos-atacado-varejo.md).

- **Data:** 2026-12-01
- **Participantes:** Fabio e Claude Code

## Contexto

Na resposta anterior, o Claude perguntou se a meta-linguagem rodaria sobre um ERP real ou sobre um ERP de demonstração. Este pedido responde à pergunta: vamos começar com um **ERP de demonstração em SQLite**.

## Pergunta (Fabio)

> antes de tudo, quero que você me você crie um database sqlite local com a estrutura e dados deste cenário:
> erp de tecidos com mercadoria + venda + cadastro de cliente + estrutura minima de contas a receber por causa das vendas.

## Resposta (Claude Code)

Criei três arquivos em `db/`:

| Arquivo | O que é |
|---|---|
| `db/schema.sql` | DDL do banco (tabelas, chaves, CHECKs, índices) |
| `db/gerar_dados.py` | Gera os dados fictícios com seed fixa (reproduzível). Rodar: `python db/gerar_dados.py` |
| `db/erp_tecidos.db` | O banco gerado (~3,5 MB) |

### Estrutura

- **Cadastro de cliente:** `cliente` (PF/PJ, CPF/CNPJ com dígito verificador válido, segmento, cidade/UF, limite de crédito, data de cadastro).
- **Mercadoria:** `categoria_tecido` e `mercadoria` (composição, gramatura, largura, cor, unidade **M** ou **KG**, custo, preço, estoque).
- **Venda:** `venda` (cabeçalho), `venda_item` (itens, com o custo na data para cálculo de margem) e `condicao_pagamento` (à vista, 30, 30/60, 30/60/90, 28/56/84/112).
- **Contas a receber (mínimo):** `titulo_receber` (um por parcela da venda) e `recebimento` (baixas, com juros quando há atraso).
- **Extras por decisão minha:** `filial`, `vendedor` e `meta_venda`. Não foram pedidos, mas sem eles o exemplo da proposta ("faturamento por filial comparado com a meta, por região") não teria dados.

### Dados gerados (jan/2025 a nov/2026; posição do contas a receber em 01/12/2026)

| Tabela | Linhas |
|---|---|
| filial / vendedor | 5 / 12 |
| categoria_tecido / mercadoria | 10 / 67 |
| cliente | 180 |
| venda / venda_item | 4.957 / 12.362 |
| titulo_receber / recebimento | 11.371 / 9.523 |
| meta_venda | 120 |

Comportamentos simulados para dar "outros pontos de vista" aos dados:

- Sazonalidade (janeiro fraco; picos em mar–mai e set–nov), crescimento de ~18% no período e reajuste de preços de ~7%.
- Perfil de compra por segmento: confecção compra malha e jeans em volume; costureira autônoma compra poucos metros e paga à vista; ateliê compra seda e linho.
- Clientes com perfis de pagamento pontual, que atrasa e inadimplente. Isso gera títulos vencidos, pagamentos parciais e juros.
- 3% das vendas canceladas, com os títulos correspondentes cancelados.

### Verificações executadas (todas OK)

- `PRAGMA integrity_check` = ok; `PRAGMA foreign_key_check` sem violações.
- O total de cada venda bate com a soma dos itens e com a soma das parcelas.
- O `valor_recebido` de cada título bate com a soma dos recebimentos.
- Nenhuma venda antes do cadastro do cliente e nenhum recebimento antes da emissão do título.

Números para referência: faturamento de R$ 32,0 mi (2025) e R$ 32,6 mi (jan–nov/2026). Em 01/12/2026 há R$ 4,51 mi vencidos em aberto (926 títulos) e R$ 6,52 mi a vencer.

Observação: o "vencido" não é gravado como status. Ele é derivado de `data_vencimento < data de referência` com status `ABERTO`/`PARCIAL`, como num ERP real.
