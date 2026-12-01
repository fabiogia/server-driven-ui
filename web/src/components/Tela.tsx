import { Component, type ReactNode } from "react";
import type { Tela as TelaT, Widget } from "../api";
import { Barras } from "../widgets/Barras";
import { FichaRolo } from "../widgets/FichaRolo";
import { Kpi } from "../widgets/Kpi";
import { Linhas } from "../widgets/Linhas";
import { Tabela } from "../widgets/Tabela";

// Registro de widgets: um tipo novo = um componente novo aqui. Tipo desconhecido vira aviso.
const WIDGETS: Record<string, (p: { w: Widget }) => ReactNode> = {
  kpi: Kpi, barras: Barras, linhas: Linhas, tabela: Tabela, ficha_rolo: FichaRolo,
};

class Protecao extends Component<{ children: ReactNode }, { erro: string | null }> {
  state = { erro: null as string | null };
  static getDerivedStateFromError(e: Error) { return { erro: e.message }; }
  render() {
    return this.state.erro ? <div className="aviso">Erro ao desenhar: {this.state.erro}</div> : this.props.children;
  }
}

function Corpo({ w }: { w: Widget }) {
  const R = WIDGETS[w.tipo];
  if (!R) return <div className="aviso">Widget '{w.tipo}' não é suportado por este front.</div>;
  if (!w.dados.linhas.length) return <div className="rodape">Sem dados para o filtro.</div>;
  return <R w={w} />;
}

export function Tela({ tela }: { tela: TelaT }) {
  return (
    <div className="tela">
      <header>
        <h1>{tela.titulo}</h1>
        <p>{tela.descricao ? tela.descricao + " · " : ""}Posição de {tela.data_referencia}</p>
      </header>
      <div className="grade">
        {tela.widgets.map((w) => (
          <section key={w.id} className={`w l${w.largura}`}>
            <h2>{w.titulo}</h2>
            <Protecao><Corpo w={w} /></Protecao>
            <div className="rodape">
              fatos: {w.fonte.fatos.join(", ")} · {w.fonte.tempo_ms} ms
              {w.dados.truncado ? " · resultado cortado pelo limite" : ""}
            </div>
          </section>
        ))}
      </div>
      <details>
        <summary>Ver o JSON da tela (o que o servidor enviou)</summary>
        <pre>{JSON.stringify(tela, null, 2)}</pre>
      </details>
    </div>
  );
}
