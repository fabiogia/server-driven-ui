# 0005 — Etapa 1: Catálogo semântico

- **Data:** 2026-12-01
- **Participantes:** Fabio e Claude Code

## Pergunta (Fabio)

> sim

(aprovação para começar a Etapa 1 do roteiro em [0004](0004-roteiro-gradual-meta-linguagem.md))

## Resposta (Claude Code)

### O que foi criado

| Arquivo | O que é |
|---|---|
| `semantic/catalogo.yaml` | O catálogo: parâmetros, relacionamentos, fatos (com métricas) e dimensões |
| `semantic/validar_catalogo.py` | Prova o catálogo contra o banco real. Rodar: `python -m semantic.validar_catalogo` (comando atualizado na etapa 2) |
| `requirements.txt` | Dependência: PyYAML |

### Os 4 conceitos do catálogo

1. **Fato e grão.** Fato é "o que se mede" e o grão diz o que é uma linha. São 5 fatos: `vendas` (1 pedido), `itens_vendidos` (1 item do pedido), `titulos` (1 parcela), `recebimentos` (1 baixa) e `metas` (1 filial × mês). Cada métrica pertence a **um** fato. Por isso o faturamento soma `venda.valor_total` (grão pedido), enquanto a margem soma itens (grão item).
2. **Relacionamentos só N:1.** O compilador só anda do fato para "cima" (item → venda → cliente). Um JOIN assim nunca duplica linhas do fato e evita o erro clássico de somar o valor da venda junto com os itens e contar cada venda N vezes. O relacionamento `titulo_receber.cliente_id` ficou de fora de propósito, para haver um único caminho até o cliente.
3. **Compatibilidade fato × dimensão.** Uma dimensão só pode ser usada com um fato se a tabela dela for alcançável a partir do fato. Exemplos: "categoria de tecido" existe para `itens_vendidos`, mas não para `titulos` (um título não tem tecido). "Vendedor" não existe para `metas` (a meta é por filial). O validador imprime essa matriz, e é ela que vai impedir a IA de pedir combinações sem sentido.
4. **O tempo é relativo ao fato.** `mes` usa `{data}`, que vira a data principal de cada fato: emissão para vendas, vencimento para títulos, pagamento para recebimentos e `ano_mes` para metas. "Recebido por mês" e "a vencer por mês" usam a mesma dimensão, cada uma com a data certa.

Outros detalhes didáticos:

- **Parâmetro `:data_referencia`.** Saldo vencido e faixa de atraso dependem do "hoje" da análise. Ele entra como parâmetro nomeado, nunca concatenado no SQL (segurança).
- **`exige_dimensao_uma_de`.** `quantidade_vendida` soma metros e quilos, então só faz sentido aberta por unidade, mercadoria ou categoria. O catálogo registra essa regra para o compilador cobrar.
- **`sinonimos`.** Ajudam a IA (etapa 5) a mapear "inadimplência" para `saldo_vencido`, "CMV" para `custo_mercadoria` etc.
- **Comparar fatos diferentes** (ex.: faturamento × meta) **não** é feito com JOIN entre fatos. Cada fato é consultado separadamente e os resultados são unidos pelas dimensões em comum (filial, mês). Isso fica para o compilador na etapa 3.

### Resultado da validação

- 21 métricas e 22 dimensões; 100 consultas executadas sem erro.
- Os números fecham entre fatos diferentes:
  - faturamento = receita dos itens = valor dos títulos = **R$ 64.652.502,21**
  - recebido (R$ 53,61 mi) + saldo em aberto (R$ 11,04 mi) = R$ 64,65 mi
  - saldo em aberto = vencido (R$ 4,51 mi) + a vencer (R$ 6,52 mi)
- A função `montar_joins` do validador é o embrião do compilador: lê as tabelas citadas no SQL e descobre os JOINs sozinha (BFS no grafo de relacionamentos).

### Próximo passo

Etapa 2: **gramática da consulta**, o JSON Schema do bloco que a IA vai emitir, com 3 exemplos escritos à mão a partir do catálogo.
