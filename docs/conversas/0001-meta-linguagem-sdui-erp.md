# 0001 — Meta-linguagem para um agente de IA criar consultas com widgets em um ERP

- **Data do registro:** 2026-12-01
- **Origem:** interação anterior com outro agente de IA (fora deste repositório), trazida pelo Fabio como proposta inicial do projeto.

## Pergunta (Fabio)

> quero criar uma meta linguagem para que um agente de ia crie blocos de consulta com widgets visuais para novas consultas em um erp. como fazer isso? será útil quando eu quiser visualizar os dados de outro ponto de vista.

## Resposta (agente de IA externo)

Para permitir que um agente de IA gere consultas dinâmicas e renderize widgets visuais em um ERP sem alucinar tabelas ou quebrar a interface, a melhor arquitetura é o padrão **Server-Driven UI (SDUI)** combinado com uma **Camada Semântica** (DSL declarativa em JSON).

Em vez de deixar a IA escrever SQL livre ou código React/HTML direto, você cria um contrato estrito dividido em três pilares:

1. **Catálogo Semântico** (Dados)
2. **Gramática de Consulta** (Intent)
3. **Componentes Visuais** (UI)

### 1. Arquitetura da Meta-Linguagem (Fluxo de Ponta a Ponta)

1. **Prompt do Usuário:** "Quero ver o faturamento por filial comparado com a meta nos últimos 6 meses, destacado por região."
2. **Agente de IA (Tradutor):** lê o catálogo do ERP e emite um bloco na sua meta-linguagem (JSON validado por JSON Schema / Structured Outputs).
3. **Engine de Execução (Backend):** valida permissões (RBAC/RLS), traduz a meta-linguagem para SQL parametrizado seguro (evitando SQL Injection) e executa no banco.
4. **Renderizador (Frontend):** lê o bloco de `view` do JSON, instancia os widgets correspondentes (gráficos, KPIs, tabelas dinâmicas) e injeta os dados retornados.

```
Usuário ──prompt──▶ Agente IA ──bloco JSON──▶ Engine (valida + SQL seguro) ──dados──▶ Renderizador (widgets)
                       ▲
                       └── lê o Catálogo Semântico
```
