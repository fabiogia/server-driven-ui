# 0007 — Regra de negócio: rolos, atacado e varejo

- **Data:** 2026-12-01
- **Participantes:** Fabio e Claude Code
- **Situação:** respondida parcialmente em [0008](0008-respostas-rolo-fisico-unidades-rendimento.md)

## Pergunta (Fabio)

> vou te passar uma particularidade do negócio. pode-se vender no atacado e no varejo. nas duas o cliente deve informar o rolo que quer comprar. no carrinho de compras podem ter itens de atacado e de varejo. no atacado ele compra X rolos e no varejo ele compra X metros de um rolo. cada rolo pode ser de um fornecedor e tem uma "qualidade" (que não vem informada na nf, mas o estoquista cadastra na entrada de mercadoria). A qualidade é um campo texto livre e, geralmente, é curto, como "1A" ou "2A" (de primeira e segunda linhas) ou "LI" (linha inferior). o identificador do rolo é codigo do fornecedor + codigo do item na nf do fornecedor + texto da qualidade. faça perguntas se tiver dúvidas.

## Resposta (Claude Code)

### Entendimento

- **Modalidade por item:** cada item da venda é **atacado** (quantidade em rolos) ou **varejo** (quantidade em metros de um rolo). Uma mesma venda pode misturar as duas.
- **O cliente escolhe o rolo**, não só a mercadoria, nas duas modalidades.
- **Identificador do rolo** = código do fornecedor + código do item na NF do fornecedor + qualidade.
- A **qualidade** ("1A", "2A", "LI"…) não vem na NF: o estoquista a digita na entrada de mercadoria.
- **Consequência:** o banco precisa de **fornecedor** e **entrada de mercadoria** (NF de entrada), que hoje não existem.

### Perguntas feitas

1. **Rolo físico × "tipo de rolo".** Pelo identificador, 10 rolos físicos do mesmo item, mesmo fornecedor e mesma qualidade (mesmo em NFs diferentes) recebem o **mesmo** identificador. Cada rolo físico precisa ser rastreado com sua própria metragem (ex.: um com 52,3 m e outro com 48,7 m, um já cortado no varejo e com 30 m restantes)? Ou o identificador funciona como um "lote/SKU" com saldo total em metros e quantidade de rolos?
2. **Preço no atacado.** No atacado o preço é por rolo (valor fechado) ou por metro, cobrando a metragem total do rolo com preço de atacado? E no varejo o preço por metro é maior que no atacado?
3. **Relação com a mercadoria atual.** A "mercadoria" (ex.: Tricoline Liso Azul Marinho) continua existindo como o produto que o cliente reconhece, e cada rolo aponta para uma mercadoria (vários fornecedores podendo vender a mesma)? Ou o rolo substitui a mercadoria?
4. **Malha vendida por quilo.** Hoje as malhas e o moletom estão em KG. No varejo de malha o cliente compra quilos de um rolo, ou tudo passa a ser em metros?
5. **Qualidade digitada livremente.** "1A", "1a" e "1ª" contariam como qualidades diferentes no identificador. Proposta: guardar o texto como foi digitado e usar uma versão normalizada (maiúsculas, sem espaços) no identificador e nos relatórios.
