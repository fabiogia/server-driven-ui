# 0018 — Definir a GEMINI_API_KEY no macOS

- **Data:** 2026-12-01
- **Participantes:** Fabio e Claude Code

## Pergunta (Fabio)

> como faço isso no macos?
> $env:GEMINI_API_KEY = "sua-chave"

## Resposta (Claude Code)

`$env:...` é sintaxe do PowerShell, do Windows. No macOS o terminal padrão usa o **zsh**, e o equivalente é `export`.

**Só para a janela atual do Terminal:**

```bash
export GEMINI_API_KEY="sua-chave"
python3 -m agent.perguntar "faturamento por segmento de cliente nos últimos 12 meses"
```

**Para valer sempre (toda nova janela):**

```bash
echo 'export GEMINI_API_KEY="sua-chave"' >> ~/.zshrc
source ~/.zshrc
```

**Conferir sem mostrar a chave na tela:**

```bash
[ -n "$GEMINI_API_KEY" ] && echo "definida" || echo "ausente"
```

Observações:
- No macOS, normalmente o comando é `python3`, e não `python`. As dependências se instalam com `python3 -m pip install -r requirements.txt`, de preferência dentro de um ambiente virtual (`python3 -m venv .venv && source .venv/bin/activate`).
- O modelo também pode ser fixado assim: `export GEMINI_MODEL="gemini-2.5-pro"`.
- A chave fica no `~/.zshrc`, fora do repositório. Se preferir um arquivo `.env` no projeto, ele já está no `.gitignore`.
