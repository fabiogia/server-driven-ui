# 0008 — Respostas: rolo físico, unidades, rendimento e corte

- **Data:** 2026-12-01
- **Participantes:** Fabio e Claude Code
- **Responde a:** [0007](0007-regra-de-negocio-rolos-atacado-varejo.md)
- **Situação:** respondida em [0009](0009-modelo-v2-rolos-precos-atacado-varejo.md)

## Pergunta (Fabio)

> cada rolo tem suas dimensões únicas: largura, comprimento, peso e gramatura. assim, cada rolo é um produto único, mas é apresentado para o cliente como um grupo montado por descrição + qualidade. na hora de comprar o cliente escolhe qual rolo irá comprar por inteiro (atacado) ou parcialmente (varejo). o rolo inteiro indica tudo o que resta do rolo, que pode ser de 100% ou valores inferiores.
> o rolo que já foi cortado para venda no varejo pode ter o restante vendido no atacado. um rolo pode ser cortado para múltiplas vendas. não existe corte mínimo e não existe rebarba. o cliente pode trocar a mercadoria somente no atacado (rolo inteiro ou rolo parcial).
> o saldo de tecido é atualizado após cada venda, principalmente o peso. na separação da mercadoria é feito o corte e o resultado é pesado e subtraído do rolo.
> o tecido pode chegar do fornecedor em kg e em metros. a cada venda, a atualização é feita conforme a unidade de entrada.
> O rendimento é calculado, nunca digitado: Rendimento (m/kg) = 1000 / (Gramatura (g/m²) × Largura (m)). Ex.: 120 g/m² e 1,50 m → 5,556 m/kg.
> Conversões: metros = kg × rendimento; kg = metros / rendimento. Arredondamento de metragem ao centímetro (2 casas), de peso ao grama.
> Armazenar as dimensoes como valores inteiros para evitar erros de arredondamento. peso em gramas e comprimento em centimetros.
> Não precisa mudar o texto livre da qualidade. Na tela poderemos sugerir correções. Na hora da tela a gente vai pensar nisso.

## Resposta (Claude Code)

### Regras consolidadas

| # | Regra |
|---|---|
| R1 | Cada rolo físico é um produto único, com largura, comprimento, peso e gramatura próprios. |
| R2 | Para o cliente, os rolos aparecem agrupados por **descrição + qualidade**. |
| R3 | **Atacado** = o cliente leva tudo o que resta do rolo (100% ou menos). **Varejo** = leva parte do rolo. |
| R4 | Um rolo pode ser cortado para várias vendas de varejo, e o que sobra pode ser vendido no atacado. Não há corte mínimo nem rebarba. |
| R5 | Troca só no atacado (rolo inteiro ou parcial). |
| R6 | Na separação, o corte é pesado e o resultado é subtraído do rolo. O saldo é atualizado a cada venda. |
| R7 | O rolo entra em KG ou em M, e as baixas seguem a unidade de entrada. |
| R8 | Rendimento (m/kg) = 1000 / (gramatura × largura em m). É **sempre calculado**, nunca digitado. |
| R9 | Armazenamento em inteiros: peso em **gramas**, comprimento em **centímetros**. Arredondamento ao centímetro e ao grama. |
| R10 | A qualidade fica como texto livre, como foi digitada. Sugestões de correção ficam para a tela. |

### Conversões em inteiros (proposta do Claude)

Com largura em cm (`L`), gramatura em g/m² (`G`), peso em g e comprimento em cm:

- `comprimento_cm = round(peso_g × 10000 / (G × L))`
- `peso_g = round(comprimento_cm × G × L / 10000)`

Conferência com o exemplo: G = 120, L = 150 cm, 1 kg = 1000 g → 1000 × 10000 / 18000 = 555,56 → **556 cm = 5,56 m** (rendimento 5,556 m/kg ✓).

### Perguntas que restaram

1. **Identificação do rolo físico.** Fornecedor + item da NF + qualidade se repete para vários rolos físicos. Proposta: cada rolo recebe também um número próprio (etiqueta sequencial), e o trio vira o "código de origem" do rolo.
2. **De onde vem a "descrição" do grupo.** É a descrição da NF do fornecedor, ou uma descrição interna da loja? Se dois fornecedores mandam o mesmo tricoline azul 1A, os rolos aparecem no mesmo grupo para o cliente? Proposta: descrição interna (a mercadoria atual), vinculada pelo estoquista na entrada.
3. **Preço.** Ainda em aberto. Proposta: preço por grupo (descrição + qualidade) com dois valores, varejo por metro e atacado por unidade de controle do rolo (kg ou m), com o atacado mais barato.
4. **Troca no atacado.** Ela entra no modelo agora (devolução do rolo ao estoque e crédito ou abatimento no contas a receber) ou fica para depois?
5. **Varejo de rolo controlado em KG.** Proposta: o cliente pede metros e o cortador pesa o corte. O item guarda o comprimento e o peso, e a baixa no rolo é feita pelo peso.
