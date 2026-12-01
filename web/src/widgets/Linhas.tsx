import type { Widget } from "../api";
import { fmt, fmtCurto, series } from "../formatar";
import { Legenda } from "./Legenda";

// Gráfico de linhas em SVG; o eixo é sempre de tempo (o validador garante).
export function Linhas({ w }: { w: Widget }) {
  const s = series(w);
  const cats = [...s.cats].sort(); // ordem cronológica (AAAA-MM etc. ordena como texto)
  const L = 640, A = 260, m = { e: 64, d: 12, t: 10, b: 28 };
  const vals = cats.flatMap((c) => s.chaves.map((k) => s.valor(c, k))).filter((v): v is number => v !== null);
  const max = Math.max(1e-9, ...vals);
  const x = (i: number) => m.e + (cats.length === 1 ? 0.5 : i / (cats.length - 1)) * (L - m.e - m.d);
  const y = (v: number) => A - m.b - (v / max) * (A - m.t - m.b);
  const passo = Math.ceil(cats.length / 8);

  return (
    <>
      <svg viewBox={`0 0 ${L} ${A}`} role="img">
        {[0, 1, 2, 3, 4].map((g) => {
          const v = (max * g) / 4;
          return (
            <g key={g}>
              <line x1={m.e} x2={L - m.d} y1={y(v)} y2={y(v)} stroke="var(--grade)" />
              <text x={m.e - 6} y={y(v) + 4} textAnchor="end">{fmtCurto(v, s.formato)}</text>
            </g>
          );
        })}
        {cats.map((c, i) => i % passo ? null :
          <text key={String(c)} x={x(i)} y={A - 8} textAnchor="middle">{String(c)}</text>)}
        {s.chaves.map((k) => {
          const pts = cats.map((c, i) => [i, s.valor(c, k)] as const).filter(([, v]) => v !== null) as [number, number][];
          const cor = s.corDe.get(k)!;
          return (
            <g key={String(k)}>
              <polyline points={pts.map(([i, v]) => `${x(i)},${y(v)}`).join(" ")} fill="none" stroke={cor}
                strokeWidth={2} strokeLinejoin="round" />
              {pts.map(([i, v]) => (
                <circle key={i} cx={x(i)} cy={y(v)} r={3} fill={cor}>
                  <title>{`${cats[i]} · ${s.rotuloChave(k)}: ${fmt(v, s.formato)}`}</title>
                </circle>
              ))}
            </g>
          );
        })}
      </svg>
      <Legenda itens={s.chaves.map((k): [string, string] => [s.rotuloChave(k), s.corDe.get(k)!])} />
    </>
  );
}
