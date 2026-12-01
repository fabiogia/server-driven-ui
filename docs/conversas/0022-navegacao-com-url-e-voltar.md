# 0022 — Navegação: URL por tela, botão Voltar e "← Início"

- **Data:** 2026-12-01
- **Participantes:** Fabio e Claude Code

## Pergunta (Fabio)

> funcionou, a API subiu. agora quero melhorar a navegação. quando clico em um dos balões dos exemplos prontos sem IA, fecho a página, mas não consigo voltar na página anterior.

## Resposta (Claude Code)

### Causa

O app trocava a tela só no estado do React, sem mudar a URL. Para o navegador era sempre a mesma página, então o **Voltar** saía do app, e não existia um caminho de volta para o início.

### Solução: cada tela tem a sua URL (sem biblioteca de rotas)

| URL | Tela |
|---|---|
| `/` | início (boas-vindas e exemplos) |
| `/?exemplo=<nome>` | exemplo pronto (sem IA) |
| `/?pergunta=<id>` | pergunta do histórico (recompila o bloco salvo, sem IA) |

- `web/src/rota.ts` (novo): `lerRota`, `urlDe`, `mesmaRota` e `nomeExemplo`.
- `web/src/App.tsx`:
  - `navegar(rota)` faz `history.pushState` e carrega a tela;
  - o evento `popstate` trata **Voltar/Avançar**;
  - ao abrir, a página lê a URL, então **F5** e links salvos abrem a mesma tela;
  - depois de uma pergunta nova, a URL vira `?pergunta=<id>` reaproveitando a tela que já veio pronta, sem recarregar;
  - respostas atrasadas são descartadas quando o usuário navega rápido;
  - o título da aba acompanha a tela.
- **Barra de navegação** fixa no topo da área esquerda: "← Início / Exemplo: …" ou "/ Pergunta #id", com "carregando…" durante a busca.
- Os exemplos e o "← Início" viraram **links de verdade** (`<a href>`). O clique normal navega dentro do app, e Ctrl+clique ou o botão do meio abre em outra aba.

### Verificação

Página de teste temporária (iframe com o app, servida pelo Vite do Fabio, usando a API dele que estava rodando), com cliques e navegação simulados. Resultado:

1. início → `/`;
2. clique no exemplo 03 → `?exemplo=03-aging-contas-a-receber`, título "Contas a receber — aging…" e barra "← Início / Exemplo: aging contas a receber";
3. **Voltar** → início;
4. **Avançar** → de volta ao exemplo 03;
5. link **← Início** → início;
6. clique no exemplo 05 → ficha dos rolos;
7. **F5** → continua na ficha dos rolos.

`npm run build` sem erros. A página de teste foi apagada depois.
