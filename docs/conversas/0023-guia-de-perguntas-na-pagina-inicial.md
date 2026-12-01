# 0023 — Guia "como fazer uma boa pergunta" na página inicial

- **Data:** 2026-12-01
- **Participantes:** Fabio e Claude Code

## Pergunta (Fabio)

> adicione uma explicação sobre como pensar em perguntas na hora de escrever no chat desta página. acho melhor colocar na página principal (lado esquerdo), ao invés de colocar no próprio chat.

## Resposta (Claude Code)

O guia ficou na página inicial, no lado esquerdo, como pedido. Tem quatro partes:

1. **Como fazer uma boa pergunta.** Explica que a IA não "pesquisa" o banco: ela traduz o pedido para um bloco de consulta usando o vocabulário do catálogo. Depois vem a fórmula, com uma cor para cada parte:
   `[o quê] [por] [quando] [filtro] [como mostrar]`
   - o quê = o número;
   - por = o recorte;
   - quando = o período;
   - filtro = o que entra ou fica de fora (opcional);
   - como mostrar = barras, evolução, top 10, comparação com a meta, ficha (opcional).

   Cada parte tem exemplos, e a data de referência (01/12/2026) explica como contam as datas relativas.
2. **Exemplos clicáveis.** São 6 perguntas, cada uma indicando que partes da fórmula usa. **O clique coloca o texto no campo do chat, com o cursor lá**, para ajustar antes de enviar. O envio não é automático, para não gastar chamadas da IA sem querer.
3. **Cuidados**, ou seja, por que uma pergunta falha:
   - só existe o que está no catálogo;
   - cada número tem os seus recortes (o faturamento é do pedido, então para produto, qualidade ou atacado/varejo use a "receita dos itens"; a meta é mensal);
   - o estoque é a posição de hoje;
   - uma pergunta gera uma tela;
   - o que fazer quando a IA não consegue.
4. **O que dá para perguntar.** Gerado a partir do catálogo pela rota nova `GET /api/catalogo`, então nunca fica desatualizado. Para cada assunto (vendas, itens vendidos, estoque, compras, contas a receber, recebimentos, metas), mostra os **números**, com sinônimos, e os **recortes que combinam**, em seções que abrem e fecham.

As **telas prontas** (exemplos sem IA) continuam no fim da página.

### Arquivos

- `api/app.py`: rota `GET /api/catalogo`. Devolve só rótulos e descrições de negócio, nada de tabela ou SQL. O dicionário `ASSUNTOS` dá o nome amigável de cada fato.
- `web/src/components/Guia.tsx` (novo), `web/src/App.tsx`, `web/src/components/Chat.tsx` (prop `sugestao` preenche e foca o campo), `web/src/api.ts` e `web/src/estilo.css`.
- `tests/test_api.py`: confere a data de referência, os rótulos, que a meta não tem "Dia" e que a resposta não traz SQL.

### Verificação

- `pytest`: 96 passed.
- `npm run build`: sem erros.
- Screenshot da página inicial com o guia completo.
- Teste de clique: o exemplo "Top 10 clientes…" foi para o campo do chat, com foco, e os 7 assuntos do catálogo apareceram. Testado com o Vite e a API do Fabio rodando; a API pegou a rota nova sozinha pelo `--reload`.
