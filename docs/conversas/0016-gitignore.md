# 0016 — Criação do .gitignore

- **Data:** 2026-12-01
- **Participantes:** Fabio e Claude Code

## Pergunta (Fabio)

> crie um .gitignore para este projeto e inclua o .db criado

## Resposta (Claude Code)

Criei o `.gitignore` na raiz. Ele ignora:

- **Banco SQLite:** `db/erp_tecidos.db` e qualquer `*.db`, além dos arquivos auxiliares do SQLite (`-journal`, `-wal`, `-shm`). O banco é recriável com `python -m db.gerar_dados`, que usa a seed fixa, então os dados saem iguais.
- **Saídas geradas:** a pasta `saida/`, com os HTML dos exemplos e do agente.
- **Python:** `__pycache__/`, `.pytest_cache/` e ambientes virtuais.
- **Segredos:** `.env` e variantes, para o caso de a `GEMINI_API_KEY` ir para um arquivo.
- **Editores e sistema:** `.vscode/`, `.idea/`, `Thumbs.db` e `.DS_Store`.

Ponto de atenção: na raiz há dois arquivos que não parecem ser do projeto ("English Listening Practice.txt" e um `.mp3`). Eles não foram incluídos no `.gitignore`. Fica a decisão do Fabio: movê-los para outro lugar ou ignorá-los.
