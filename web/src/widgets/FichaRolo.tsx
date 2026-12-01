import { useState } from "react";
import type { Valor, Widget } from "../api";
import { fmt, fmtDecimal, indice } from "../formatar";

// Cartão por rolo: saldo, rendimento (calculado) e calculadora metro <-> kg para o cliente.
export function FichaRolo({ w }: { w: Widget }) {
  const d = w.dados, ix = indice(d);
  const metricas = d.colunas.filter((c) => c.papel === "metrica");
  const outrasDims = d.colunas.filter((c) => c.papel === "dimensao" && c.nome !== "codigo_rolo");
  return (
    <div className="fichas">
      {d.linhas.map((l) => {
        const v = (n: string) => (n in ix ? l[ix[n]] : null);
        return (
          <div className="ficha" key={String(v("codigo_rolo"))}>
            <div className="cod">{String(v("codigo_rolo"))}</div>
            <div className="grupo">{outrasDims.map((c) => String(l[ix[c.nome]])).join(" · ")}</div>
            <dl>
              {metricas.map((c) => (
                <div key={c.nome} className="par"><dt>{c.rotulo}</dt><dd>{fmt(l[ix[c.nome]], c.formato)}</dd></div>
              ))}
            </dl>
            <Calculadora v={v} />
          </div>
        );
      })}
    </div>
  );
}

function Calculadora({ v }: { v: (n: string) => Valor }) {
  const rend = v("rendimento_medio") as number, saldoM = v("metros_em_estoque") as number,
    saldoKg = v("kg_em_estoque") as number;
  const precoM = v("preco_varejo_m_vista") as number | null, precoKg = v("preco_varejo_kg_vista") as number | null;
  const [metros, setMetros] = useState(""), [kg, setKg] = useState("");
  const [unidade, setUnidade] = useState<"M" | "KG" | null>(null);

  // Rendimento (m/kg): kg = metros / rendimento; metros = kg × rendimento. Metro ao cm, peso ao grama.
  let texto = "Digite metros ou quilos para ver a equivalência.", falta = false;
  if (unidade) {
    const m = unidade === "M" ? parseFloat(metros) || 0 : Math.round((parseFloat(kg) || 0) * rend * 100) / 100;
    const k = unidade === "KG" ? parseFloat(kg) || 0 : Math.round(((parseFloat(metros) || 0) / rend) * 1000) / 1000;
    // A venda é cobrada na unidade em que o cliente compra.
    const preco = unidade === "M" ? precoM : precoKg;
    const total = preco === null ? null : (unidade === "M" ? m : k) * preco;
    falta = m > saldoM || k > saldoKg;
    texto = `${fmtDecimal(m)} m ≈ ${fmtDecimal(k)} kg`
      + (total !== null ? ` · varejo à vista ≈ ${fmt(total, "moeda")}` : "")
      + (falta ? " · o rolo não tem tecido suficiente: escolha outro rolo do mesmo grupo." : "");
  }
  return (
    <div className="calc">
      <label>Quero <input type="number" min="0" step="0.1" placeholder="metros" value={metros}
        onChange={(e) => { setMetros(e.target.value); setKg(""); setUnidade("M"); }} /> m</label>
      <label>ou <input type="number" min="0" step="0.1" placeholder="kg" value={kg}
        onChange={(e) => { setKg(e.target.value); setMetros(""); setUnidade("KG"); }} /> kg</label>
      <div className={"rodape" + (falta ? " aviso" : "")} data-teste="calc-resultado">{texto}</div>
    </div>
  );
}
