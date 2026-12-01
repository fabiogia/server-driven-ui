import type { Widget } from "../api";
import { coluna, fmt, indice } from "../formatar";

const pct = new Intl.NumberFormat("pt-BR", { style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1 });

export function Kpi({ w }: { w: Widget }) {
  const d = w.dados, ix = indice(d), linha = d.linhas[0] ?? [];
  const v = linha[ix[w.metrica!]] as number | null;
  const col = coluna(d, w.metrica!);
  let comparacao = null;
  if (w.comparar_com) {
    const cRef = coluna(d, w.comparar_com);
    const ref = linha[ix[w.comparar_com]] as number | null;
    const p = ref && v !== null ? v / ref : null;
    const cor = p === null ? "var(--suave)" : p >= 1 ? "var(--ok)" : "var(--alerta)";
    comparacao = (
      <>
        <div className="kpi-comp">
          {p === null ? "—" : pct.format(p)} de {cRef.rotulo.toLowerCase()} ({fmt(ref, cRef.formato)})
        </div>
        <div className="barra-meta">
          <div style={{ width: `${Math.min(100, (p ?? 0) * 100)}%`, background: cor }} />
        </div>
      </>
    );
  }
  return (
    <>
      <div className="kpi-valor">{fmt(v, col.formato)}</div>
      {comparacao}
    </>
  );
}
