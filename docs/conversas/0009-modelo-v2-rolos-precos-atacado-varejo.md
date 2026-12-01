# 0009 — Modelo v2: SKU, rolos, preços, atacado e varejo

- **Data:** 2026-12-01
- **Participantes:** Fabio e Claude Code
- **Responde a:** [0008](0008-respostas-rolo-fisico-unidades-rendimento.md)
- **Atenção:** as interpretações deste registro foram corrigidas pelo Fabio em [0010](0010-modelo-v3-rolo-e-item-da-nf.md) (modelo v3).

## Pergunta (Fabio)

> sku: codigo do fornecedor + codigo do item na nf. o codigo do item na nf é único por item e por nf.
> a descrição é a mesma da nf do fornecedor.
> os preços são informados pelo usuário. no produto que chegou por kg, preço de venda no atacado por kg à vista e a prazo. e a mesma coisa por metro. o preço no varejo é atacado + 10%.
> troca: fica para depois.
> 5 - a baixa no rolo é feita por gramas e centímetros. as duas unidades são armazenadas no rolo. a venda pode ser feita independentemente de como foi comprada. a venda é feita por metro e kg.

## Resposta (Claude Code)

### Decisões do Fabio (somadas às regras R1–R10 de 0008)

| # | Regra |
|---|---|
| R11 | **SKU** = código do fornecedor + código do item na NF do fornecedor. |
| R12 | A descrição do produto é a da NF do fornecedor. |
| R13 | Preço informado pelo usuário: atacado à vista e a prazo, por kg (produto que entrou em KG) ou por metro (produto que entrou em M). |
| R14 | **Varejo = atacado + 10%.** |
| R15 | Troca: fora do escopo por enquanto. |
| R16 | O rolo guarda saldo em **cm e em g**; os dois são abatidos a cada corte. |
| R17 | A venda pode ser em metro ou em kg, independente da unidade de entrada. |

### Interpretações do Claude (para o Fabio conferir)

- **Código do item.** "Único por item e por NF" foi lido como o código do produto do fornecedor (o cProd da NF-e): identifica o produto e aparece uma vez por NF. A constraint `UNIQUE (nf_entrada_id, sku_id)` garante isso.
- **Rolo físico.** Cada rolo recebe uma etiqueta própria (`R000123`), porque vários rolos físicos compartilham o mesmo SKU e a mesma qualidade.
- **Chave do preço.** O preço fica por **SKU + qualidade** (2A e LI mais baratos), com histórico de vigência (reajustes em jul/25, jan/26 e jul/26).
- **Venda em unidade diferente da entrada.** O preço é convertido pelo **rendimento do próprio rolo**: R$/m = R$/kg ÷ rendimento; R$/kg = R$/m × rendimento.
- **Medidas do corte.** No varejo, o cortador mede **e** pesa o corte. Se a venda é em metro, o comprimento é o pedido e o peso é medido; se é em kg, o contrário. A cobrança usa a medida da unidade de venda.
- **Pedido maior que o saldo.** Se o cliente pede no varejo mais do que resta no rolo, leva o rolo todo (atacado do restante).
- **Custo do item.** Proporcional ao peso cortado. No atacado, o item leva o custo que resta do rolo, então o custo do rolo fecha exatamente.
- **Venda cancelada.** Não abate saldo do rolo.
- **Categoria.** `categoria_tecido` virou uma classificação interna do SKU (não vem da NF), só para análise.
- **Qualidade com variações de digitação.** O gerador grava ~4% dos rolos com variações (`1a`, `1 A`, `1ª`, `L.I.`…), para a tela futura sugerir correções.

### O que mudou

**Banco (`db/schema.sql` v2).** Novas tabelas:

```
fornecedor ─┐
            ├─ sku (fornecedor + codigo_item, descrição da NF) ── preco (sku + qualidade + vigência)
categoria ──┘        │
nf_entrada ── nf_entrada_item (1 SKU por NF, qtd em g ou cm) ── rolo (físico: largura, gramatura,
                                                                      comprimento e peso inicial/saldo)
venda ── venda_item (1 rolo; ATACADO|VAREJO; unidade M|KG; corte em cm e g; custo) ──┘
```

- `mercadoria` deixou de existir e foi substituída por `sku` + `rolo`.
- `vw_rolo` calcula o **rendimento** (`100000 / (gramatura × largura_cm)`), a unidade de controle e a situação (INTEIRO/CORTADO/ESGOTADO). O rendimento nunca é armazenado.
- `condicao_pagamento.a_prazo` decide entre preço à vista e preço a prazo.

**Gerador.** Simula o estoque dia a dia: compra inicial, reposição quando um SKU fica com menos de 3 rolos, cortes de varejo, atacado do restante e preço vigente na data. Também aceita um destino alternativo: `python db/gerar_dados.py <arquivo.db>`.

**Verificador novo (`python -m db.verificar_dados`).** São 15 regras de negócio conferidas por SQL, todas OK:

- saldo do rolo (cm e g) = inicial − cortes faturados;
- a medida derivada é a conversão exata da medida da NF;
- atacado zera o rolo nas duas unidades;
- nenhuma venda de rolo esgotado nem anterior à entrada;
- varejo = atacado + 10%;
- totais da NF, da venda e das parcelas;
- custo dos cortes ≤ custo do rolo.

**Catálogo.**

- Novos fatos: `estoque_rolos` (posição atual) e `compras` (NF de entrada).
- Métricas novas: metros/kg vendidos, rolos atendidos, preço médio por unidade de venda, metros/kg/valor em estoque, rendimento médio, valor comprado e custo médio da NF.
- Dimensões novas: `produto`, `codigo_sku`, `fornecedor`, `qualidade`, `grupo_venda` (descrição + qualidade, como o cliente vê), `situacao_rolo`, `unidade_entrada`, `modalidade` e `unidade_venda`.

**Gramática e testes.**

- Exemplo 02 refeito (margem por categoria × modalidade e preço por qualidade); exemplo 04 novo (estoque como vitrine + compras por fornecedor).
- 37 testes: os 15 do banco, que geram um banco temporário, e 22 da gramática.
- Lições novas nos testes:
  - "faturamento por modalidade" é recusado (modalidade é do item, não do pedido; use `receita_itens`);
  - "compras por qualidade" é recusado (a NF não informa a qualidade).

### Números do banco v2

| | |
|---|---|
| Fornecedores / SKUs | 7 / 75 |
| NFs de entrada / itens / rolos | 1.131 / 1.679 / 14.478 |
| Vendas / itens | 5.104 / 17.580 |
| Faturamento (jan/25–nov/26) | R$ 29,34 mi |
| Compras | R$ 17,22 mi = CMV (R$ 16,51 mi) + estoque a custo (R$ 0,72 mi) |
| Estoque atual | 530 rolos (381 inteiros), 39.437 m e 8.530 kg |
| Atacado × varejo (receita) | R$ 27,2 mi × R$ 2,2 mi; margem 43,4% × 47,4% |

### Pendência

O arquivo `db/erp_tecidos.db` estava aberto no **DBeaver** e o Windows bloqueou a substituição. Para gravar o banco v2: desconectar o DBeaver e rodar `python db/gerar_dados.py`.
