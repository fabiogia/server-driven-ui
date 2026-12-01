# 0013 — Etapa 4: Bloco `view` e renderizador (Server-Driven UI)

- **Data:** 2026-12-01
- **Participantes:** Fabio e Claude Code

## Pergunta (Fabio)

> sim

(aprovação para seguir para a Etapa 4 do roteiro em [0004](0004-roteiro-gradual-meta-linguagem.md))

## Resposta (Claude Code)

### O que foi criado

| Arquivo | O que é |
|---|---|
| `grammar/gerar_schema.py` | A gramática ganhou o bloco `view`, com 5 tipos de widget |
| `grammar/validar_bloco.py` | Regras semânticas da view (`validar_view`) |
| `render/montar_tela.py` | **Servidor:** executa as consultas e monta o **JSON de tela** (widgets + dados) |
| `render/template.html` | **Front:** renderizador genérico em HTML + JS puro (SVG, sem bibliotecas), claro/escuro |
| `render/gerar_html.py` | Gera `saida/<bloco>.html` com o JSON de tela embutido |
| `grammar/exemplos/*.json` | Os 4 exemplos ganharam `view`; **05 novo**: ficha dos rolos para o cliente |
| `semantic/catalogo.yaml` | Métricas de preço do rolo (atacado e varejo à vista, R$/m e R$/kg) para a ficha |
| `tests/test_view.py` | 20 testes da view, do JSON de tela e do HTML |

```bash
python -m render.gerar_html grammar/exemplos/*.json   # abre saida/*.html no navegador
```

### A ideia central: o servidor descreve, o front só desenha

```
bloco (consultas + view) ──► servidor: valida, compila, executa ──► JSON de TELA ──► front genérico desenha
```

- **JSON de tela:** cada widget leva a descrição visual (tipo, título, largura, eixo, séries…) e os dados prontos (colunas com rótulo e formato + linhas). **Não leva SQL**, e há um teste que garante isso.
- **O front não conhece** SQL, tabelas nem o catálogo. Ele tem um renderizador por tipo de widget. Um tipo desconhecido vira aviso na tela em vez de quebrar a página, o que permite evoluir o servidor antes do front.
- **Mudar uma tela = mudar o JSON.** Nenhum front novo precisa ser publicado. É isso que vai permitir à IA (etapa 5) "criar telas".
- No rodapé de cada página há "Ver o JSON da tela", para enxergar exatamente o que o servidor enviou.

### Os widgets

| Tipo | Campos | Regras do validador |
|---|---|---|
| `kpi` | `metrica`, `comparar_com` (opcional: mostra o % atingido, ex.: faturamento × meta) | a consulta precisa ter **uma linha só** (sem dimensões) |
| `barras` | `eixo`, `series`, `quebra`, `cor_por`, `empilhar` | `quebra` exige uma única série; toda dimensão da consulta precisa ser usada (`eixo`/`quebra`/`cor_por`), senão cada barra viraria várias linhas |
| `linhas` | `eixo`, `series`, `quebra` | o eixo precisa ser **dimensão de tempo** |
| `tabela` | `colunas` (opcional) | as colunas precisam existir na consulta; no front, ordena ao clicar no cabeçalho |
| `ficha_rolo` | — | a consulta precisa ter `codigo_rolo` e `rendimento_medio`, `metros_em_estoque`, `kg_em_estoque` |

Todo widget tem `consulta` (o id), `titulo` e `largura` (1 a 4 colunas da grade), que são opcionais. O servidor preenche títulos e larguras padrão, e um bloco sem `view` vira uma tabela por consulta.

### A ficha do rolo (regra R27: rendimento apresentado ao cliente)

- Cada rolo do grupo aparece com saldo em m e kg, rendimento e preços de varejo à vista.
- **Calculadora:** o cliente digita metros e vê os quilos (`kg = m ÷ rendimento`), ou digita quilos e vê os metros (`m = kg × rendimento`).
- O total aparece **na unidade em que o cliente compra**. A primeira versão errava aqui: digitando kg, cobrava pelo R$/m. A simulação de digitação no navegador pegou o erro, e agora 2 kg × R$ 146,20 = R$ 292,40.
- Se o pedido passa do saldo, aparece o aviso: *"o rolo não tem tecido suficiente: escolha outro rolo do mesmo grupo"* (regra R22).

### Como foi verificado

- **81 testes** passando (20 novos).
- Screenshots das telas 01, 03 e 05 com o Edge headless:
  - a tela 01 (pedido original da proposta) mostra o KPI "103% da meta", barras realizado × meta com a bolinha da região, linhas mensais por filial e tabela;
  - a tela 03 mostra 4 KPIs, o aging empilhado por região e o top 10 de devedores.
- Calculadora testada por digitação simulada e conferida contra o banco: 10 m do rolo R0014189 = 1,669 kg (rendimento 5,992).
- Ajustes feitos depois de ver as telas: a bolinha de cor ficou colada ao nome, e os cabeçalhos de tabelas estreitas passaram a quebrar linha.

### Próximo passo

Etapa 5: **o agente de IA**. Ele recebe o pedido em português, conhece o catálogo e o schema e emite o bloco (consultas + view) com Structured Outputs. Se o validador recusar, a IA recebe as mensagens de erro e se corrige. A tela sai pelo mesmo caminho das etapas 3 e 4.
