"""Google Agenda com um Google falso: login por PKCE, ida dos eventos e login vencido."""
import base64
import hashlib
import json
import socket
import threading
import urllib.error
import urllib.request
from urllib.parse import parse_qs, unquote, urlsplit

import pytest

from radar2.agenda import google
from radar2.erros import ErroApp
from radar2.rede import Resposta

CLIENTE = {"id": "123-inventado.apps.googleusercontent.com", "segredo": "segredo-inventado"}
EVENTO = {"id": "radar00001", "titulo": "Retornar: Padaria Inventada", "detalhe": "2 dias sem resposta", "inicio": "2026-12-28T02:30:00Z", "fim": None}


REDE = socket.create_connection


@pytest.fixture(autouse=True)
def so_este_pc(monkeypatch):
    """A volta do login chega em 127.0.0.1. O resto da rede continua proibido."""
    def local(endereco, *a, **k):
        assert endereco[0] == "127.0.0.1", "teste tentou usar a rede"
        return REDE(endereco, *a, **k)
    monkeypatch.setattr(socket, "create_connection", local)


class Google:
    def __init__(self):
        self.pedidos, self.eventos, self.falha, self.escopo = [], {}, "", google.ESCOPO

    def __call__(self, metodo, url, *, cabecalhos=None, corpo=None, **_):
        p = urlsplit(url)
        self.pedidos.append((metodo, p.path, corpo, cabecalhos or {}))
        if self.falha:
            raise ErroApp(self.falha)
        if p.hostname == "oauth2.googleapis.com":
            corpo = corpo.decode() if isinstance(corpo, bytes) else corpo
            self.troca = {k: v[0] for k, v in parse_qs(corpo).items()}
            return self._json({} if p.path == "/revoke" else {"access_token": "acesso-1", "refresh_token": "renova-1", "expires_in": 3599, "scope": self.escopo, "token_type": "Bearer"})
        assert p.hostname == "www.googleapis.com" and cabecalhos["Authorization"] == "Bearer acesso-1"
        if p.path == "/calendar/v3/calendars":
            return self._json({"id": "agenda@inventada", **corpo})
        if metodo == "GET" and unquote(p.path) == "/calendar/v3/calendars/agenda@inventada":
            return self._json({"id": "agenda@inventada"})
        if not unquote(p.path).startswith("/calendar/v3/calendars/agenda@inventada/"):
            raise ErroApp("pedido_recusado")
        assert unquote(p.path).startswith("/calendar/v3/calendars/agenda@inventada/events")
        ident = corpo["id"] if metodo == "POST" else p.path.rsplit("/", 1)[1]
        if metodo == "POST" and ident in self.eventos or metodo in ("PUT", "GET", "DELETE") and ident not in self.eventos:
            raise ErroApp("pedido_recusado")
        if metodo == "DELETE":
            if self.eventos[ident]["status"] == "cancelled":
                raise ErroApp("pedido_recusado")
            self.eventos[ident]["status"] = "cancelled"
            return Resposta(204, {}, b"")
        if metodo != "GET":
            self.eventos[ident] = corpo
        return self._json(self.eventos[ident])

    @staticmethod
    def _json(d):
        return Resposta(200, {}, json.dumps(d).encode())


def ir(url, host=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"Host": host} if host else {}), timeout=5) as r:
            return r.status, r.read().decode(), r.headers
    except urllib.error.HTTPError as erro:
        return erro.code, "", erro.headers


def entrar(g, volta, prazo=10):
    login, saida = google.Login(CLIENTE, pedir=g, prazo=prazo), {}

    def espera():
        try:
            saida["r"] = login.esperar()
        except ErroApp as erro:
            saida["erro"] = erro
    fio = threading.Thread(target=espera)
    fio.start()
    pedido = {k: v[0] for k, v in parse_qs(urlsplit(login.endereco).query).items()}
    volta(login, pedido)
    fio.join(15)
    assert not fio.is_alive()
    return saida, pedido


def test_arquivo_do_cliente():
    bom = {"installed": {"client_id": CLIENTE["id"], "client_secret": CLIENTE["segredo"], "token_uri": "https://mau.example/token"}}
    assert google.ler_cliente(json.dumps(bom).encode()) == CLIENTE
    for ruim in (b"", b"[]", b"{", b'{"installed": 1}', json.dumps({"web": bom["installed"]}).encode(), json.dumps({"installed": {**bom["installed"], "client_id": "x.example"}}).encode(), json.dumps(bom).encode() + b" " * 10_001):
        with pytest.raises(ErroApp) as erro:
            google.ler_cliente(ruim)
        assert erro.value.codigo == "arquivo_invalido"


def test_A15_login_com_pkce_e_state():
    g = Google()

    def volta(login, p):
        assert login.endereco.startswith("https://accounts.google.com/o/oauth2/v2/auth?") and p["scope"] == google.ESCOPO and p["access_type"] == "offline" and p["code_challenge_method"] == "S256"
        assert p["redirect_uri"].startswith("http://127.0.0.1:") and CLIENTE["segredo"] not in login.endereco
        assert ir(p["redirect_uri"] + "?code=c&state=trocado")[0] == 400 and ir(p["redirect_uri"] + "?code=c")[0] == 400
        assert ir(p["redirect_uri"] + f"?code=c&state={p['state']}", host="mau.example")[0] == 400 and ir(p["redirect_uri"] + f"x?code=c&state={p['state']}")[0] == 400
        assert not g.pedidos
        status, pagina, cab = ir(p["redirect_uri"] + f"?code=codigo-1&state={p['state']}")
        assert status == 200 and "voltar ao Radar" in pagina and "codigo-1" not in pagina and "default-src 'none'" in cab["Content-Security-Policy"]
    saida, p = entrar(g, volta)
    assert saida == {"r": "renova-1"} and g.troca["code"] == "codigo-1" and g.troca["redirect_uri"] == p["redirect_uri"] and g.troca["client_secret"] == CLIENTE["segredo"]
    assert base64.urlsafe_b64encode(hashlib.sha256(g.troca["code_verifier"].encode()).digest()).decode().rstrip("=") == p["code_challenge"]
    with pytest.raises(urllib.error.URLError):
        urllib.request.urlopen(p["redirect_uri"], timeout=2)


def test_login_recusado_cancelado_vencido_e_com_permissao_a_mais():
    saida, _ = entrar(Google(), lambda _l, p: ir(p["redirect_uri"] + f"?error=access_denied&state={p['state']}"))
    assert saida["erro"].codigo == "login_recusado"
    saida, _ = entrar(Google(), lambda login, _p: login.cancelar())
    assert saida["erro"].codigo == "login_cancelado"
    saida, _ = entrar(Google(), lambda _l, _p: None, prazo=0.3)
    assert saida["erro"].codigo == "login_demorou"
    g = Google()
    g.escopo = google.ESCOPO + " https://www.googleapis.com/auth/calendar"
    saida, _ = entrar(g, lambda _l, p: ir(p["redirect_uri"] + f"?code=c&state={p['state']}"))
    assert saida["erro"].codigo == "login_recusado" and g.pedidos[-1][1] == "/revoke"


def test_AGE3_login_vencido():
    g = Google()
    assert google.acesso(CLIENTE, "renova-1", pedir=g) == "acesso-1" and g.troca["grant_type"] == "refresh_token"
    for falha, codigo in (("pedido_recusado", "login_vencido"), ("chave_recusada", "login_vencido"), ("sem_internet", "sem_internet"), ("servico_fora", "servico_fora")):
        g.falha = falha
        with pytest.raises(ErroApp) as erro:
            google.acesso(CLIENTE, "renova-1", pedir=g)
        assert erro.value.codigo == codigo and "renova-1" not in erro.value.mensagem


def test_AGE2_AGE4_enviar_de_novo_nao_duplica():
    g = Google()
    agenda = google.criar_agenda("acesso-1", pedir=g)
    assert agenda == "agenda@inventada" and g.pedidos[-1][2] == {"summary": "Radar do Cliente", "timeZone": "America/Sao_Paulo"}
    google.enviar("acesso-1", agenda, EVENTO, pedir=g)
    google.enviar("acesso-1", agenda, {**EVENTO, "titulo": "Mudou"}, pedir=g)
    assert list(g.eventos) == ["radar00001"]
    e = g.eventos["radar00001"]
    assert e["summary"] == "Mudou" and e["start"] == {"dateTime": "2026-12-28T02:30:00Z", "timeZone": "America/Sao_Paulo"} and e["end"]["dateTime"] == "2026-12-28T03:00:00Z"
    assert e["reminders"] == {"useDefault": False, "overrides": [{"method": "popup", "minutes": 30}, {"method": "popup", "minutes": 5}]} and e["description"] == EVENTO["detalhe"]
    with pytest.raises(ErroApp):
        google.enviar("acesso-1", agenda, {**EVENTO, "id": "Com Espaço/../x"}, pedir=g)


def test_AGE5_apagar_e_voltar():
    g = Google()
    google.enviar("acesso-1", "agenda@inventada", EVENTO, pedir=g)
    google.apagar("acesso-1", "agenda@inventada", EVENTO["id"], pedir=g)
    google.apagar("acesso-1", "agenda@inventada", EVENTO["id"], pedir=g)
    google.apagar("acesso-1", "agenda@inventada", "radar99999", pedir=g)
    assert g.eventos[EVENTO["id"]]["status"] == "cancelled"
    google.enviar("acesso-1", "agenda@inventada", EVENTO, pedir=g)
    assert g.eventos[EVENTO["id"]]["status"] == "confirmed"
    g.falha = "chave_recusada"
    with pytest.raises(ErroApp) as erro:
        google.apagar("acesso-1", "agenda@inventada", EVENTO["id"], pedir=g)
    assert erro.value.codigo == "login_vencido"
    google.revogar("renova-1", pedir=g)


def test_agenda_que_foi_apagada_no_google_nao_existe():
    g = Google()
    assert google.agenda_existe("acesso-1", "agenda@inventada", pedir=g) is True
    assert google.agenda_existe("acesso-1", "outra@inventada", pedir=g) is False
    g.falha = "sem_internet"
    with pytest.raises(ErroApp) as erro:
        google.agenda_existe("acesso-1", "agenda@inventada", pedir=g)
    assert erro.value.codigo == "sem_internet"
