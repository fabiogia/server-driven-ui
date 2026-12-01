# 0019 — App web em React com chat de perguntas e histórico

- **Data:** 2026-12-01
- **Participantes:** Fabio e Claude Code

## Pergunta (Fabio)

> é possível criar um projeto react para fazer a pergunta, a IA responder, a engine gerar o html e o projeto exibir o resultado? e as perguntas ficarem em um histórico em um chat na lateral direita?

## Resposta (Claude Code)

Sim, e foi construído. O plano foi aprovado antes da execução. As duas decisões de projeto ficaram com o padrão recomendado, porque as perguntas ficaram sem resposta:

- **O React desenha o JSON de tela**, em vez de mostrar o HTML pronto num iframe. Cada widget tem um componente. É o Server-Driven UI completo: o front só conhece o contrato de `render/montar_tela.py`.
- **O histórico fica no servidor**, em `db/historico.db`, um SQLite separado; o banco do ERP continua somente leitura. O histórico guarda o **bloco**, não os dados: reabrir uma conversa recompila o bloco com os dados atuais, sem chamar a IA.

### Arquitetura

```
web/ (React + Vite + TS)  ──/api──►  api/ (FastAPI)
  esquerda: a tela              POST /api/perguntas      → gerar_bloco (IA + validador) → montar_tela → histórico
  direita: chat/histórico       GET  /api/perguntas      → lista
                                GET  /api/perguntas/{id} → reabre (recompila, sem IA)
                                GET  /api/exemplos[/nome]→ exemplos prontos (testar sem chave)
```

### Arquivos

| Arquivo | O que é |
|---|---|
| `api/app.py` | FastAPI. `criar_app()` com o modelo injetável. Respostas: 503 sem `GEMINI_API_KEY`; 422 quando a IA não chega a um bloco válido (registrado como "falhou"); 409 se um bloco salvo não valer mais |
| `api/historico.py` | Tabela `pergunta` (pedido, data, status, título, bloco, tentativas) |
| `web/src/api.ts` | Tipos do contrato (Tela, Widget, Dados) e chamadas à API |
| `web/src/formatar.ts` | Formatação pt-BR e `series()`, portados do `render/template.html` |
| `web/src/widgets/*` | `Kpi`, `Barras`, `Linhas`, `Tabela` (ordenável), `FichaRolo` (calculadora metro↔kg cobrando na unidade escolhida) |
| `web/src/components/Tela.tsx` | Registro de widgets. Tipo desconhecido vira aviso, e o erro de um widget não derruba a tela |
| `web/src/components/Chat.tsx` | Chat na lateral direita: bolha do pedido e bolha da IA (título, tentativas, hora). Clicar na bolha reabre a tela |
| `tests/test_api.py` | 5 testes com modelo falso; `tests/modelo_falso.py` é compartilhado com `test_agente.py` |

### Como rodar

```bash
# terminal 1 (raiz do projeto) — a pergunta real exige a chave
export GEMINI_API_KEY="sua-chave"            # PowerShell: $env:GEMINI_API_KEY = "sua-chave"
python -m pip install -r requirements.txt
uvicorn api.app:app --reload                 # API em http://localhost:8000 (documentação em /docs)

# terminal 2
cd web && npm install && npm run dev         # app em http://localhost:5173
```

Sem a chave, o app abre normalmente. Os exemplos prontos funcionam (botões na tela inicial, ou `?exemplo=<nome>` na URL), e uma pergunta mostra o aviso de que falta a `GEMINI_API_KEY`.

### Verificação

- `pytest`: **94 passed**, 5 deles novos da API:
  - a pergunta vira tela e entra no histórico;
  - a correção da IA na 2ª tentativa;
  - reabrir não chama a IA;
  - a falha vira 422 e fica registrada;
  - sem chave vira 503;
  - os exemplos funcionam e um nome inválido dá 404;
  - nenhum SQL vai para o front.
- `npm run build`: TypeScript sem erros.
- Teste ponta a ponta com a API de demonstração. O modelo falso erra o nome de uma métrica e se corrige. Screenshots com o Edge headless mostram:
  - a tela do exemplo 01 à esquerda e o chat com 2 perguntas ("corrigido em 2 tentativas") à direita;
  - a tela inicial com os exemplos;
  - a ficha dos rolos.
- Bug encontrado no teste e corrigido: o `useEffect` de rolagem do chat devolvia um valor, o que no React quebra a montagem e deixava a página em branco.

### Pendente

- Pergunta real com o Gemini: depende da chave do Fabio.
- Etapa 6: permissões, depois.
