# 0020 — Exibir o erro completo no app (descrição e stack trace)

- **Data:** 2026-12-01
- **Participantes:** Fabio e Claude Code

## Pergunta (Fabio)

> a apresentaçao deste erro não está clara. vc pode melhorar esta questão exibindo o erro correto. quando for para produção a gente trata de gravar isso em algum lugar. por enquanto, exiba todo o erro, descrição e stack trace. na área esquerda da tela só aparece
> Erro 500
>
> (tela inicial: "Consultas do ERP de tecidos / Faça uma pergunta no chat à direita…")
>
> no log do terminal:
>
> ```
> 15:59:04 [vite] http proxy error: /api/perguntas
> AggregateError
>     at internalConnectMultiple (node:net:1114:18)
>     at afterConnectMultiple (node:net:1667:5)
> ```

## Resposta (Claude Code)

### Causa do erro

O front, no `npm run dev`, encaminha `/api` para a API na porta 8000, mas **a API não estava rodando**. O Node tentou IPv6 e IPv4, as duas conexões foram recusadas (`ECONNREFUSED`) e ele juntou as falhas num `AggregateError`. O Vite então devolveu um 500 **vazio**, e o React só conseguiu mostrar "Erro 500".

Confirmado: a porta 8000 estava sem processo escutando. Para resolver, suba a API num segundo terminal, na raiz do projeto: `uvicorn api.app:app --reload`.

### O que mudou (modo desenvolvimento: mostrar tudo)

| Onde | Antes | Agora |
|---|---|---|
| `web/vite.config.ts` (proxy) | 500 vazio | **502** com JSON: mensagem, tipo e códigos (`ECONNREFUSED`), causa de cada tentativa, **dica** ("A API não está rodando… execute uvicorn…"), rota, origem e stack |
| `api/app.py` | exceção inesperada → 500 genérico | handler global devolve **tipo** (`modulo.Classe`), **mensagem**, **rota** e **stack trace do Python**. O 503 (sem chave) e o 422 (IA falhou) também trazem dica e stack/tentativas |
| `web/src/api.ts` | `ErroApi` só com status e mensagem | guarda status, texto do status, método, URL, detalhe estruturado e **corpo bruto**. Falha de rede (sem resposta HTTP) vira status 0 com o stack do navegador |
| `web/src/components/ErroPainel.tsx` (novo) | uma faixa com o texto curto | painel na área esquerda com: ação que falhou, HTTP status, mensagem, dica, requisição, origem, tipo, causa, rota, as **tentativas da IA** (erros e resposta de cada uma), **stack do servidor**, **stack do navegador** e a resposta bruta |

- A bolha do chat mostra a mensagem curta "(detalhes à esquerda)".
- Todos os erros do app passam pelo mesmo painel: perguntar, carregar o histórico, abrir uma pergunta antiga e abrir um exemplo.
- Ficou anotado no código que, **em produção**, isso vai para um log e o usuário recebe só uma mensagem curta com um id.

### Verificação

- `pytest`: 95 passed. O teste novo simula uma exceção dentro do modelo e confere tipo, mensagem, rota e stack na resposta 500.
- `npm run build`: sem erros. Foi preciso adicionar `@types/node` para tipar o `vite.config.ts`.
- Cenário do Fabio reproduzido (front rodando, API parada):
  - `POST /api/perguntas` → **HTTP 502** com `ECONNREFUSED 127.0.0.1:8000` e a dica;
  - o screenshot mostra o painel completo na área esquerda.
- O proxy aponta para `127.0.0.1` em vez de `localhost`, para o Node não precisar tentar IPv6 e IPv4.
