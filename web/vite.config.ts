import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import type { ServerResponse } from "node:http";

const API = "http://127.0.0.1:8000";

/** Descreve um erro de conexão do Node (AggregateError junta as tentativas IPv4/IPv6). */
function descrever(err: NodeJS.ErrnoException & { errors?: NodeJS.ErrnoException[] }) {
  const partes = err.errors?.length ? err.errors : [err];
  return partes.map((e) => `${e.code ?? e.name}: ${e.message}`).join(" | ");
}

// Em desenvolvimento, /api vai para o FastAPI (uvicorn api.app:app, porta 8000).
// Se a API não responder, devolvemos um erro DETALHADO em vez do "500" vazio do Vite.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": {
        target: API,
        configure: (proxy) => {
          proxy.on("error", (err, req, res) => {
            const resp = res as ServerResponse;
            if (!resp || resp.headersSent || typeof resp.writeHead !== "function") return;
            const e = err as NodeJS.ErrnoException & { errors?: NodeJS.ErrnoException[] };
            const codigos = (e.errors ?? [e]).map((x) => x.code).filter(Boolean);
            resp.writeHead(502, { "Content-Type": "application/json; charset=utf-8" });
            resp.end(JSON.stringify({
              detail: {
                mensagem: `O front (Vite) não conseguiu falar com a API em ${API}.`,
                tipo: `${e.name}${codigos.length ? ` (${codigos.join(", ")})` : ""}`,
                causa: descrever(e),
                dica: codigos.includes("ECONNREFUSED")
                  ? "A API não está rodando. Na raiz do projeto, execute: uvicorn api.app:app --reload"
                  : "Verifique se a API está rodando na porta 8000 e o log do terminal dela.",
                rota: `${req.method} ${req.url}`,
                origem: "proxy do Vite",
                stack: e.stack,
              },
            }));
          });
        },
      },
    },
  },
});
