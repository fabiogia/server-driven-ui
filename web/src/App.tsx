import { useCallback, useEffect, useRef, useState } from "react";
import { api, ErroApi, type ItemHistorico, type Tela as TelaT } from "./api";
import { Chat, type Pendente } from "./components/Chat";
import { ErroPainel, type ErroNaTela } from "./components/ErroPainel";
import { Guia } from "./components/Guia";
import { Tela } from "./components/Tela";
import { lerRota, mesmaRota, nomeExemplo, urlDe, type Rota } from "./rota";

export function App() {
  const [rota, setRota] = useState<Rota>(() => lerRota());
  const [historico, setHistorico] = useState<ItemHistorico[]>([]);
  const [tela, setTela] = useState<TelaT | null>(null);
  const [carregando, setCarregando] = useState(false);
  const [pendente, setPendente] = useState<Pendente | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<ErroNaTela | null>(null); // mostrado por inteiro na área esquerda
  const [exemplos, setExemplos] = useState<string[]>([]);
  const [sugestao, setSugestao] = useState<{ texto: string; n: number }>();
  const ultimaCarga = useRef(0); // descarta respostas atrasadas quando o usuário navega rápido

  const recarregar = useCallback(
    () => api.listar().then(setHistorico).catch((e) => setErro({ acao: "carregar o histórico", erro: e })), []);

  /** Busca a tela de uma rota (exemplo ou pergunta do histórico). */
  const carregar = useCallback(async (r: Rota) => {
    const n = ++ultimaCarga.current;
    setErro(null);
    if (r.tipo === "inicio") { setTela(null); setCarregando(false); return; }
    setCarregando(true);
    try {
      const resp = r.tipo === "exemplo" ? await api.exemplo(r.nome) : await api.abrir(r.id);
      if (n !== ultimaCarga.current) return;
      setTela(resp.tela);
      if (!resp.tela) setErro({ acao: "abrir a pergunta", erro: new ErroApi(422, "sem tela", urlDe(r), "GET",
        "Esta pergunta não gerou tela: a IA não chegou a um bloco válido.",
        { mensagem: "Esta pergunta não gerou tela: a IA não chegou a um bloco válido.", tentativas: resp.tentativas,
          origem: "histórico" }, JSON.stringify(resp, null, 2)) });
    } catch (e) {
      if (n !== ultimaCarga.current) return;
      setTela(null);
      setErro({ acao: r.tipo === "exemplo" ? `abrir o exemplo ${r.nome}` : `abrir a pergunta #${r.id}`, erro: e });
    } finally {
      if (n === ultimaCarga.current) setCarregando(false);
    }
  }, []);

  /** Vai para outra tela, criando uma entrada no histórico do navegador (o botão Voltar funciona). */
  const navegar = useCallback((r: Rota, telaPronta?: TelaT | null) => {
    if (!mesmaRota(r, lerRota())) history.pushState(null, "", urlDe(r));
    setRota(r);
    if (telaPronta !== undefined) { ++ultimaCarga.current; setTela(telaPronta); setErro(null); setCarregando(false); }
    else carregar(r);
  }, [carregar]);

  useEffect(() => {
    recarregar();
    api.exemplos().then(setExemplos).catch((e) => setErro({ acao: "listar os exemplos", erro: e }));
    carregar(lerRota()); // abre direto a tela da URL (F5 ou link salvo)
    const aoVoltar = () => { const r = lerRota(); setRota(r); setPendente(null); carregar(r); };
    window.addEventListener("popstate", aoVoltar); // Voltar / Avançar do navegador
    return () => window.removeEventListener("popstate", aoVoltar);
  }, [recarregar, carregar]);

  useEffect(() => { document.title = tela ? `${tela.titulo} · Consultas ERP` : "Consultas ERP"; }, [tela]);

  const perguntar = async (pedido: string) => {
    setOcupado(true); setErro(null); setPendente({ pedido });
    try {
      const r = await api.perguntar(pedido);
      setPendente(null);
      if (r.id !== null) navegar({ tipo: "pergunta", id: r.id }, r.tela); // a tela já veio pronta: não recarrega
    } catch (e) {
      // 422 = a IA não chegou a um bloco válido; o servidor registrou no histórico como "falhou".
      // Outros erros (ex.: 503 sem GEMINI_API_KEY) não entram no histórico: ficam na bolha pendente.
      const salvoNoHistorico = e instanceof ErroApi && e.status === 422;
      setPendente(salvoNoHistorico ? null : { pedido, erro: `${(e as Error).message} (detalhes à esquerda)` });
      setErro({ acao: "enviar a pergunta", erro: e });
    } finally {
      setOcupado(false);
      recarregar();
    }
  };

  const selecionado = rota.tipo === "pergunta" ? rota.id : null;
  const local = rota.tipo === "exemplo" ? `Exemplo: ${nomeExemplo(rota.nome)}`
    : rota.tipo === "pergunta" ? `Pergunta #${rota.id}` : null;

  return (
    <div className="app">
      <main className="area">
        {rota.tipo !== "inicio" && (
          <nav className="barra-nav">
            <a href="/" onClick={(e) => { e.preventDefault(); navegar({ tipo: "inicio" }); }}>← Início</a>
            <span className="suave">/ {local}</span>
            {carregando && <span className="suave">· carregando…</span>}
          </nav>
        )}
        {erro && <ErroPainel e={erro} onFechar={() => setErro(null)} />}
        {tela && rota.tipo !== "inicio" ? <Tela tela={tela} /> : rota.tipo === "inicio" && (
          <div className="boas-vindas">
            <h1>Consultas do ERP de tecidos</h1>
            <p>Faça uma pergunta no chat à direita. A IA monta um bloco de consulta, o validador confere,
              a engine executa e a tela aparece aqui.</p>
            <Guia onUsar={(texto) => setSugestao((s) => ({ texto, n: (s?.n ?? 0) + 1 }))} />
            {exemplos.length > 0 && (
              <>
                <h2 className="titulo-secao">Telas prontas <span className="suave">(não usam a IA)</span></h2>
                <div className="exemplos">
                  {exemplos.map((n) => (
                    <a key={n} href={urlDe({ tipo: "exemplo", nome: n })}
                      onClick={(e) => { e.preventDefault(); navegar({ tipo: "exemplo", nome: n }); }}>
                      {nomeExemplo(n)}
                    </a>
                  ))}
                </div>
              </>
            )}
          </div>
        )}
      </main>
      <Chat historico={historico} selecionado={selecionado} pendente={pendente} ocupado={ocupado}
        onPerguntar={perguntar} onAbrir={(id) => { setPendente(null); navegar({ tipo: "pergunta", id }); }}
        sugestao={sugestao} />
    </div>
  );
}
