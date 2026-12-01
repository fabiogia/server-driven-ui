"""Testes da API do app web, com modelo falso (sem rede, sem chave)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.app import criar_app
from modelo_falso import ModeloRoteirizado

EXEMPLO = json.loads((Path(__file__).resolve().parent.parent / "grammar" / "exemplos"
                      / "01-faturamento-vs-meta-por-filial.json").read_text(encoding="utf-8"))


@pytest.fixture
def cliente(caminho_db, tmp_path):
    app = criar_app(caminho_db, tmp_path / "historico.db")
    return app, TestClient(app)


def roteiro(app, *respostas):
    m = ModeloRoteirizado(*respostas)
    app.state.modelo_factory = lambda: m
    return m


def test_pergunta_vira_tela_e_entra_no_historico(cliente):
    app, c = cliente
    errado = copy.deepcopy(EXEMPLO)
    errado["consultas"]["totais"]["metricas"][0] = "faturamentos"
    roteiro(app, errado, EXEMPLO)
    r = c.post("/api/perguntas", json={"pedido": "faturamento x meta por filial"})
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["status"] == "ok" and len(corpo["tentativas"]) == 2   # corrigiu na 2ª
    assert [w["tipo"] for w in corpo["tela"]["widgets"]][:1] == ["kpi"]
    assert '"sql"' not in r.text                                       # o front não recebe SQL

    lista = c.get("/api/perguntas").json()
    assert lista[0]["pedido"] == "faturamento x meta por filial" and lista[0]["tentativas"] == 2


def test_reabrir_recompila_sem_chamar_a_ia(cliente):
    app, c = cliente
    roteiro(app, EXEMPLO)
    id_ = c.post("/api/perguntas", json={"pedido": "faturamento"}).json()["id"]
    m = roteiro(app)  # sem respostas: se a IA fosse chamada, daria erro
    r = c.get(f"/api/perguntas/{id_}")
    assert r.status_code == 200 and len(r.json()["tela"]["widgets"]) == 6 and m.chamadas == []
    assert c.get("/api/perguntas/9999").status_code == 404


def test_falha_da_ia_vira_422_e_fica_registrada(cliente):
    app, c = cliente
    roteiro(app, "não sei", "não sei", "não sei")
    r = c.post("/api/perguntas", json={"pedido": "qual o sentido da vida"})
    assert r.status_code == 422 and len(r.json()["detail"]["tentativas"]) == 3
    assert c.get("/api/perguntas").json()[0]["status"] == "falhou"


def test_sem_chave_vira_503(cliente):
    app, c = cliente

    def sem_chave():
        raise RuntimeError("Defina a variável de ambiente GEMINI_API_KEY")
    app.state.modelo_factory = sem_chave
    r = c.post("/api/perguntas", json={"pedido": "faturamento"})
    d = r.json()["detail"]
    assert r.status_code == 503 and "GEMINI_API_KEY" in d["mensagem"] and d["dica"] and "Traceback" in d["stack"]


def test_erro_inesperado_volta_com_tipo_mensagem_e_stack(caminho_db, tmp_path):
    app = criar_app(caminho_db, tmp_path / "historico.db")
    c = TestClient(app, raise_server_exceptions=False)

    class Quebrado:
        def gerar(self, instrucoes, conversa, schema):
            raise ValueError("chave da API inválida (simulado)")
    app.state.modelo_factory = Quebrado
    r = c.post("/api/perguntas", json={"pedido": "faturamento"})
    d = r.json()["detail"]
    assert r.status_code == 500
    assert d["tipo"] == "builtins.ValueError" and "inválida" in d["mensagem"]
    assert "Traceback" in d["stack"] and "gerar" in d["stack"] and d["rota"] == "POST /api/perguntas"


def test_exemplos(cliente):
    _, c = cliente
    nomes = c.get("/api/exemplos").json()
    assert "05-ficha-dos-rolos-para-o-cliente" in nomes
    r = c.get("/api/exemplos/05-ficha-dos-rolos-para-o-cliente")
    assert r.json()["tela"]["widgets"][0]["tipo"] == "ficha_rolo"
    assert c.get("/api/exemplos/..%2Fsegredo").status_code == 404


def test_catalogo_para_o_guia_sem_detalhes_tecnicos(cliente):
    _, c = cliente
    r = c.get("/api/catalogo")
    d = r.json()
    assert d["data_referencia"] == "2026-12-01"
    vendas = next(a for a in d["assuntos"] if a["fato"] == "vendas")
    assert "Faturamento" in [m["rotulo"] for m in vendas["metricas"]] and "Região" in vendas["dimensoes"]
    metas = next(a for a in d["assuntos"] if a["fato"] == "metas")
    assert "Dia" not in metas["dimensoes"]          # meta é mensal
    assert "SELECT" not in r.text and '"sql"' not in r.text
