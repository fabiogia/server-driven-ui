import type { Coluna, Dados, Valor, Widget } from "./api";

// ------------------------------------------------------------ formatação pt-BR
const NF: Record<string, Intl.NumberFormat> = {
  moeda: new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" }),
  percentual: new Intl.NumberFormat("pt-BR", { style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1 }),
  inteiro: new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 0 }),
  decimal: new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 3 }),
  compacto: new Intl.NumberFormat("pt-BR", { notation: "compact", maximumFractionDigits: 1 }),
};

export function fmt(v: Valor | undefined, formato?: string): string {
  if (v === null || v === undefined) return "—";
  if (typeof v === "string") return v;
  return formato && NF[formato] ? NF[formato].format(v) : String(v);
}

export function fmtCurto(v: Valor | undefined, formato?: string): string {
  if (v === null || v === undefined || typeof v === "string") return v ?? "";
  if (formato === "percentual") return NF.percentual.format(v);
  return (formato === "moeda" ? "R$ " : "") + NF.compacto.format(v);
}

export const fmtDecimal = (v: number) => NF.decimal.format(v);

// ------------------------------------------------------------ cores e dados
export const CORES = ["--s1", "--s2", "--s3", "--s4", "--s5", "--s6", "--s7", "--s8"].map((v) => `var(${v})`);

export const indice = (d: Dados): Record<string, number> =>
  Object.fromEntries(d.colunas.map((c, i) => [c.nome, i]));

export const coluna = (d: Dados, nome: string): Coluna => {
  const c = d.colunas.find((x) => x.nome === nome);
  if (!c) throw new Error(`coluna '${nome}' não veio nos dados`);
  return c;
};

const unicos = <T,>(arr: T[]) => [...new Set(arr)];

export interface Series {
  cats: Valor[];
  chaves: Valor[];
  valor: (cat: Valor, chave: Valor) => number | null;
  formato?: string;
  rotuloChave: (chave: Valor) => string;
  corDe: Map<Valor, string>;
  corCat: ((cat: Valor) => string) | null;
  legendaCat: [string, string][];
}

/** Organiza as linhas em categorias (eixo) × chaves (séries ou valores da quebra). */
export function series(w: Widget): Series {
  const d = w.dados, ix = indice(d), eixo = w.eixo!, metricas = w.series ?? [];
  const cats = unicos(d.linhas.map((l) => l[ix[eixo]]));
  let chaves: Valor[], valor: Series["valor"], formato: string | undefined, rotuloChave: Series["rotuloChave"];
  if (w.quebra) {
    const q = w.quebra, m = metricas[0];
    chaves = unicos(d.linhas.map((l) => l[ix[q]]));
    formato = coluna(d, m).formato;
    const mapa = new Map(d.linhas.map((l) => [`${l[ix[eixo]]}\u0000${l[ix[q]]}`, l[ix[m]] as number | null]));
    valor = (cat, k) => mapa.get(`${cat}\u0000${k}`) ?? null;
    rotuloChave = (k) => String(k);
  } else {
    chaves = metricas;
    formato = coluna(d, metricas[0]).formato;
    const porCat = new Map(d.linhas.map((l) => [l[ix[eixo]], l]));
    valor = (cat, k) => (porCat.get(cat)?.[ix[String(k)]] as number | null | undefined) ?? null;
    rotuloChave = (k) => coluna(d, String(k)).rotulo;
  }
  const corDe = new Map(chaves.map((k, i) => [k, CORES[i % CORES.length]]));
  let corCat: Series["corCat"] = null, legendaCat: [string, string][] = [];
  if (w.cor_por) { // destaca categorias pela cor de outra dimensão (ex.: filial colorida pela região)
    const cp = w.cor_por;
    const grupos = unicos(d.linhas.map((l) => l[ix[cp]]));
    const corGrupo = new Map(grupos.map((g, i) => [g, CORES[(i + 3) % CORES.length]]));
    const grupoDe = new Map(d.linhas.map((l) => [l[ix[eixo]], l[ix[cp]]]));
    corCat = (cat) => corGrupo.get(grupoDe.get(cat) ?? null) ?? CORES[0];
    legendaCat = grupos.map((g) => [String(g), corGrupo.get(g)!]);
  }
  return { cats, chaves, valor, formato, rotuloChave, corDe, corCat, legendaCat };
}
