import { ErroApi } from "../api";

// DESENVOLVIMENTO: mostra o erro inteiro (descrição, causa, stack do servidor e do navegador, resposta bruta).
// Em produção isto vai para um log e a tela mostra só uma mensagem curta com um id.

export interface ErroNaTela {
  acao: string; // ex.: "enviar a pergunta"
  erro: unknown;
}

function Linha({ rotulo, valor }: { rotulo: string; valor?: unknown }) {
  if (valor === undefined || valor === null || valor === "") return null;
  return (
    <div className="erro-linha"><dt>{rotulo}</dt><dd>{String(valor)}</dd></div>
  );
}

export function ErroPainel({ e, onFechar }: { e: ErroNaTela; onFechar: () => void }) {
  const err = e.erro;
  const api = err instanceof ErroApi ? err : null;
  const d = api?.detalhe ?? null;
  const js = err instanceof Error ? err : null;
  const titulo = api
    ? api.status === 0 ? "Sem resposta do servidor" : `HTTP ${api.status} ${api.statusTexto}`
    : js?.name ?? "Erro";
  const conhecidos = new Set(["mensagem", "tipo", "causa", "dica", "rota", "origem", "stack", "tentativas", "registro"]);
  const extras = d ? Object.entries(d).filter(([k]) => !conhecidos.has(k)) : [];

  return (
    <section className="erro-painel" role="alert">
      <header>
        <div>
          <div className="erro-acao">Erro ao {e.acao}</div>
          <h2>{titulo}</h2>
        </div>
        <button type="button" onClick={onFechar} title="Fechar">×</button>
      </header>

      <p className="erro-msg">{d?.mensagem ?? js?.message ?? String(err)}</p>
      {d?.dica && <p className="erro-dica">💡 {d.dica}</p>}

      <dl>
        <Linha rotulo="Requisição" valor={api ? `${api.metodo} ${api.url}` : undefined} />
        <Linha rotulo="Origem" valor={d?.origem} />
        <Linha rotulo="Tipo" valor={d?.tipo} />
        <Linha rotulo="Causa" valor={d?.causa} />
        <Linha rotulo="Rota no servidor" valor={d?.rota} />
        {extras.map(([k, v]) => <Linha key={k} rotulo={k} valor={typeof v === "object" ? JSON.stringify(v) : v} />)}
      </dl>

      {d?.tentativas && d.tentativas.length > 0 && (
        <div className="erro-bloco">
          <h3>Tentativas da IA ({d.tentativas.length})</h3>
          {d.tentativas.map((t, i) => (
            <details key={i} open={i === d.tentativas!.length - 1}>
              <summary>Tentativa {i + 1}: {t.erros.length} erro(s)</summary>
              <ul>{t.erros.map((x, j) => <li key={j}><code>{x}</code></li>)}</ul>
              <pre>{t.resposta}</pre>
            </details>
          ))}
        </div>
      )}

      {d?.stack && (
        <div className="erro-bloco">
          <h3>Stack trace — {d.origem ?? "servidor"}</h3>
          <pre>{d.stack}</pre>
        </div>
      )}
      {js?.stack && (
        <div className="erro-bloco">
          <h3>Stack trace — navegador</h3>
          <pre>{js.stack}</pre>
        </div>
      )}
      {api && (
        <details className="erro-bloco">
          <summary>Resposta bruta do servidor</summary>
          <pre>{api.corpo || "(vazia)"}</pre>
        </details>
      )}
    </section>
  );
}
