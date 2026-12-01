# 0015 — Onde usar o parâmetro `--modelo`

- **Data:** 2026-12-01
- **Participantes:** Fabio e Claude Code

## Pergunta (Fabio)

> uso --modelo onde?

## Resposta (Claude Code)

`--modelo` é um parâmetro opcional do comando do agente (`agent/perguntar.py`). Ele vai **no fim da linha de comando**, depois do pedido entre aspas:

```powershell
python -m agent.perguntar "faturamento por segmento de cliente nos últimos 12 meses" --modelo gemini-2.5-pro
```

- Sem `--modelo`, o comando usa `gemini-2.5-flash`.
- Alternativa: definir o modelo uma vez para a sessão do PowerShell com `$env:GEMINI_MODEL = "gemini-2.5-pro"`. Aí não é preciso repetir `--modelo`.
- `--tentativas N` funciona do mesmo jeito: muda o limite de autocorreção, que é 3 por padrão.
- Os nomes de modelo disponíveis para a sua chave aparecem no Google AI Studio.
