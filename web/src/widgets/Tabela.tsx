import { useMemo, useState } from "react";
import type { Widget } from "../api";
import { coluna, fmt, indice } from "../formatar";

const LIMITE = 200;

// Tabela ordenável no próprio front (sem nova consulta ao servidor).
export function Tabela({ w }: { w: Widget }) {
  const d = w.dados, ix = indice(d);
  const cols = (w.colunas ?? d.colunas.map((c) => c.nome)).map((n) => coluna(d, n));
  const [ordem, setOrdem] = useState<{ c: string; dir: 1 | -1 } | null>(null);

  const linhas = useMemo(() => {
    if (!ordem) return d.linhas;
    const i = ix[ordem.c];
    return [...d.linhas].sort((a, b) => {
      const va = a[i] ?? "", vb = b[i] ?? "";
      return (va > vb ? 1 : va < vb ? -1 : 0) * ordem.dir;
    });
  }, [d.linhas, ordem, ix]);

  const clicar = (c: string) =>
    setOrdem((o) => (o && o.c === c && o.dir === -1 ? { c, dir: 1 } : { c, dir: -1 }));

  return (
    <>
      <div className="rolagem">
        <table>
          <thead>
            <tr>
              {cols.map((c) => (
                <th key={c.nome} className={c.papel === "metrica" ? "num" : ""} title="Clique para ordenar"
                  onClick={() => clicar(c.nome)}>
                  {c.rotulo}{ordem?.c === c.nome ? (ordem.dir === -1 ? " ▾" : " ▴") : ""}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {linhas.slice(0, LIMITE).map((l, i) => (
              <tr key={i}>
                {cols.map((c) => (
                  <td key={c.nome} className={c.papel === "metrica" ? "num" : ""}>
                    {c.papel === "metrica" ? fmt(l[ix[c.nome]], c.formato) : String(l[ix[c.nome]] ?? "—")}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {d.linhas.length > LIMITE && <div className="rodape">Mostrando {LIMITE} de {d.linhas.length} linhas.</div>}
    </>
  );
}
