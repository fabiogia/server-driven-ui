# 0014 — Etapa 5: Agente de IA com Google Gemini

- **Data:** 2026-12-01
- **Participantes:** Fabio e Claude Code

## Pergunta (Fabio)

> vou usar google gemini

(resposta à pergunta sobre qual provedor de IA usar na Etapa 5; ver [0013](0013-etapa-4-view-e-renderizador.md))

## Resposta (Claude Code)

### O que foi criado

| Arquivo | O que é |
|---|---|
| `agent/contexto.py` | Monta o que a IA sabe: regras do bloco e da view, o catálogo em texto (fatos, métricas, sinônimos, dimensões que combinam, valores permitidos) e 2 exemplos. Também adapta o schema ao subconjunto que o Gemini aceita |
| `agent/agente.py` | O laço **gera → valida → corrige** (`gerar_bloco`) e o `ModeloGemini` (SDK `google-genai`) |
| `agent/perguntar.py` | CLI: pedido em português → `saida/agente/<nome>.json` (bloco) + `.html` (tela) |
| `tests/test_agente.py` | 8 testes com um **modelo falso**: rodam sem rede e sem chave |
| `requirements.txt` | + `google-genai` |

```bash
# PowerShell:  $env:GEMINI_API_KEY = "sua-chave"     (Google AI Studio)
python -m agent.perguntar "faturamento por segmento de cliente nos últimos 12 meses"
```

### Como o agente funciona

```
pedido ─► Gemini (catálogo + regras + schema) ─► JSON ─► validador ──ok──► compilador ─► tela
              ▲                                              │
              └──────── mensagens de erro (até 3 vezes) ◄────┘
```

1. **O que a IA recebe (instruções de sistema, cerca de 12 mil caracteres):**
   - só vocabulário de negócio;
   - para cada fato, as métricas e as dimensões que **combinam** com ele (a mesma matriz da etapa 1);
   - as dimensões com seus valores permitidos (ex.: `modalidade`: ATACADO | VAREJO);
   - as regras dos widgets (etapa 4) e a data de referência.
   - **Ela não vê tabelas nem SQL.**
2. **Structured Outputs:**
   - a resposta sai restrita ao schema gerado do catálogo (`response_json_schema`). Os `enum` de nomes impedem métricas inventadas.
   - O Gemini aceita só um subconjunto de JSON Schema. `schema_para_modelo` troca `oneOf` por `anyOf` e `const` por `enum`, e tira `pattern`, limites de tamanho etc.
   - O que escapar dessa rede é pego pelo validador. **A autoridade é sempre o nosso validador, não o modelo.**
   - Se a API recusar o schema, o agente avisa e segue só com "JSON + validador".
3. **Autocorreção:**
   - se o validador recusa, a IA recebe a própria resposta e a lista de erros, já com o caminho exato e a sugestão (`Você quis dizer 'faturamento'?`), e devolve o bloco completo corrigido.
   - Depois de 3 tentativas, desiste com `AgenteFalhou` e mostra os últimos erros.
4. **Segurança:**
   - a IA nunca escreve SQL. O bloco aprovado vai para o compilador, que gera SQL parametrizado numa conexão somente leitura.
   - Um pedido malicioso, no pior caso, vira um bloco válido do catálogo ou é recusado.
   - Permissões por usuário ficam para a etapa 6.

### Por que um "modelo falso" nos testes

O modelo é uma dependência trocável (qualquer objeto com `.gerar(...)`). Os testes usam respostas roteirizadas e cobrem:
- bloco certo de primeira;
- métrica com nome inventado, corrigida na 2ª tentativa: o teste confere que a mensagem de erro chegou ao modelo;
- erro semântico (faturamento por modalidade);
- resposta que não é JSON e resposta embrulhada em <code>```json</code>;
- desistência após o limite;
- o bloco gerado vira tela;
- o prompt contém todo o vocabulário;
- o schema adaptado não tem palavras que o Gemini recusa.

Assim o laço fica provado sem gastar chamadas.

### Verificação

- **89 testes** passando (8 novos).
- A configuração do Gemini com o schema adaptado é aceita pelo SDK (`google-genai` 3.6.1).
- **Ainda não houve chamada real ao Gemini:** a variável `GEMINI_API_KEY` não está definida nesta máquina.

### Pendências

- Fabio: criar a chave no Google AI Studio, definir `GEMINI_API_KEY` e rodar os primeiros pedidos reais.
- O modelo padrão é `gemini-2.5-flash`. Dá para trocar com `--modelo` ou com a variável `GEMINI_MODEL`.
- Depois: Etapa 6, as permissões (RBAC/RLS injetados pelo compilador).
