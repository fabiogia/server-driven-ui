# 0017 — Recuperação do projeto a partir do histórico da conversa

- **Data:** 2026-12-01
- **Participantes:** Fabio e Claude Code

## Pergunta (Fabio)

> o git removeu todos os arquivos da pasta. é possível recria todo o projeto usando o histórico das nossas conversas neste terminal?

## Resposta (Claude Code)

**Sim. O projeto foi recriado integralmente**, e os 89 testes passam.

### Diagnóstico

- O repositório git recém-criado não tinha nenhum commit nem objetos em `.git/objects`, então o git não guardava cópia dos arquivos. A Lixeira do Windows também estava vazia.
- Na pasta restaram só `.gitignore`, `.pytest_cache/` e `docs/conversas/0016-gitignore.md`.
- O histórico da sessão do Claude Code (`~/.claude/projects/.../<sessão>.jsonl`) registra cada operação de arquivo com o conteúdo completo: 77 criações (`Write`), 76 edições (`Edit`) e os scripts de shell que alteraram arquivos.

### Como foi recriado

1. Extraí do histórico todas as operações, na ordem em que aconteceram.
2. Deduplicei pelo identificador da operação. A compactação da conversa copia mensagens antigas com o mesmo id, e reaplicá-las duplicaria trechos do README.
3. Reapliquei tudo no projeto:
   - as criações, com o conteúdo exato;
   - as edições, com o mesmo `old_string` → `new_string`;
   - os scripts de shell, reexecutados como foram: renomear o exemplo 02, inserir seções no README, criar o exemplo 05, o 0015 e o `.gitignore`, gerar o schema e o banco.
4. Ficaram de fora só os comandos sem efeito no projeto: `pip install`, screenshots com o Edge e escrita na memória do agente.

### Verificação

- 61 arquivos restaurados: código, catálogo, exemplos, testes, `docs/conversas` 0001–0016, README, CLAUDE.md e requirements.
- `pytest`: **89 passed**.
- `db.verificar_dados`: todas as regras OK. O banco foi regerado com a seed fixa, então tem os mesmos dados.
- Validador dos 5 exemplos: OK. As 5 telas HTML foram geradas de novo em `saida/`.
- Arquivos conferidos contra as últimas leituras antes do incidente: `test_view.py`, exemplos 03 e 04, 0013, os índices do README (0001–0016) e as correções do `template.html`.

### Não recuperado

Os arquivos que não eram do projeto (`English Listening Practice.txt` e um `.mp3`) não passaram pelo Claude Code, então não estão no histórico.

### Recomendação

- Fazer o primeiro commit logo, para o git passar a ter uma cópia.
- Cuidado com comandos que apagam arquivos não rastreados: `git clean -fdx`, ou "Descartar alterações" em arquivos *untracked* na IDE. Num repositório sem commits, eles apagam o trabalho sem volta.
