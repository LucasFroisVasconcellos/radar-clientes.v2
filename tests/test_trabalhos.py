"""Trabalho longo: um por tipo, com progresso, parar e continuar. JAN6: matar no meio nao estraga nada."""
import json
import subprocess
import sys
import threading
import time

import pytest
from PySide6.QtCore import QCoreApplication

from radar2 import tarefas
from radar2.config import pasta_dados
from radar2.dados import db, trabalhos
from radar2.erros import ErroApp

N = "2026-12-25T17:00:00Z"


@pytest.fixture
def app():
    return QCoreApplication.instance() or QCoreApplication([])


@pytest.fixture
def arquivo():
    caminho = pasta_dados() / "dados.db"
    db.migrar(caminho).close()
    return caminho


def ate(app, condicao, segundos=5):
    fim = time.monotonic() + segundos
    while not condicao():
        assert time.monotonic() < fim, "demorou"
        app.processEvents()
        time.sleep(0.005)


def linha(arquivo):
    c = db.abrir(arquivo)
    try:
        r = dict(c.execute("SELECT * FROM trabalhos ORDER BY id DESC LIMIT 1").fetchone())
        return r["estado"], json.loads(r["progresso"]), r["erro"]
    finally:
        c.close()


def test_um_por_tipo_e_volta_parado(arquivo):
    c = db.abrir(arquivo)
    ident = trabalhos.comecar(c, "busca", N)
    with pytest.raises(ErroApp) as e:
        trabalhos.comecar(c, "busca", N)
    assert e.value.codigo == "ja_rodando"
    trabalhos.comecar(c, "copia", N)
    trabalhos.anotar(c, ident, {"feitos": 3}, N)
    assert trabalhos.ao_abrir(c, N) == 2 and trabalhos.ao_abrir(c, N) == 0
    parado = trabalhos.parado(c, "busca")
    assert (parado["id"], parado["progresso"]) == (ident, {"feitos": 3}) and trabalhos.parado(c, "receita") is None
    trabalhos.comecar(c, "busca", N)
    c.close()


def test_progresso_e_fim(app, arquivo):
    passos, prontos = [], []

    def funcao(controle, total):
        for i in range(total):
            controle.passo({"feitos": i + 1})
        return threading.get_ident()
    tarefas.rodar_longo("busca", funcao, 3, progresso=passos.append, pronto=prontos.append)
    ate(app, lambda: prontos)
    assert passos[-1] == {"feitos": 3} and prontos[0] != threading.get_ident() and linha(arquivo) == ("feito", {"feitos": 3}, "")


def test_parar_e_conferido_a_cada_passo(app, arquivo):
    comecou, parados, prontos = threading.Event(), [], []

    def funcao(controle):
        for i in range(100000):
            controle.passo({"feitos": i})
            comecou.set()
            time.sleep(0.002)
    vivo = tarefas.rodar_longo("busca", funcao, pronto=prontos.append, parou=parados.append)
    comecou.wait(5)
    vivo.parar()
    ate(app, lambda: parados)
    assert not prontos and linha(arquivo)[0] == "parado" and parados[0]["feitos"] >= 0


@pytest.mark.parametrize("erro, codigo, guardado", [(ErroApp("cota", "A cota acabou."), "cota", "A cota acabou."), (RuntimeError("fone (16) 90000-0001"), "interno", "Algo deu errado. Tente de novo. O detalhe está no arquivo registro.log, em Ajustes, Sobre, Pasta dos dados.")])
def test_falha_avisa_e_guarda(app, arquivo, erro, codigo, guardado):
    falhas = []

    def funcao(_controle):
        raise erro
    tarefas.rodar_longo("busca", funcao, falhou=lambda c, m: falhas.append((c, m)))
    ate(app, lambda: falhas)
    assert falhas == [(codigo, guardado)] and linha(arquivo) == ("falhou", {}, guardado)


def test_segundo_do_mesmo_tipo_falha_sem_tocar_no_primeiro(app, arquivo):
    solta, falhas, prontos = threading.Event(), [], []
    tarefas.rodar_longo("busca", lambda _c: solta.wait(5), pronto=prontos.append)
    ate(app, lambda: db.abrir(arquivo).execute("SELECT count(*) FROM trabalhos").fetchone()[0] == 1)
    tarefas.rodar_longo("busca", lambda _c: 1, falhou=lambda c, _m: falhas.append(c))
    ate(app, lambda: falhas)
    solta.set()
    ate(app, lambda: prontos)
    assert falhas == ["ja_rodando"] and linha(arquivo)[0] == "feito"


def test_JAN6_QUA7_matar_no_meio_nao_corrompe(arquivo):
    codigo = """
import os, sys
from radar2.config import pasta_dados
from radar2.dados import db, trabalhos
c = db.abrir(pasta_dados() / "dados.db")
i = trabalhos.comecar(c, "busca", "2026-12-25T17:00:00Z")
trabalhos.anotar(c, i, {"feitos": 7}, "2026-12-25T17:00:00Z")
c.execute("BEGIN IMMEDIATE")
c.execute("INSERT INTO ajustes VALUES('tema_escuro','true','x')")
os._exit(9)
"""
    assert subprocess.run([sys.executable, "-c", codigo], timeout=30, check=False).returncode == 9
    c = db.migrar(arquivo)
    assert c.execute("PRAGMA integrity_check").fetchone()[0] == "ok" and c.execute("SELECT count(*) FROM ajustes").fetchone()[0] == 0
    assert trabalhos.ao_abrir(c, N) == 1 and trabalhos.parado(c, "busca")["progresso"] == {"feitos": 7}
    c.close()


def test_relogio_roda_ao_abrir_e_um_erro_nao_para_os_outros(app, arquivo):
    vistos = []

    def ruim(_con, _agora):
        raise RuntimeError("x")
    relogio = tarefas.Relogio([ruim, lambda con, agora: vistos.append((con.execute("SELECT 1").fetchone()[0], agora[-1], threading.get_ident()))])
    assert relogio.intervalo == 60_000
    relogio.comecar()
    ate(app, lambda: vistos)
    assert vistos[0][:2] == (1, "Z") and vistos[0][2] != threading.get_ident()
    relogio.parar()


def test_relogio_nao_encavala(app, arquivo):
    solta, vezes = threading.Event(), []
    relogio = tarefas.Relogio([lambda _c, _a: (vezes.append(1), solta.wait(5))])
    relogio.passar()
    ate(app, lambda: vezes)
    relogio.passar()
    relogio.passar()
    solta.set()
    ate(app, lambda: not relogio.ocupado)
    assert len(vezes) == 1
    relogio.passar()
    ate(app, lambda: len(vezes) == 2)
