# 0021 — Como subir a API no Windows

- **Data:** 2026-12-01
- **Participantes:** Fabio e Claude Code

## Pergunta (Fabio)

> estou no windows. o que tenho que fazer?
> O front (Vite) não conseguiu falar com a API em http://127.0.0.1:8000.
> eu só executei isso no terminal:
> cd web ; npm install ; npm run dev

## Resposta (Claude Code)

O app tem **duas partes** e cada uma roda no seu próprio terminal:

1. **Front** (React/Vite, porta 5173): é o que já estava rodando com `npm run dev`.
2. **API** (Python/FastAPI, porta 8000): faltava subir esta. É ela que chama a IA, valida, consulta o banco e devolve a tela.

**Abra um segundo terminal (PowerShell), na raiz do projeto, e deixe-o aberto:**

```powershell
cd C:\fabio\desenv\projetos\server-driven-ui
python -m pip install -r requirements.txt      # só na primeira vez
$env:GEMINI_API_KEY = "sua-chave"              # necessário para perguntas à IA
python -m uvicorn api.app:app --reload
```

- Está funcionando quando aparece `Uvicorn running on http://127.0.0.1:8000`. Depois, basta recarregar a página `http://localhost:5173`.
- **Sem a chave**, a API sobe do mesmo jeito: os exemplos prontos e o histórico funcionam, e uma pergunta mostra o aviso de que falta a `GEMINI_API_KEY`.
- `$env:...` vale só para aquele terminal. Para gravar a chave de forma permanente no Windows, use `setx GEMINI_API_KEY "sua-chave"` e abra um terminal novo.
- Use `python -m uvicorn` em vez de `uvicorn`: no Windows, a pasta de scripts do Python pode não estar no PATH.
- O banco `db/erp_tecidos.db` precisa existir. Se tiver sido apagado, recrie com `python -m db.gerar_dados`.
