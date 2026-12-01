# 0011 — Confirmação: 4 preços informados e uso do rendimento

- **Data:** 2026-12-01
- **Participantes:** Fabio e Claude Code
- **Responde a:** [0010](0010-modelo-v3-rolo-e-item-da-nf.md)

## Pergunta (Fabio)

> o usuário informará sempre os 4 preços de venda. o rendimento será usado para calcular e apresentar para o cliente que está comprando.

## Resposta (Claude Code)

### Regras confirmadas

| # | Regra |
|---|---|
| R26 | O usuário **sempre** informa os 4 preços de atacado do rolo: kg à vista, kg a prazo, m à vista, m a prazo. O sistema não converte preço entre unidades. |
| R27 | O **rendimento** serve para calcular e **apresentar ao cliente** durante a compra (ex.: quantos metros há num quilo daquele rolo; quanto pesa o corte pedido em metros). |

### Impacto

- **Banco:** nenhuma mudança. O schema v3 já guarda os 4 preços digitados. A `vw_rolo` já calcula o rendimento (`rendimento_m_kg`) e os 4 preços de varejo.
- **Interpretação de 0010 confirmada:** a leitura "4 preços de atacado informados, 4 de varejo calculados" estava certa.
- **Apresentação ao cliente:** é tela, e fica para a **etapa 4** (bloco `view` + renderizador). Um widget de "ficha do rolo" poderá mostrar o saldo em m e kg, o rendimento e as equivalências calculadas na hora.

### Pendência (continua)

`db/erp_tecidos.db` ainda está aberto no **DBeaver**. O arquivo no disco é o banco **v1**. Para gravar o v3: desconectar e rodar `python db/gerar_dados.py`.
