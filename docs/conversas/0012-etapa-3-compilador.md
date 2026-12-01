# 0012 — Etapa 3: Compilador (bloco → SQL → dados)

- **Data:** 2026-12-01
- **Participantes:** Fabio e Claude Code

## Pergunta (Fabio)

> sim

(aprovação para seguir para a Etapa 3 do roteiro em [0004](0004-roteiro-gradual-meta-linguagem.md))

## Resposta (Claude Code)

### O que foi criado

| Arquivo | O que é |
|---|---|
| `compiler/compilador.py` | Valida o bloco, gera SQL parametrizado e executa em conexão somente leitura |
| `compiler/executar.py` | Linha de comando: mostra o SQL gerado, os parâmetros e o resultado formatado |
| `tests/test_compilador.py` | 22 testes, com resultados conferidos contra SQL escrito à mão |
| `tests/conftest.py` | Gera o banco de teste uma vez por execução (os testes não dependem de `db/erp_tecidos.db`) |

```bash
python -m compiler.executar grammar/exemplos/01-faturamento-vs-meta-por-filial.json --sql
python -m compiler.executar grammar/exemplos/*.json
python -m compiler.executar <bloco.json> --json     # saída que a etapa 4 vai consumir
```

### Como o compilador trabalha

1. **Valida** o bloco (as duas camadas da etapa 2). Bloco inválido não vira SQL.
2. **Agrupa as métricas por fato.**
3. **Monta um `SELECT` por fato**, todo a partir do catálogo:
   - dimensões e métricas com `{data}` trocado pela data do fato;
   - JOINs descobertos sozinhos pelo grafo N:1;
   - `WHERE` com o filtro fixo do fato, os filtros do bloco e o período;
   - `GROUP BY` pelas dimensões.
4. **Um fato só:** o `SELECT` recebe `ORDER BY` e `LIMIT` e está pronto.
5. **Vários fatos** (ex.: faturamento × meta):
   - cada fato vira uma **CTE já agregada**;
   - uma CTE `chaves` faz o `UNION` das combinações de dimensões;
   - cada fato entra com `LEFT JOIN ... IS` (o `IS` também casa NULL com NULL).

   Nunca há JOIN entre tabelas de fatos antes de agregar, o que multiplicaria linhas e inflaria os totais. Se uma filial tem venda e não tem meta num mês, a linha aparece com a meta vazia.
6. **Período relativo:** é contado a partir da `data_referencia`, em períodos completos. "Últimos 6 meses" em 01/12/2026 = 01/06/2026 a 30/11/2026. Com `incluir_atual`, entra o mês corrente.
7. **Limite:** no máximo 1.000 linhas. O compilador busca uma linha a mais para saber se o resultado foi **cortado** (`truncado: true`).

### Segurança, com teste para cada ponto

- **Nomes vêm só do catálogo.** Do bloco saem apenas nomes já validados e valores.
- **Valores entram como parâmetros** (`:f0`, `:periodo_de`…). No teste, o filtro `x' OR '1'='1` volta 0 linhas, não aparece no SQL e aparece nos parâmetros.
- **Conexão somente leitura** (`mode=ro` + `PRAGMA query_only`). No teste, um `DELETE` falha.

### Formato do resultado (entrada da etapa 4)

```json
{
  "consulta": "fat_meta_total",
  "colunas": [
    {"nome": "filial", "rotulo": "Filial", "papel": "dimensao", "tipo": "texto"},
    {"nome": "faturamento", "rotulo": "Faturamento", "papel": "metrica", "formato": "moeda"}
  ],
  "linhas": [["Matriz São Paulo", 2959031.93], ...],
  "truncado": false,
  "fatos": ["vendas", "metas"],
  "sql": "...", "parametros": {...}, "tempo_ms": 1.3
}
```

As colunas levam rótulo e formato do catálogo. O renderizador da etapa 4 não precisa conhecer o banco.

### Resultados conferidos

- O faturamento total do compilador é igual ao `SUM` manual.
- A receita por modalidade (atacado + varejo) soma o faturamento.
- Faturamento × meta por filial e mês nos últimos 6 meses dá 30 linhas (5 × 6), com valores iguais aos das consultas manuais.
- Os metros comprados são iguais aos metros vendidos mais os metros em estoque.
- Filtros, período, ordenação e limite batem com o SQL manual.

### Situação do banco

O DBeaver liberou o arquivo. `db/erp_tecidos.db` agora é o **v3** e passa nas 16 verificações. O catálogo valida (149 consultas) e os 4 exemplos rodam (10 consultas). Suíte total: **61 testes passando**.

### Próximo passo

Etapa 4: **bloco `view` + renderizador**. O bloco ganha a descrição da tela (KPIs, gráficos, tabelas apontando para os ids das consultas), e uma página HTML desenha os widgets a partir do JSON de resultado. É aqui que entra a "ficha do rolo", com o rendimento apresentado ao cliente (R27).
