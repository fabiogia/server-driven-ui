"""API HTTP do app web: pergunta -> IA -> bloco -> engine -> JSON de tela.

Uso (na raiz do projeto; a pergunta real exige GEMINI_API_KEY):
  uvicorn api.app:app --reload            # http://localhost:8000/docs mostra a API

Rotas:
  POST /api/perguntas          {pedido}  -> IA gera o bloco, engine monta a tela, salva no histórico
  GET  /api/perguntas                    -> histórico (mais recente primeiro), sem as telas
  GET  /api/perguntas/{id}               -> reabre: recompila o bloco salvo com os dados atuais (sem IA)
  GET  /api/catalogo                     -> o que dá para perguntar (guia da página inicial)
  GET  /api/exemplos                     -> nomes dos exemplos de grammar/exemplos
  GET  /api/exemplos/{nome}              -> tela de um exemplo (testar o front sem chave do Gemini)

O front recebe só o JSON de tela (descrição + dados). Nunca recebe SQL.
"""

from __future__ import annotations

import json
import traceback
from dataclasses import asdict
from pathlib import Path
from typing import Callable

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from agent.agente import AgenteFalhou, Modelo, ModeloGemini, gerar_bloco
from api.historico import CAMINHO_PADRAO, Historico
from compiler.compilador import BlocoInvalido, conectar_somente_leitura
from render.montar_tela import montar_tela
from semantic.catalogo import RAIZ, Catalogo

EXEMPLOS = RAIZ / "grammar" / "exemplos"

# Nome amigável de cada fato do catálogo, para o guia de perguntas da página inicial.
ASSUNTOS = {
    "vendas": "Vendas (pedidos)",
    "itens_vendidos": "Itens vendidos: produtos, margem, atacado x varejo",
    "estoque_rolos": "Estoque de rolos (posição atual)",
    "compras": "Compras (entradas de mercadoria)",
    "titulos": "Contas a receber",
    "recebimentos": "Recebimentos",
    "metas": "Metas de faturamento",
}


class NovaPergunta(BaseModel):
    pedido: str = Field(min_length=3, max_length=1000)


def criar_app(caminho_db: Path | str | None = None,
              caminho_historico: Path | str = CAMINHO_PADRAO,
              modelo_factory: Callable[[], Modelo] = ModeloGemini) -> FastAPI:
    app = FastAPI(title="SDUI ERP de tecidos", version="1")
    app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"],
                       allow_headers=["*"])
    cat = Catalogo()
    historico = Historico(caminho_historico)
    app.state.modelo_factory = modelo_factory  # os testes trocam por um modelo falso

    @app.exception_handler(Exception)
    async def erro_inesperado(request: Request, exc: Exception):
        # DESENVOLVIMENTO: devolve tudo (tipo, mensagem, stack) para aparecer na tela.
        # Em produção isto vai para um log e o cliente recebe só um id do erro.
        return JSONResponse(status_code=500, content={"detail": {
            "mensagem": str(exc) or type(exc).__name__,
            "tipo": f"{type(exc).__module__}.{type(exc).__qualname__}",
            "rota": f"{request.method} {request.url.path}",
            "origem": "API (Python)",
            "stack": "".join(traceback.format_exception(exc)),
        }})

    def tela_do_bloco(bloco: dict) -> dict:
        con = conectar_somente_leitura(caminho_db, cat)  # uma conexão por requisição, somente leitura
        try:
            return montar_tela(bloco, con, cat)
        finally:
            con.close()

    def resumo(reg: dict) -> dict:
        return {k: reg[k] for k in ("id", "pedido", "criado_em", "status", "titulo")} | {
            "tentativas": len(reg["tentativas"])}

    @app.post("/api/perguntas")
    def perguntar(p: NovaPergunta):
        try:
            modelo = app.state.modelo_factory()
        except RuntimeError as e:  # sem GEMINI_API_KEY
            raise HTTPException(503, {"mensagem": str(e), "tipo": "RuntimeError", "origem": "API (Python)",
                                      "dica": "Defina GEMINI_API_KEY no terminal da API e reinicie o uvicorn.",
                                      "stack": "".join(traceback.format_exception(e))})
        try:
            r = gerar_bloco(p.pedido, modelo, cat)
        except AgenteFalhou as e:
            reg = historico.salvar(p.pedido, "falhou", [asdict(t) for t in e.tentativas])
            raise HTTPException(422, {"mensagem": str(e), "tipo": "AgenteFalhou", "origem": "API (Python)",
                                      "dica": "Reformule a pergunta usando termos do catálogo (métricas e dimensões).",
                                      "registro": resumo(reg), "tentativas": reg["tentativas"]})
        tela = tela_do_bloco(r.bloco)
        reg = historico.salvar(p.pedido, "ok", [asdict(t) for t in r.tentativas], r.bloco)
        return {**reg, "tela": tela}

    @app.get("/api/perguntas")
    def listar():
        return [resumo(r) for r in historico.listar()]

    @app.get("/api/perguntas/{id_}")
    def abrir(id_: int):
        reg = historico.obter(id_)
        if not reg:
            raise HTTPException(404, "Pergunta não encontrada.")
        if reg["status"] != "ok":
            return {**reg, "tela": None}
        try:
            return {**reg, "tela": tela_do_bloco(reg["bloco"])}
        except BlocoInvalido as e:  # o catálogo mudou desde que a pergunta foi feita
            raise HTTPException(409, f"O bloco salvo não é mais válido: {e}")

    @app.get("/api/catalogo")
    def catalogo():
        """O que dá para perguntar: assuntos (fatos), números (métricas) e recortes (dimensões) que combinam.
        Só rótulos e descrições de negócio: nada de tabela ou SQL."""
        return {
            "data_referencia": cat.parametros.get("data_referencia", {}).get("padrao"),
            "assuntos": [{
                "fato": nf,
                "titulo": ASSUNTOS.get(nf, nf),
                "descricao": f.get("descricao", ""),
                "metricas": [{"rotulo": m["rotulo"], "descricao": m.get("descricao", ""),
                              "sinonimos": m.get("sinonimos", [])} for m in f["metricas"].values()],
                "dimensoes": [cat.dimensoes[d]["rotulo"] for d in cat.dimensoes_compativeis(nf)],
            } for nf, f in cat.fatos.items()],
        }

    @app.get("/api/exemplos")
    def exemplos():
        return sorted(p.stem for p in EXEMPLOS.glob("*.json"))

    @app.get("/api/exemplos/{nome}")
    def exemplo(nome: str):
        arq = EXEMPLOS / f"{nome}.json"
        if not nome.replace("-", "").isalnum() or not arq.exists():
            raise HTTPException(404, "Exemplo não encontrado.")
        bloco = json.loads(arq.read_text(encoding="utf-8"))
        return {"id": None, "pedido": bloco.get("descricao", nome), "bloco": bloco, "tela": tela_do_bloco(bloco)}

    return app


app = criar_app()
