import { useEffect, useRef, useState, type FormEvent } from "react";
import type { ItemHistorico } from "../api";

export interface Pendente {
  pedido: string;
  erro?: string;
}

interface Props {
  historico: ItemHistorico[]; // mais recente primeiro (como vem da API)
  selecionado: number | null;
  pendente: Pendente | null;
  ocupado: boolean;
  onPerguntar: (pedido: string) => void;
  onAbrir: (id: number) => void;
  sugestao?: { texto: string; n: number }; // vinda do guia da página inicial: preenche o campo
}

const hora = (iso: string) =>
  new Date(iso).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });

// Chat na lateral direita: cada pergunta é uma bolha do usuário + a resposta da IA (clicável).
export function Chat({ historico, selecionado, pendente, ocupado, onPerguntar, onAbrir, sugestao }: Props) {
  const [texto, setTexto] = useState("");
  const fim = useRef<HTMLDivElement>(null);
  const campo = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    if (!sugestao) return;
    setTexto(sugestao.texto);
    campo.current?.focus(); // o usuário pode ajustar o texto antes de enviar
  }, [sugestao]);
  useEffect(() => { fim.current?.scrollIntoView({ block: "end" }); }, [historico.length, pendente]);

  const enviar = (e: FormEvent) => {
    e.preventDefault();
    const t = texto.trim();
    if (t.length < 3 || ocupado) return;
    onPerguntar(t);
    setTexto("");
  };

  return (
    <aside className="chat">
      <div className="chat-topo">Perguntas</div>
      <div className="mensagens">
        {historico.length === 0 && !pendente && (
          <div className="vazio">Pergunte algo sobre vendas, estoque de rolos, metas ou contas a receber.</div>
        )}
        {[...historico].reverse().map((h) => (
          <div key={h.id} className="par-msg">
            <div className="msg usuario">{h.pedido}</div>
            <button type="button" className={`msg ia ${h.status}${h.id === selecionado ? " ativo" : ""}`}
              onClick={() => onAbrir(h.id)} title="Abrir esta tela">
              {h.status === "ok"
                ? <><strong>{h.titulo}</strong><span>{h.tentativas > 1 ? `corrigido em ${h.tentativas} tentativas` : "de primeira"} · {hora(h.criado_em)}</span></>
                : <><strong>Não consegui montar a tela.</strong><span>{h.tentativas} tentativas · {hora(h.criado_em)}</span></>}
            </button>
          </div>
        ))}
        {pendente && (
          <div className="par-msg">
            <div className="msg usuario">{pendente.pedido}</div>
            <div className={`msg ia ${pendente.erro ? "falhou" : "pensando"}`}>
              {pendente.erro ?? "Pensando… (IA gera o bloco, o validador confere, a engine consulta)"}
            </div>
          </div>
        )}
        <div ref={fim} />
      </div>
      <form className="entrada" onSubmit={enviar}>
        <textarea ref={campo} value={texto} onChange={(e) => setTexto(e.target.value)} rows={3} disabled={ocupado}
          placeholder="Ex.: faturamento por segmento de cliente nos últimos 12 meses"
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) enviar(e); }} />
        <button type="submit" disabled={ocupado || texto.trim().length < 3}>Perguntar</button>
      </form>
    </aside>
  );
}
