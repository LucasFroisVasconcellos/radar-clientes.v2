"""Chaves dos servicos (D4, JAN7, JAN8). Tudo inventado; a rede e um falso."""
import json
import logging
import sys

import pytest

from radar2 import chaves, registro, segredos
from radar2.config import pasta_dados
from radar2.erros import ErroApp
from radar2.rede import Resposta

SERPER, GEMINI, TOKEN = "serper-inventada-123456", "gemini-inventada-123456", "token-inventado-1234567890"
CONTA, KV = "a" * 32, "b" * 32


@pytest.fixture(autouse=True)
def cifra(monkeypatch):
    """Fora do Windows nao ha DPAPI: troca simples, so no teste."""
    if sys.platform != "win32":
        troca = lambda _f, d: bytes(b ^ 0x5A for b in d)  # noqa: E731
        for f in (segredos.ler, segredos.gravar, segredos.configurados, segredos.apagar):
            monkeypatch.setattr(f, "__defaults__", (troca,))


class Rede:
    def __init__(self, *respostas):
        self.respostas, self.pedidos = list(respostas), []

    def __call__(self, metodo, url, **k):
        self.pedidos.append((metodo, url, k))
        r = self.respostas.pop(0)
        if isinstance(r, Exception):
            raise r
        return Resposta(200, {}, json.dumps(r).encode())


def test_serper_mostra_o_saldo_sem_gastar():
    chaves.guardar("serper", {"chave": f"  {SERPER}\n"})
    r = Rede({"balance": 2431})
    assert chaves.testar("serper", pedir=r) == "Funciona. Restam 2.431 buscas."
    metodo, url, k = r.pedidos[0]
    assert (metodo, url) == ("GET", "https://google.serper.dev/account") and k["cabecalhos"] == {"X-API-KEY": SERPER} and not k.get("gasta")


def test_gemini_chave_no_cabecalho_nunca_na_url():
    chaves.guardar("gemini", {"chave": GEMINI})
    r = Rede({"models": [{"name": "models/x"}]})
    assert chaves.testar("gemini", pedir=r).startswith("Funciona.")
    assert GEMINI not in r.pedidos[0][1] and r.pedidos[0][2]["cabecalhos"] == {"x-goog-api-key": GEMINI} and r.pedidos[0][0] == "GET"


def test_cloudflare_confere_kv_e_imagens_e_diz_o_que_falta():
    chaves.guardar("cloudflare", {"conta": CONTA, "token": TOKEN, "kv": KV})
    r = Rede({"success": True, "result": []}, {"success": True, "result": []})
    assert chaves.testar("cloudflare", pedir=r).startswith("Funciona.")
    assert f"/accounts/{CONTA}/storage/kv/namespaces/{KV}/keys" in r.pedidos[0][1] and f"/accounts/{CONTA}/ai/" in r.pedidos[1][1]
    assert all(p[0] == "GET" and p[2]["cabecalhos"] == {"Authorization": f"Bearer {TOKEN}"} for p in r.pedidos)
    recusa = ErroApp("chave_recusada", "x")
    with pytest.raises(ErroApp, match="Workers KV Storage"):
        chaves.testar("cloudflare", pedir=Rede(recusa, {"success": True}))
    with pytest.raises(ErroApp, match="Workers AI"):
        chaves.testar("cloudflare", pedir=Rede({"success": True}, recusa))


def test_pix_confere_o_formato_antes_de_guardar():
    chaves.guardar("pix", {"tipo": "email", "chave": "a.b@exemplo.com", "nome": "Fulano Exemplo", "cidade": "Vila Exemplo"})
    assert "pix" in chaves.situacao() and chaves.testar("pix", pedir=Rede()).startswith("Formato certo")
    with pytest.raises(ErroApp) as e:
        chaves.guardar("pix", {"tipo": "cpf", "chave": "52998224724", "nome": "Fulano", "cidade": "Vila"})
    assert "52998224724" not in e.value.mensagem and chaves.ler_pix()["tipo"] == "email"


@pytest.mark.parametrize("servico, campos", [("serper", {"chave": ""}), ("serper", {"chave": "com espaco no meio"}), ("serper", {"chave": "x" * 500}), ("serper", {"outra": SERPER}), ("inventado", {"chave": SERPER}),
                                             ("cloudflare", {"conta": "../x", "token": TOKEN, "kv": KV}), ("cloudflare", {"conta": CONTA, "token": TOKEN}), ("hmac", {"chave": SERPER})])
def test_recusa_formato_errado_sem_repetir_o_valor(servico, campos):
    with pytest.raises(ErroApp) as e:
        chaves.guardar(servico, campos)
    assert chaves.situacao() == set() and not any(v and v in e.value.mensagem for v in campos.values())


def test_apagar_e_sem_chave():
    chaves.guardar("cloudflare", {"conta": CONTA, "token": TOKEN, "kv": KV})
    chaves.guardar("serper", {"chave": SERPER})
    chaves.apagar("cloudflare")
    assert chaves.situacao() == {"serper"} and set(segredos.ler()) == {"serper"}
    with pytest.raises(ErroApp) as e:
        chaves.testar("cloudflare", pedir=Rede())
    assert e.value.codigo == "falta_chave" and "Ajustes" in e.value.mensagem


def test_resposta_estranha_nao_vira_funciona():
    chaves.guardar("serper", {"chave": SERPER})
    for ruim in ({}, {"balance": "muito"}, {"balance": True}, {"balance": -1}):
        with pytest.raises(ErroApp):
            chaves.testar("serper", pedir=Rede(ruim))


def test_JAN7_ponte_nunca_devolve_o_valor(monkeypatch):
    from PySide6.QtGui import QGuiApplication

    from radar2.dados import db
    from radar2.telas.ponte_ajustes import PonteAjustes
    app = QGuiApplication.instance() or QGuiApplication(["t", "-platform", "offscreen"])
    db.migrar(pasta_dados() / "dados.db").close()
    ponte, avisos = PonteAjustes(), []
    ponte.aviso.connect(avisos.append)
    ponte.falhou.connect(lambda c, m: avisos.append(c + m))
    assert ponte.guardar("serper", {"chave": SERPER}) is True and ponte.guardar("serper", {"chave": "ruim ruim"}) is False
    assert ponte.guardar("pix", {"tipo": "email", "chave": "a.b@exemplo.com", "nome": "Fulano Exemplo", "cidade": "Vila"}) is True
    meta, visto = ponte.metaObject(), []
    for i in range(meta.propertyCount()):
        visto.append(repr(ponte.property(meta.property(i).name())))
    tudo = " ".join(visto + avisos)
    assert SERPER not in tudo and "a.b@exemplo.com" not in tudo and avisos
    assert {s["id"]: s["pronto"] for s in ponte.servicos} == {"serper": True, "gemini": False, "cloudflare": False, "pix": True, "google": False}
    assert app


def test_JAN8_registro_sem_dado_de_pessoa_nem_chave():
    log = registro.iniciar()
    nome = "Barbearia do Fulano Inventado"
    try:
        raise RuntimeError(f"{nome} (16) 90000-0001 {SERPER}")
    except RuntimeError:
        log.exception("tarefa falhou")
    try:
        try:
            raise ValueError(nome)
        except ValueError as e:
            raise KeyError(nome) from e
    except KeyError:
        log.exception("tarefa falhou")
    for h in log.handlers:
        h.flush()
    texto = (pasta_dados() / "registro.log").read_text(encoding="utf-8")
    assert "RuntimeError" in texto and "KeyError" in texto and "test_chaves.py" in texto
    assert not any(p in texto for p in (nome, "Fulano", "90000", SERPER))
    for h in list(log.handlers):
        h.close()
        log.removeHandler(h)
    assert logging.getLogger("radar2").handlers == []
