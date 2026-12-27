"""Situacao do site (B4). 'Nao deu para conferir' nunca vira 'fora do ar' (NOT3)."""
import socket
import ssl

import pytest

from radar2.empresas import analise
from radar2.empresas.busca_segura import Bloqueado
from tests.apoio import N, banco, empresa

BOA = b'<html><head><title>Padaria</title><meta name="description" content="Pao"><meta name="viewport" content="width=device-width, initial-scale=1"></head><body><a href="tel:+5516900000001">Ligar</a>' + b"<p>texto de verdade</p>" * 40


def baixa(status=200, corpo=BOA, url="https://padaria.exemplo.com/", tipo="text/html; charset=utf-8"):
    return lambda _u: {"url": url, "status": status, "tipo": tipo, "corpo": corpo}


def falha(erro):
    def f(_u):
        raise erro
    return f


def olhar(baixar, site="https://padaria.exemplo.com/", rede=None):
    sonos = []
    r = analise.analisar(site, rede, baixar=baixar, dormir=sonos.append)
    return r, sonos


def test_site_bom():
    r, _ = olhar(baixa())
    assert r["situacao"] == "bom" and all(r[k] == "sim" for k in ("abre", "ssl", "celular", "contato", "meta")) and r["problemas"] == []


def test_cada_problema():
    r, _ = olhar(baixa(corpo=BOA.replace(b"width=device-width", b"width=1024").replace(b"tel:", b"x:"), url="http://padaria.exemplo.com/"), "http://padaria.exemplo.com/")
    assert r["situacao"] == "com_problemas" and set(r["problemas"]) == {"ssl", "celular", "contato"}
    assert olhar(baixa(corpo=BOA.replace(b"tel:", b"https://wa.me/")))[0]["contato"] == "sim"


@pytest.mark.parametrize("status", [401, 403, 429])
def test_NOT3_recusa_nunca_vira_fora_do_ar(status):
    r, _ = olhar(baixa(status, b""))
    assert (r["abre"], r["situacao"], r["codigo_http"]) == ("nao_deu", "desconhecida", status)


def test_NOT3_pagina_so_com_javascript_nao_da_para_conferir():
    r, _ = olhar(baixa(corpo=b'<html><head><title>x</title></head><body><div id="root"></div><script src="/a.js"></script></body></html>'))
    assert r["abre"] == "sim" and r["celular"] == "nao_deu" and r["contato"] == "nao_deu" and r["situacao"] == "desconhecida"


@pytest.mark.parametrize("erro", [socket.gaierror(11001, "x"), ConnectionRefusedError()])
def test_fora_do_ar_so_depois_de_duas_tentativas(erro):
    r, sonos = olhar(falha(erro))
    assert (r["abre"], r["situacao"]) == ("nao", "fora_do_ar") and sonos == [30]
    assert olhar(baixa(503, b""))[0]["situacao"] == "fora_do_ar"


@pytest.mark.parametrize("erro", [TimeoutError(), Bloqueado("x"), ConnectionResetError(), UnicodeError()])
def test_duvida_nao_e_fora_do_ar(erro):
    assert olhar(falha(erro))[0]["situacao"] == "desconhecida"


def test_404_e_certificado_ruim():
    assert olhar(baixa(404, b""))[0]["situacao"] in ("com_problemas", "fora_do_ar", "desconhecida") and olhar(baixa(404, b""))[0]["abre"] != "sim"
    r, _ = olhar(falha(ssl.SSLCertVerificationError("x")))
    assert r["ssl"] == "nao" and r["situacao"] == "com_problemas" and "ssl" in r["problemas"]


@pytest.mark.parametrize("site, esperado", [(None, "sem_site"), ("https://www.instagram.com/padaria", "so_rede_social"), ("https://pt-br.facebook.com/x", "so_rede_social"), ("https://www.ifood.com.br/x", "so_plataforma"),
                                            ("https://linktr.ee/x", "so_plataforma"), ("https://sites.google.com/view/x", "so_plataforma")])
def test_B4_sem_visitar_quando_o_endereco_ja_diz(site, esperado):
    r, _ = olhar(falha(AssertionError("nao devia visitar")), site)
    assert r["situacao"] == esperado
    assert olhar(baixa(), "https://meuinstagram.com.br/")[0]["situacao"] == "bom"


def test_gravar_recalcula_a_nota(tmp_path):
    con = banco(tmp_path)
    e = empresa(con, site="https://www.instagram.com/x", avaliacoes=168, nota=4.8)
    analise.gravar(con, e, olhar(baixa(), "https://www.instagram.com/x")[0], N)
    linha = con.execute("SELECT situacao_site, pontuacao FROM empresas WHERE id=?", (e,)).fetchone()
    assert tuple(linha) == ("so_rede_social", 34 + 25 + 24 + 10) and con.execute("SELECT count(*) FROM analises_site").fetchone()[0] == 1
    analise.gravar(con, e, olhar(baixa(403, b""))[0], N)
    assert con.execute("SELECT situacao_site FROM empresas").fetchone()[0] == "desconhecida"
    con.close()


def test_NOT4_cada_ponto_explicado(tmp_path):
    con = banco(tmp_path)
    e = empresa(con, avaliacoes=168, nota=4.8, situacao_site="sem_site")
    partes = analise.explicar(con, e)
    assert sum(p["pontos"] for p in partes) == 99 and [p["texto"] for p in partes] == ["Sem site", "Tem celular", "168 avaliações no Google", "Nota 4,8 no Google"]
    assert analise.dica("sem_site") and analise.dica("bom") and "R$" not in analise.dica("sem_site")
    con.close()
