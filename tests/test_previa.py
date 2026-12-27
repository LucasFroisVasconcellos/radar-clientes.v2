import http.client
import json
import threading

import pytest

from radar2.config import pasta_dados
from radar2.dados import db
from radar2.erros import ErroApp
from radar2.previa import navegador
from radar2.previa.servidor import Previa
from radar2.sites import projetos
from radar2.telas.ponte_editor import PonteEditor
from tests.apoio import N, empresa


@pytest.fixture
def rede_local(monkeypatch):
    import socket
    real = socket.socket

    def local(endereco, *_a, **_k):
        assert endereco[0] == "127.0.0.1"
        s = real()
        s.settimeout(10)
        s.connect(endereco)
        return s
    monkeypatch.setattr(socket, "create_connection", local)


@pytest.fixture
def previa(rede_local):
    cliques = []
    p = Previa(lambda fim: f"<p>site</p>{fim}", cliques.append)
    p.cliques = cliques
    yield p
    p.fechar()


def pedir(p, rota="", metodo="GET", codigo=None, corpo=None, **cab):
    c = http.client.HTTPConnection("127.0.0.1", p.porta, timeout=10)
    cabecalho = {"Host": f"127.0.0.1:{p.porta}", **({"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{p.porta}"} if metodo == "POST" else {}), **{k.replace("_", "-"): v for k, v in cab.items()}}
    c.request(metodo, f"/{p.codigo if codigo is None else codigo}/{rota}", corpo, cabecalho)
    r = c.getresponse()
    return r.status, r.read(), r


def test_pagina_e_cabecalhos(previa):
    status, corpo, r = pedir(previa)
    assert status == 200 and b"previa.js" in corpo and "script-src 'self'" in r.getheader("Content-Security-Policy")
    assert pedir(previa, "previa.js")[0] == 200 and pedir(previa, "../x")[0] == 404 and pedir(previa, "img/" + "a" * 64 + ".webp")[0] == 404


def test_recusa_estranhos(previa):
    assert pedir(previa, codigo="errado")[0] == 403
    assert pedir(previa, Host="malvado.exemplo")[0] == 403
    assert pedir(previa, Sec_Fetch_Site="cross-site")[0] == 403
    bom = json.dumps({"id": "e_titulo"})
    assert pedir(previa, "clique", "POST", corpo=bom, Origin="https://malvado.exemplo")[0] == 403
    for ruim in ("{", "[]", json.dumps({"id": "<b>"}), json.dumps({"id": "e_titulo", "x": 1}), "x" * 201):
        assert pedir(previa, "clique", "POST", corpo=ruim)[0] == 400
    assert previa.cliques == []
    assert pedir(previa, "clique", "POST", corpo=bom)[0] == 204 and previa.cliques == ["e_titulo"]


def test_avisa_quando_muda(previa):
    recebido = []
    t = threading.Thread(target=lambda: recebido.append(pedir(previa, "versao?tenho=1")[1]))
    t.start()
    previa.atualizar()
    t.join(5)
    assert recebido == [b"2"]


def test_site_pronto_vai_sem_o_nosso_script(previa):
    status, corpo, _ = pedir(previa, "pronto")
    assert status == 200 and corpo == b"<p>site</p>"


def test_navegador_so_abre_quando_pedido(monkeypatch):
    abertos = []
    monkeypatch.setattr(navegador.webbrowser, "open", lambda e: abertos.append(e) or True)
    con = db.migrar(pasta_dados() / "dados.db")
    site = projetos.criar(con, empresa(con, ramo="Barbearia"), "simples", "barbearia", "cloudflare", N)
    con.close()
    editor = PonteEditor()
    editor.abrirSite(site)
    editor.iniciar_previa()
    editor.definirTexto(editor.campos[1]["id"], "Outro nome")
    editor.desfazer()
    assert abertos == []
    editor.verPronto()
    editor.fechar()
    editor._banco.fechar()
    assert len(abertos) == 1 and abertos[0].startswith("http://127.0.0.1:") and abertos[0].endswith("/pronto")


def test_sem_navegador_avisa(monkeypatch):
    monkeypatch.setattr(navegador.webbrowser, "open", lambda e: False)
    with pytest.raises(ErroApp, match="navegador"):
        navegador.abrir("http://127.0.0.1:1/x")
