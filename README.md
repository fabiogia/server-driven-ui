# server-driven-ui

Meta-linguagem (DSL declarativa em JSON) para que um agente de IA monte blocos de consulta com widgets visuais sobre os dados de um ERP, no padrão **Server-Driven UI** + **Camada Semântica**.

Pilares:

1. **Catálogo Semântico** — o que existe nos dados (entidades, métricas, dimensões, permissões).
2. **Gramática de Consulta** — a intenção do usuário em JSON validado por JSON Schema.
3. **Componentes Visuais** — widgets (KPI, gráfico, tabela) que o frontend renderiza a partir do bloco `view`.

## Banco de demonstração (ERP de tecidos)

SQLite em `db/erp_tecidos.db` (schema v3):
- cliente, fornecedor e NF de entrada;
- **rolo**: cada item da NF é um rolo e um SKU, com dimensões, saldo em cm e g, qualidade, preços de atacado e trava de edição após imprimir a etiqueta;
- venda **atacado/varejo** por rolo (varejo = atacado + 10%) e contas a receber;
- filial, vendedor e meta.

Os dados são fictícios, de jan/2025 a nov/2026.

```bash
python db/gerar_dados.py        # recria o banco (seed fixa, reproduzível); feche o DBeaver antes
python -m db.verificar_dados    # confere as regras de negócio
```

Detalhes em [0003](docs/conversas/0003-database-sqlite-erp-tecidos.md) (v1), [0009](docs/conversas/0009-modelo-v2-rolos-precos-atacado-varejo.md) (v2) e [0010](docs/conversas/0010-modelo-v3-rolo-e-item-da-nf.md) (v3), e no DDL `db/schema.sql`.

## Catálogo semântico (Etapa 1)

`semantic/catalogo.yaml` traduz o banco para termos de negócio: fatos (com grão e métricas), dimensões e relacionamentos N:1.

```bash
pip install -r requirements.txt
python -m semantic.validar_catalogo   # roda cada métrica e cada par fato × dimensão no banco
```

Explicação dos conceitos em [docs/conversas/0005](docs/conversas/0005-etapa-1-catalogo-semantico.md).

## Gramática da consulta (Etapa 2)

O bloco JSON que a IA vai emitir. O JSON Schema é gerado do catálogo, e um validador semântico cobre o que o schema não alcança.

```bash
python -m grammar.gerar_schema                          # regenera grammar/bloco.schema.json
python -m grammar.validar_bloco grammar/exemplos/*.json  # valida blocos
python -m pytest -q                                      # testes
```

Explicação em [docs/conversas/0006](docs/conversas/0006-etapa-2-gramatica-da-consulta.md).

## Compilador (Etapa 3)

Transforma um bloco válido em SQL parametrizado (JOINs automáticos; vários fatos unidos por CTEs), executa em conexão somente leitura e devolve JSON com colunas e linhas.

```bash
python -m compiler.executar grammar/exemplos/01-faturamento-vs-meta-por-filial.json --sql
python -m compiler.executar grammar/exemplos/*.json
```

Explicação em [docs/conversas/0012](docs/conversas/0012-etapa-3-compilador.md).

## View e renderizador (Etapa 4)

O bloco ganha `view` (widgets `kpi`, `barras`, `linhas`, `tabela`, `ficha_rolo`). O servidor monta um JSON de tela (descrição + dados) e um renderizador genérico em HTML/JS desenha qualquer tela a partir dele.

```bash
python -m render.gerar_html grammar/exemplos/*.json   # gera saida/*.html; abra no navegador
```

Explicação em [docs/conversas/0013](docs/conversas/0013-etapa-4-view-e-renderizador.md).

## Agente de IA com Gemini (Etapa 5)

Pedido em português → Gemini (catálogo + regras + schema) → bloco JSON → validador (com autocorreção, até 3 tentativas) → tela.

```bash
# PowerShell: $env:GEMINI_API_KEY = "sua-chave"
python -m agent.perguntar "faturamento por segmento de cliente nos últimos 12 meses"
```

Explicação em [docs/conversas/0014](docs/conversas/0014-etapa-5-agente-gemini.md).

## App web: React + chat (Etapa 5b)

Pergunta no chat (lateral direita) → API (IA + validador + engine) → o React desenha a tela a partir do JSON. O histórico fica em `db/historico.db`.

```bash
uvicorn api.app:app --reload                 # terminal 1, na raiz (exige GEMINI_API_KEY para perguntar)
cd web && npm install && npm run dev         # terminal 2 → http://localhost:5173
```

Explicação em [docs/conversas/0019](docs/conversas/0019-app-react-com-chat.md).

## Registro das conversas

Cada pergunta e resposta fica em `docs/conversas/`, um arquivo por interação.

| # | Assunto |
|---|---------|
| [0001](docs/conversas/0001-meta-linguagem-sdui-erp.md) | Meta-linguagem para um agente de IA criar consultas com widgets em um ERP (proposta de origem) |
| [0002](docs/conversas/0002-pedido-de-registro-e-execucao.md) | Registrar as conversas e executar a proposta neste repositório |
| [0003](docs/conversas/0003-database-sqlite-erp-tecidos.md) | Database SQLite local de um ERP de tecidos |
| [0004](docs/conversas/0004-roteiro-gradual-meta-linguagem.md) | Roteiro gradual para construir a meta-linguagem |
| [0005](docs/conversas/0005-etapa-1-catalogo-semantico.md) | Etapa 1: Catálogo semântico |
| [0006](docs/conversas/0006-etapa-2-gramatica-da-consulta.md) | Etapa 2: Gramática da consulta |
| [0007](docs/conversas/0007-regra-de-negocio-rolos-atacado-varejo.md) | Regra de negócio: rolos, atacado e varejo |
| [0008](docs/conversas/0008-respostas-rolo-fisico-unidades-rendimento.md) | Respostas: rolo físico, unidades, rendimento e corte |
| [0009](docs/conversas/0009-modelo-v2-rolos-precos-atacado-varejo.md) | Modelo v2: SKU, rolos, preços, atacado e varejo |
| [0010](docs/conversas/0010-modelo-v3-rolo-e-item-da-nf.md) | Modelo v3: rolo = item da NF = SKU |
| [0011](docs/conversas/0011-confirmacao-precos-e-rendimento.md) | Confirmação: 4 preços informados e uso do rendimento |
| [0012](docs/conversas/0012-etapa-3-compilador.md) | Etapa 3: Compilador (bloco → SQL → dados) |
| [0013](docs/conversas/0013-etapa-4-view-e-renderizador.md) | Etapa 4: Bloco `view` e renderizador (SDUI) |
| [0014](docs/conversas/0014-etapa-5-agente-gemini.md) | Etapa 5: Agente de IA com Google Gemini |
| [0015](docs/conversas/0015-onde-usar-modelo.md) | Onde usar o parâmetro `--modelo` |
| [0016](docs/conversas/0016-gitignore.md) | Criação do .gitignore |
| [0017](docs/conversas/0017-recuperacao-do-projeto-pelo-historico.md) | Recuperação do projeto a partir do histórico da conversa |
| [0018](docs/conversas/0018-chave-gemini-no-macos.md) | Definir a GEMINI_API_KEY no macOS |
| [0019](docs/conversas/0019-app-react-com-chat.md) | App web em React com chat e histórico |
| [0020](docs/conversas/0020-erros-detalhados-no-app.md) | Exibir o erro completo no app (descrição e stack trace) |
| [0021](docs/conversas/0021-como-subir-a-api-no-windows.md) | Como subir a API no Windows |
| [0022](docs/conversas/0022-navegacao-com-url-e-voltar.md) | Navegação: URL por tela, Voltar e "← Início" |
| [0023](docs/conversas/0023-guia-de-perguntas-na-pagina-inicial.md) | Guia "como fazer uma boa pergunta" na página inicial |
