// Navegação pela URL, sem biblioteca de rotas.
// Cada tela tem um endereço próprio, então Voltar/Avançar, F5 e links salvos funcionam:
//   /                     -> início (boas-vindas e exemplos)
//   /?exemplo=<nome>      -> um exemplo pronto (não usa a IA)
//   /?pergunta=<id>       -> uma pergunta do histórico (recompila o bloco salvo, sem IA)

export type Rota =
  | { tipo: "inicio" }
  | { tipo: "exemplo"; nome: string }
  | { tipo: "pergunta"; id: number };

export function lerRota(search: string = location.search): Rota {
  const q = new URLSearchParams(search);
  const nome = q.get("exemplo");
  if (nome) return { tipo: "exemplo", nome };
  const id = Number(q.get("pergunta"));
  if (Number.isInteger(id) && id > 0) return { tipo: "pergunta", id };
  return { tipo: "inicio" };
}

export function urlDe(r: Rota): string {
  if (r.tipo === "exemplo") return `/?exemplo=${encodeURIComponent(r.nome)}`;
  if (r.tipo === "pergunta") return `/?pergunta=${r.id}`;
  return "/";
}

export const mesmaRota = (a: Rota, b: Rota) => urlDe(a) === urlDe(b);

export const nomeExemplo = (nome: string) => nome.replace(/^\d+-/, "").replace(/-/g, " ");
