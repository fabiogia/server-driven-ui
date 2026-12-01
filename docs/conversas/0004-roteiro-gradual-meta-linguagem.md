# 0004 — Roteiro gradual para construir a meta-linguagem

- **Data:** 2026-12-01
- **Participantes:** Fabio e Claude Code

## Pergunta (Fabio)

> vamos gerar as coisas gradativamente para eu ir aprendendo. qual a sua sugestão para "Próximo passo da meta-linguagem"?

## Resposta (Claude Code)

A sugestão é construir **de baixo para cima**, seguindo o caminho que um pedido percorre: dados → significado → consulta → SQL → tela → IA. Cada etapa entrega algo que roda sozinho e ensina um conceito. A IA entra só no fim, porque ela é apenas mais um "autor" de blocos JSON. Se a linguagem funciona quando escrita à mão, ela vai funcionar quando a IA escrever.

| Etapa | Entrega | Conceito aprendido |
|---|---|---|
| 0 ✅ | Banco SQLite do ERP de tecidos | O dado bruto (tabelas, joins) |
| 1 | **Catálogo semântico** (`semantic/catalogo.yaml`) | Traduzir tabela/coluna em linguagem de negócio: métricas, dimensões, joins |
| 2 | **Gramática da consulta** (JSON Schema + 3 exemplos escritos à mão) | O contrato: o que um bloco pode e não pode dizer |
| 3 | **Compilador** bloco → SQL parametrizado (Python + testes) | Por que a IA não escreve SQL: validação, segurança, joins automáticos |
| 4 | **Bloco `view` + renderizador** (HTML simples com KPI, gráfico e tabela) | Server-Driven UI: o servidor descreve a tela e o front só desenha |
| 5 | **Agente de IA** (prompt do usuário → bloco JSON com Structured Outputs) | A IA como tradutora presa ao catálogo e ao schema |
| 6 | **Permissões** (filtro por filial/papel injetado pelo compilador) | RBAC/RLS: a segurança fica fora do alcance da IA |

Escolha de stack (decisão do Claude, pode ser trocada): **Python** no backend, porque o gerador do banco já é Python. Frontend em HTML/JS puro na etapa 4, sem framework, para o conceito ficar visível.

### Próximo passo sugerido: Etapa 1 — Catálogo semântico

Um arquivo que diz o que os dados **significam**, com nomes que o usuário e a IA entendem. Esboço:

```yaml
metricas:
  faturamento:
    descricao: Valor total das vendas faturadas
    sql: SUM(venda.valor_total)
    filtro_fixo: venda.status = 'FATURADA'
    formato: moeda
  margem_percentual:
    sql: 1 - SUM(venda_item.custo_unitario * venda_item.quantidade) / SUM(venda_item.valor_total)
    formato: percentual
  saldo_vencido: ...
dimensoes:
  filial:   { sql: filial.nome }
  regiao:   { sql: filial.regiao }
  mes:      { sql: substr(venda.data_emissao, 1, 7), tipo: tempo }
  segmento_cliente: { sql: cliente.segmento }
relacionamentos:
  - venda.filial_id -> filial.id
  - venda.cliente_id -> cliente.id
```

Com isso, "faturamento por região por mês" deixa de exigir conhecer tabelas: são 1 métrica e 2 dimensões.
