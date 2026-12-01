# 0010 — Modelo v3: rolo = item da NF = SKU

- **Data:** 2026-12-01
- **Participantes:** Fabio e Claude Code
- **Responde a:** [0009](0009-modelo-v2-rolos-precos-atacado-varejo.md) (corrige as interpretações do Claude)

## Pergunta (Fabio)

> 1 - o código do produto do fornecedor não se repete porque cada rolo tem uma nuance. Nós não trataremos as nuances neste momento. cada NF tem uma linha por SKU.
> 2 - o sku no sistema é único, pois varias dimensoes, qualidade e nuance. Não se preocupe com a nuance. o código do rolo físico é gerado pelo sistema e deve ser único.
> 3 - o preço é por rolo. cada item da NF é um rolo. o sistema deve calcular somente o preço no varejo por kg e por m. não calcular usando a qualidade. a qualidade é uma informação inserida manualmente na entrada da mercadoria.
> 4 - o cliente escolhe o rolo na hora da compra. ele já sabe o peso e o comprimento restante. se faltar tecido no rolo, ou encontra outro rolo com mesma qualidade e nuance, ou cancela o item no pedido.
> 5 - de acordo.
> 6 - você não se preocupa com o texto da qualidade informado. é um problema do usuário se informar errado. ela vai poder editar a entrada da nf posteriormente até que imprima as etiquetas dos rolos.
> 7 - nada é alterado no rolo quando a venda é cancelada e não houve cortes. o sistema não tem que tratar a exceção de cancelamento após o início do corte para separação.

## Resposta (Claude Code)

### Regras consolidadas (substituem as interpretações de 0009)

| # | Regra |
|---|---|
| R18 | **Item da NF = rolo = SKU.** O código do item do fornecedor não se repete (cada rolo tem uma nuance, que não será tratada agora). |
| R19 | SKU = código do fornecedor + código do item na NF, único no sistema. |
| R20 | O sistema gera um **código do rolo** único (vai na etiqueta). |
| R21 | **Preço por rolo.** O usuário informa o atacado; o sistema calcula **somente o varejo** (+10%), por kg e por m. A qualidade não entra em nenhum cálculo. |
| R22 | O cliente escolhe o rolo sabendo o saldo. Se faltar tecido, pega outro rolo do mesmo grupo (descrição + qualidade) ou o item sai do pedido. |
| R23 | Qualidade é texto livre; erro de digitação é responsabilidade do usuário. |
| R24 | A **entrada pode ser editada até a impressão das etiquetas** dos rolos. |
| R25 | Venda cancelada antes do corte não altera o rolo. Cancelamento após o início do corte não será tratado. |

**Interpretação do Claude, confirmada em [0011](0011-confirmacao-precos-e-rendimento.md).** "No produto que chegou por kg, preço por kg à vista e a prazo, e a mesma coisa por metro" foi lido como: o usuário informa **4 preços de atacado por rolo** (kg à vista, kg a prazo, m à vista, m a prazo). O sistema calcula os 4 de varejo.

### O que mudou

**Banco (schema v3):**

- Saem `sku`, `nf_entrada_item` e `preco`. A tabela `rolo` **é** o item da NF:
  - código do rolo (gerado), código do item na NF, descrição da NF, categoria, qualidade;
  - unidade de entrada, valor unitário e custo;
  - dimensões e saldos (cm e g);
  - 4 preços de atacado;
  - `etiqueta_impressa_em`.
- O SKU único é garantido por `UNIQUE (fornecedor_id, codigo_item)`. Uma **FK composta** `(nf_entrada_id, fornecedor_id) → nf_entrada(id, fornecedor_id)` garante que o fornecedor do rolo é o da NF.
- **Trigger `trg_rolo_entrada_travada`.** Depois que a etiqueta é impressa, o banco recusa alterar os dados da entrada (qualidade, dimensões, descrição, custo…). Saldo e preços continuam editáveis.
- **`vw_rolo`** calcula o SKU, o rendimento, os 4 preços de varejo e a situação do rolo.

**Lição: dinheiro também em inteiros.** A primeira geração teve 1 divergência: 38,75 × 1,10 = 42,625, que em ponto flutuante vira 42,6249999…. O Python arredondou para 42,62 e o SQLite para 42,63. Agora o varejo é calculado em **centavos inteiros** dos dois lados: `(centavos × 11 + 5) / 10`. É o mesmo princípio que o Fabio pediu para as dimensões.

**Gerador:**

- Cada rolo entra como uma linha da NF, com código próprio do fornecedor.
- O usuário "digita" os preços de atacado. O gerador simula que ele põe preço menor em 2A/LI, mas isso é comportamento do usuário, não cálculo do sistema.
- No varejo, se o rolo escolhido não tem tecido suficiente, a simulação tenta outro do grupo ou descarta o item.
- A última NF (01/12/2026) fica com **etiquetas pendentes**, ou seja, com a entrada editável.

**Verificador:** 16 regras, todas OK. Entre elas:

- a trava da etiqueta foi testada de verdade: editou o rolo pendente e o banco bloqueou o rolo impresso;
- o preço de cada item bate com o do rolo (atacado) ou com o atacado + 10% (varejo);
- o custo dos rolos esgotados fecha exatamente com a soma dos cortes.

**Catálogo:**

- Os fatos `estoque_rolos` e `compras` usam a mesma tabela (`rolo`), com perguntas diferentes: quanto resta × quanto entrou.
- Dimensões novas: `codigo_rolo` e `etiqueta` (pendente/impressa).
- "Compras por qualidade" agora é válido, porque a qualidade é digitada na entrada. Já "compras por modalidade" é recusado.

**Testes:** 39, todos passando.

### Números (v3)

| | |
|---|---|
| Rolos comprados | 14.786 (R$ 17,09 mi) |
| Vendas / faturamento | 4.891 faturadas / R$ 29,59 mi |
| Estoque fecha nas duas unidades | 956.671,64 m comprados = 923.779,07 m vendidos + 32.892,57 m em estoque |
| | 281.686,248 kg comprados = 273.330,509 kg vendidos + 8.355,739 kg em estoque |
| Custo | R$ 17,09 mi comprados = CMV R$ 16,39 mi + estoque R$ 0,70 mi |

### Pendência

`db/erp_tecidos.db` continua aberto no **DBeaver**. Para gravar o v3: desconectar e rodar `python db/gerar_dados.py`.
