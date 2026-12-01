import type { Widget } from "../api";
import { fmt, fmtCurto, series } from "../formatar";
import { Legenda } from "./Legenda";

// Barras horizontais em SVG. Séries lado a lado ou empilhadas; `cor_por` colore a categoria.
export function Barras({ w }: { w: Widget }) {
  const s = series(w);
  const empilhar = !!w.empilhar && s.chaves.length > 1;
  const alturaBarra = 16, gap = 10, rotuloLarg = 190, largura = 640, valorLarg = 70;
  const porCat = empilhar ? 1 : s.chaves.length;
  const alturaCat = porCat * alturaBarra + gap;
  const total = (c: (typeof s.cats)[number]) => s.chaves.reduce<number>((a, k) => a + (s.valor(c, k) ?? 0), 0);
  const max = Math.max(1e-9, ...s.cats.map((c) =>
    empilhar ? total(c) : Math.max(...s.chaves.map((k) => s.valor(c, k) ?? 0))));
  const util = largura - rotuloLarg - valorLarg;

  return (
    <>
      <svg viewBox={`0 0 ${largura} ${s.cats.length * alturaCat}`} role="img">
        {s.cats.map((c, i) => {
          const y0 = i * alturaCat, meio = y0 + (porCat * alturaBarra) / 2, nome = String(c);
          let x = rotuloLarg;
          return (
            <g key={nome}>
              <text x={rotuloLarg - (s.corCat ? 20 : 8)} y={meio + 4} textAnchor="end">
                {nome.length > 28 ? nome.slice(0, 27) + "…" : nome}
              </text>
              {s.corCat && <circle cx={rotuloLarg - 10} cy={meio} r={5} fill={s.corCat(c)} />}
              {s.chaves.map((k, j) => {
                const v = s.valor(c, k), larg = ((v ?? 0) / max) * util;
                const y = empilhar ? y0 : y0 + j * alturaBarra;
                const cor = s.chaves.length === 1 && s.corCat ? s.corCat(c) : s.corDe.get(k)!;
                const xb = empilhar ? x : rotuloLarg;
                x += empilhar ? larg : 0;
                return (
                  <g key={String(k)}>
                    <rect x={xb} y={y} width={Math.max(0, larg)} height={alturaBarra - 3} rx={3} fill={cor}>
                      <title>{`${nome} · ${s.rotuloChave(k)}: ${fmt(v, s.formato)}`}</title>
                    </rect>
                    {!empilhar && <text x={rotuloLarg + larg + 5} y={y + alturaBarra - 6}>{fmtCurto(v, s.formato)}</text>}
                  </g>
                );
              })}
              {empilhar && <text x={rotuloLarg + (total(c) / max) * util + 5} y={y0 + alturaBarra - 6}>
                {fmtCurto(total(c), s.formato)}</text>}
            </g>
          );
        })}
      </svg>
      <Legenda itens={[
        ...(s.chaves.length > 1 ? s.chaves.map((k): [string, string] => [s.rotuloChave(k), s.corDe.get(k)!]) : []),
        ...s.legendaCat,
      ]} />
    </>
  );
}
