import { useEffect, useState } from "react";
import { api, type CatalogoResumo } from "../api";

// Guia da página inicial: como pensar numa pergunta para a IA montar uma boa tela.
// A lista "o que dá para perguntar" vem do catálogo (GET /api/catalogo), então nunca fica desatualizada.

const PARTES = [
  { nome: "O quê", cor: "var(--s1)", texto: "o número que você quer ver", ex: "faturamento, margem bruta, metros vendidos, saldo vencido, valor em estoque" },
  { nome: "Por", cor: "var(--s2)", texto: "o recorte, ou seja, como agrupar", ex: "por filial, região, cliente, segmento, categoria, qualidade, fornecedor, mês" },
  { nome: "Quando", cor: "var(--s3)", texto: "o período", ex: "nos últimos 6 meses, em 2025, de março a junho de 2026" },
  { nome: "Filtro", cor: "var(--s4)", texto: "o que entra ou fica de fora (opcional)", ex: "só atacado, só a região Sul, rolos não esgotados, atraso acima de 30 dias" },
  { nome: "Como mostrar", cor: "var(--s5)", texto: "o formato (opcional)", ex: "em barras, evolução mês a mês, top 10, comparado com a meta, ficha dos rolos" },
];

const EXEMPLOS: { texto: string; partes: string }[] = [
  { texto: "Faturamento por região nos últimos 12 meses, comparado com a meta", partes: "o quê + por + quando + como mostrar" },
  { texto: "Evolução mês a mês da margem bruta em 2026, separando atacado e varejo", partes: "o quê + quando + por + como mostrar" },
  { texto: "Top 10 clientes com maior saldo vencido há mais de 30 dias", partes: "como mostrar + por + o quê + filtro" },
  { texto: "Metros vendidos por categoria e qualidade nos últimos 3 meses", partes: "o quê + por + quando" },
  { texto: "Rolos disponíveis de tricoline com saldo, rendimento e preço de varejo", partes: "por (rolo) + filtro + o quê" },
  { texto: "Valor do estoque por fornecedor e quantos rolos ainda estão inteiros", partes: "o quê + por" },
];

export function Guia({ onUsar }: { onUsar: (texto: string) => void }) {
  const [cat, setCat] = useState<CatalogoResumo | null>(null);
  useEffect(() => { api.catalogo().then(setCat).catch(() => setCat(null)); }, []);
  const ref = cat?.data_referencia ? cat.data_referencia.split("-").reverse().join("/") : null;

  return (
    <div className="guia">
      <section>
        <h2>Como fazer uma boa pergunta</h2>
        <p>A IA não "pesquisa" o banco: ela traduz o seu pedido para um <strong>bloco de consulta</strong> usando só o
          vocabulário do catálogo (os números e recortes listados no fim desta página). Quanto mais claras as partes
          abaixo, melhor a tela.</p>
        <div className="formula">
          {PARTES.map((p, i) => (
            <span key={p.nome}>
              <b style={{ color: p.cor }}>[{p.nome.toLowerCase()}]</b>{i < PARTES.length - 1 ? " " : ""}
            </span>
          ))}
        </div>
        <ol className="partes">
          {PARTES.map((p) => (
            <li key={p.nome}>
              <b style={{ color: p.cor }}>{p.nome}</b>: {p.texto}. <span className="suave">Ex.: {p.ex}.</span>
            </li>
          ))}
        </ol>
        {ref && <p className="suave">Datas relativas ("últimos 6 meses") contam a partir de <b>{ref}</b>, a data de
          referência dos dados, e consideram só meses completos. Sem período, a pergunta vale para todo o histórico
          (ou para a posição atual, no caso de estoque e contas a receber).</p>}
      </section>

      <section>
        <h2>Exemplos <span className="suave">(clique para colocar no chat e ajustar antes de enviar)</span></h2>
        <div className="perguntas-exemplo">
          {EXEMPLOS.map((e) => (
            <button key={e.texto} type="button" onClick={() => onUsar(e.texto)}>
              <span>{e.texto}</span>
              <small>{e.partes}</small>
            </button>
          ))}
        </div>
      </section>

      <section>
        <h2>Cuidados</h2>
        <ul className="cuidados">
          <li><b>Só existe o que está no catálogo.</b> Não há lucro líquido, despesas, impostos ou produção. Se pedir,
            a IA monta a tela mais próxima e avisa na descrição.</li>
          <li><b>Cada número tem os seus recortes.</b> O <i>faturamento</i> é do pedido inteiro, então não se divide
            por produto, qualidade ou atacado/varejo. Para isso, peça a <i>receita dos itens</i>. A meta é mensal: não
            dá para ver por dia.</li>
          <li><b>Estoque é foto de hoje.</b> "Estoque em março" não existe. A data do estoque é a de entrada do rolo,
            útil para ver a idade do estoque.</li>
          <li><b>Uma pergunta, uma tela.</b> Para assuntos diferentes, faça perguntas separadas. Elas ficam no
            histórico à direita.</li>
          <li><b>Se a IA não conseguir</b>, o erro aparece aqui com as tentativas dela. Reformule usando os nomes da
            lista abaixo.</li>
        </ul>
      </section>

      <section>
        <h2>O que dá para perguntar</h2>
        {!cat && <p className="suave">Carregando o catálogo…</p>}
        {cat?.assuntos.map((a) => (
          <details key={a.fato} className="assunto">
            <summary><b>{a.titulo}</b> <span className="suave">— {a.descricao}</span></summary>
            <div className="assunto-corpo">
              <div>
                <h3>Números</h3>
                <ul>
                  {a.metricas.map((m) => (
                    <li key={m.rotulo} title={m.descricao}>
                      {m.rotulo}{m.sinonimos.length > 0 && <span className="suave"> ({m.sinonimos.join(", ")})</span>}
                    </li>
                  ))}
                </ul>
              </div>
              <div>
                <h3>Recortes que combinam</h3>
                <p>{a.dimensoes.join(" · ")}</p>
              </div>
            </div>
          </details>
        ))}
      </section>
    </div>
  );
}
