// Contrato com o servidor. Espelha render/montar_tela.py e api/app.py.
// O front só conhece isto: nenhum SQL, tabela ou catálogo.

export type Valor = string | number | null;

export interface Coluna {
  nome: string;
  rotulo: string;
  papel: "dimensao" | "metrica";
  formato?: string; // métricas: moeda | percentual | inteiro | decimal
  tipo?: string; // dimensões: "tempo" etc.
}

export interface Dados {
  colunas: Coluna[];
  linhas: Valor[][];
  truncado: boolean;
}

export interface Widget {
  id: string;
  tipo: string;
  consulta: string;
  titulo: string;
  largura: number;
  dados: Dados;
  fonte: { fatos: string[]; tempo_ms: number };
  // campos específicos de cada tipo
  metrica?: string;
  comparar_com?: string;
  eixo?: string;
  series?: string[];
  quebra?: string;
  cor_por?: string;
  empilhar?: boolean;
  colunas?: string[];
}

export interface Tela {
  versao_tela: number;
  titulo: string;
  descricao: string;
  data_referencia: string;
  gerado_em: string;
  widgets: Widget[];
}

export interface Tentativa {
  resposta: string;
  erros: string[];
}

export interface ItemHistorico {
  id: number;
  pedido: string;
  criado_em: string;
  status: "ok" | "falhou";
  titulo: string | null;
  tentativas: number;
}

export interface Resposta {
  id: number | null;
  pedido: string;
  status?: "ok" | "falhou";
  tentativas?: Tentativa[];
  tela: Tela | null;
}

export interface Assunto {
  fato: string;
  titulo: string;
  descricao: string;
  metricas: { rotulo: string; descricao: string; sinonimos: string[] }[];
  dimensoes: string[];
}

export interface CatalogoResumo {
  data_referencia: string | null;
  assuntos: Assunto[];
}

/** Detalhe de erro devolvido pela API (ou pelo proxy do Vite). Campos opcionais. */
export interface DetalheErro {
  mensagem?: string;
  tipo?: string;
  causa?: string;
  dica?: string;
  rota?: string;
  origem?: string;
  stack?: string;
  tentativas?: Tentativa[];
  [outro: string]: unknown;
}

/** Erro de uma chamada à API com TUDO o que se sabe: status, URL, detalhe e o corpo bruto. */
export class ErroApi extends Error {
  constructor(
    public status: number, // 0 = nem chegou a ter resposta HTTP (falha de rede)
    public statusTexto: string,
    public url: string,
    public metodo: string,
    mensagem: string,
    public detalhe: DetalheErro | null,
    public corpo: string,
  ) {
    super(mensagem);
    this.name = "ErroApi";
  }
}

async function chamar<T>(url: string, init?: RequestInit): Promise<T> {
  const metodo = init?.method ?? "GET";
  let r: Response;
  try {
    r = await fetch(url, init);
  } catch (e) {
    const err = e as Error;
    throw new ErroApi(0, "sem resposta", url, metodo, `Falha de rede ao chamar ${metodo} ${url}: ${err.message}`,
      { tipo: err.name, mensagem: err.message, origem: "navegador", stack: err.stack,
        dica: "O servidor do front (npm run dev) está rodando?" }, "");
  }
  const texto = await r.text();
  let corpo: unknown = null;
  try { corpo = texto ? JSON.parse(texto) : null; } catch { /* corpo não é JSON: fica o texto bruto */ }
  if (!r.ok) {
    const d = (corpo as { detail?: unknown } | null)?.detail;
    const detalhe: DetalheErro | null = typeof d === "string" ? { mensagem: d } : (d as DetalheErro) ?? null;
    const msg = detalhe?.mensagem ?? `Erro HTTP ${r.status} ${r.statusText}${texto ? "" : " (resposta vazia)"}`;
    throw new ErroApi(r.status, r.statusText, url, metodo, msg, detalhe, texto);
  }
  return corpo as T;
}

export const api = {
  perguntar: (pedido: string) =>
    chamar<Resposta>("/api/perguntas", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pedido }),
    }),
  listar: () => chamar<ItemHistorico[]>("/api/perguntas"),
  abrir: (id: number) => chamar<Resposta>(`/api/perguntas/${id}`),
  catalogo: () => chamar<CatalogoResumo>("/api/catalogo"),
  exemplos: () => chamar<string[]>("/api/exemplos"),
  exemplo: (nome: string) => chamar<Resposta>(`/api/exemplos/${nome}`),
};
