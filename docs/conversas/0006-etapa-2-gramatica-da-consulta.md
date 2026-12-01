# 0006 — Etapa 2: Gramática da consulta

- **Data:** 2026-12-01
- **Participantes:** Fabio e Claude Code

## Pergunta (Fabio)

> sim

(aprovação para seguir para a Etapa 2 do roteiro em [0004](0004-roteiro-gradual-meta-linguagem.md))

## Resposta (Claude Code)

### O que foi criado

| Arquivo | O que é |
|---|---|
| `grammar/gerar_schema.py` | Gera o JSON Schema **a partir do catálogo** |
| `grammar/bloco.schema.json` | O schema gerado (não editar à mão) |
| `grammar/validar_bloco.py` | Validador em 2 camadas (estrutura + semântica) |
| `grammar/exemplos/01..03-*.json` | Três blocos escritos à mão |
| `tests/test_bloco.py` | 18 testes (exemplos válidos e 13 erros típicos) |
| `semantic/catalogo.py` | Módulo compartilhado: carga do catálogo, grafo e compatibilidade |

Ajustes na etapa 1:

- Fatos e dimensões de tempo passaram a declarar **granularidade**. `metas` é mensal, então "meta por dia" agora é recusada.
- O validador do catálogo passou a usar o módulo compartilhado. O comando mudou para `python -m semantic.validar_catalogo`.
- Novas dependências: `jsonschema` e `pytest`.

### O formato do bloco

```json
{
  "versao": 1,
  "titulo": "Faturamento x meta por filial — últimos 6 meses",
  "consultas": {
    "fat_meta_mensal": {
      "metricas":  ["faturamento", "meta_faturamento"],
      "dimensoes": ["regiao", "filial", "mes"],
      "filtros":   [{ "dimensao": "regiao", "operador": "em", "valores": ["Sul", "Sudeste"] }],
      "periodo":   { "tipo": "relativo", "unidade": "mes", "quantidade": 6 },
      "ordenacao": [{ "campo": "faturamento", "direcao": "desc" }],
      "limite": 10
    }
  }
}
```

- O bloco diz **o que** consultar, nunca **como**: não há SQL, tabela nem coluna. Só nomes do catálogo.
- `consultas` é um mapa com ids porque um painel tem várias consultas. Na etapa 4, cada widget da `view` vai apontar para um id.
- Operadores de filtro: `igual`, `diferente`, `contem`, `em`/`nao_em` (lista), `maior`, `maior_igual`, `menor`, `menor_igual` e `entre` (estes cinco só para tempo).
- `periodo` relativo (ex.: últimos 6 meses, contados a partir da `data_referencia`) ou absoluto (`de`/`ate`). Ele se aplica à data principal de cada fato.

### As duas camadas de validação

1. **Estrutura (JSON Schema).** Os nomes de métricas e dimensões entram como `enum`, gerados do catálogo. Com Structured Outputs, a IA fica **impedida** de inventar `lucro_liquido`: o decodificador só deixa escrever nomes que existem. Campo extra (ex.: `"sql": "..."`) também é recusado.
2. **Semântica (catálogo).** Cobre o que um schema não consegue expressar:
   - dimensão compatível com o fato de **todas** as métricas. `faturamento` + `meta_faturamento` por `vendedor` é recusado, porque a meta é por filial;
   - granularidade (meta por dia);
   - dimensão exigida (`quantidade_vendida` sem `unidade_medida`);
   - valor de filtro fora do domínio, com sugestão ("Centro Oeste" → "Você quis dizer 'Centro-Oeste'?");
   - formato de data, operador de ordem em dimensão que não é de tempo, ordenação por campo fora da consulta e período invertido.

As mensagens foram escritas **para a IA ler e se corrigir**: dizem o caminho exato do erro, o motivo e o que seria aceito. Na etapa 5 isso vira o ciclo "gerar → validar → devolver o erro → corrigir".

### Os três exemplos (pontos de vista diferentes)

1. **Faturamento × meta por filial**: o pedido original da proposta. Mistura dois fatos (vendas e metas) em dimensões comuns.
2. **Mix e margem por categoria e segmento**: visão de produto × cliente, com filtro PJ. Mostra a regra da quantidade exigindo unidade.
3. **Aging do contas a receber**: um painel com 3 consultas (resumo sem dimensões, aging por faixa e região, top 10 devedores com mais de 30 dias).

### Como rodar

```bash
python -m grammar.gerar_schema                          # regenera o schema após mudar o catálogo
python -m grammar.validar_bloco grammar/exemplos/*.json  # valida blocos
python -m pytest -q                                      # 18 testes
```

### Próximo passo

Etapa 3: **compilador**. Ele transforma um bloco válido em SQL parametrizado: monta os JOINs, aplica período e filtros como parâmetros e une fatos diferentes (faturamento × meta) pelas dimensões em comum. Depois executa e devolve os dados.
