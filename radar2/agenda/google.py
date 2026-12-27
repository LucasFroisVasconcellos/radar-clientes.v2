"""Login local com PKCE e envio à agenda criada pelo Radar (V6, A15)."""
import base64
import hashlib
import json
import re
import secrets
import threading
import time
from contextlib import suppress
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from urllib.parse import parse_qs, quote, urlencode, urlsplit

from google.auth.exceptions import RefreshError
from google.auth.transport import Request
from google.oauth2.credentials import Credentials
from oauthlib.oauth2 import WebApplicationClient

from radar2.dados import datas
from radar2.erros import ErroApp

ESCOPO = "https://www.googleapis.com/auth/calendar.app.created"
_TOKEN = "https://oauth2.googleapis.com/token"  # noqa: S105
_CALENDARIOS = "https://www.googleapis.com/calendar/v3/calendars"
_FUSO = "America/Sao_Paulo"
_FORMULARIO = {"Content-Type": "application/x-www-form-urlencoded"}
_LOGIN_VENCIDO = "O login do Google venceu. Entre de novo em Ajustes, aba Chaves."
_PERMISSAO = "O Google não liberou a permissão certa. Entre de novo e marque a permissão da agenda."


def ler_cliente(dados: bytes) -> dict:
    try:
        if not isinstance(dados, bytes) or len(dados) > 10_000:
            raise ValueError
        arquivo = json.loads(dados)
        if not isinstance(arquivo, dict) or "web" in arquivo:
            raise ValueError
        instalado = arquivo.get("installed")
        if not isinstance(instalado, dict):
            raise ValueError
        ident, segredo = instalado.get("client_id"), instalado.get("client_secret")
        if (not isinstance(ident, str) or not ident.endswith(".apps.googleusercontent.com")
                or not isinstance(segredo, str) or not segredo.strip()):
            raise ValueError
    except (ValueError, UnicodeError, RecursionError):
        raise ErroApp("arquivo_invalido", "Esse não é o arquivo do Google. Crie uma credencial do tipo App para computador e baixe o JSON.") from None
    return {"id": ident, "segredo": segredo}


class _Servidor(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        # O traceback padrão do servidor não deve registrar dados do retorno OAuth.
        pass


class _Retorno(BaseHTTPRequestHandler):
    timeout = 5

    def log_message(self, format, *args):
        # O caminho contém o código OAuth: nem erros HTTP vão para o registro.
        pass

    def _responder(self, status):
        pagina = ("<!doctype html><html lang=\"pt-BR\"><meta charset=\"utf-8\">"
                  "<title>Radar do Cliente</title><p>Pronto. Pode fechar esta página e voltar ao Radar.</p></html>").encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(pagina)))
        self.send_header("Content-Security-Policy", "default-src 'none'")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        if self.command != "HEAD":
            self.wfile.write(pagina)

    def send_error(self, code, message=None, explain=None):
        self._responder(400)

    def do_GET(self):
        login = self.server.login
        try:
            partes = urlsplit(self.path)
            campos = parse_qs(partes.query, keep_blank_values=True, max_num_fields=20)
            state = campos.get("state", [""])
            codigo, erro = campos.get("code", []), campos.get("error", [])
            valido = (
                partes.path == "/" and not partes.scheme and not partes.netloc and not partes.fragment
                and self.headers.get_all("Host") == [login._host]
                and len(state) == 1 and secrets.compare_digest(state[0].encode(), login._state.encode())
                and ((len(codigo) == 1 and bool(codigo[0]) and not erro)
                     or (len(erro) == 1 and bool(erro[0]) and not codigo))
            )
        except (ValueError, UnicodeError):
            valido = False
        with login._trava:
            if not valido or login._recebido or login._cancelado.is_set() or time.monotonic() >= login._limite:
                aceito = False
            else:
                aceito = login._recebido = True
                login._codigo = codigo[0] if codigo else ""
                login._recusado = bool(erro)
        try:
            self._responder(200 if aceito else 400)
        finally:
            if aceito:
                login._acordar.set()


class Login:
    def __init__(self, cliente, *, pedir, prazo=300):
        self._cliente, self._pedir = dict(cliente), pedir
        self._state, self._verificador = secrets.token_urlsafe(32), secrets.token_urlsafe(64)
        self._trava = threading.Lock()
        self._acordar, self._cancelado = threading.Event(), threading.Event()
        self._recebido = self._recusado = self._esperando = False
        self._codigo = ""
        self._limite = time.monotonic() + prazo
        self._oauth = WebApplicationClient(cliente["id"])
        try:
            self._servidor = _Servidor(("127.0.0.1", 0), _Retorno)
        except OSError:
            raise ErroApp("login_recusado", "Não foi possível iniciar o login. Tente de novo em Ajustes, aba Chaves.") from None
        self._servidor.login = self
        self._host = f"127.0.0.1:{self._servidor.server_port}"
        self._volta = f"http://{self._host}/"
        try:
            desafio = base64.urlsafe_b64encode(hashlib.sha256(self._verificador.encode()).digest()).decode().rstrip("=")
            self.endereco = self._oauth.prepare_request_uri(
                "https://accounts.google.com/o/oauth2/v2/auth", redirect_uri=self._volta,
                scope=[ESCOPO], access_type="offline", prompt="consent", state=self._state,
                code_challenge=desafio, code_challenge_method="S256",
            )
            self._fio = threading.Thread(target=self._servidor.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
            self._fio.start()
        except Exception:
            self._servidor.server_close()
            raise ErroApp("login_recusado", "Não foi possível iniciar o login. Confira o arquivo do Google em Ajustes, aba Chaves.") from None

    def cancelar(self):
        self._cancelado.set()
        self._acordar.set()

    def _conferir_cancelamento(self):
        if self._cancelado.is_set():
            raise ErroApp("login_cancelado", "Login cancelado.")

    def esperar(self) -> str:
        with self._trava:
            if self._esperando:
                raise ErroApp("login_recusado", "Este login já foi usado. Entre de novo em Ajustes, aba Chaves.")
            self._esperando = True
        try:
            pronto = self._acordar.wait(max(0, self._limite - time.monotonic()))
            self._conferir_cancelamento()
            if not pronto:
                raise ErroApp("login_demorou", "O tempo para entrar acabou. Entre de novo em Ajustes, aba Chaves.")
            if self._recusado:
                raise ErroApp("login_recusado", "O login não foi autorizado. Entre de novo e permita o acesso à agenda.")
            return self._trocar()
        finally:
            self._servidor.shutdown()
            self._fio.join()
            self._servidor.server_close()
            self._codigo = self._verificador = ""
            self._cliente.clear()

    def _trocar(self):
        corpo = self._oauth.prepare_request_body(
            code=self._codigo, redirect_uri=self._volta, include_client_id=True,
            client_secret=self._cliente["segredo"], code_verifier=self._verificador,
        )
        try:
            resposta = self._pedir("POST", _TOKEN, corpo=corpo.encode(), cabecalhos=_FORMULARIO, gasta=True).json()
        except ErroApp as erro:
            if erro.codigo in {"pedido_recusado", "chave_recusada"}:
                raise ErroApp("login_recusado", "O Google recusou o login. Entre de novo em Ajustes, aba Chaves.") from None
            raise
        tokens = [resposta.get(nome) for nome in ("access_token", "refresh_token")]
        if resposta.get("scope") != ESCOPO or not all(isinstance(t, str) and t.strip() for t in tokens):
            for token in tokens:
                if isinstance(token, str) and token:
                    revogar(token, pedir=self._pedir)
            raise ErroApp("login_recusado", _PERMISSAO)
        if self._cancelado.is_set():
            revogar(tokens[1], pedir=self._pedir)
            self._conferir_cancelamento()
        return tokens[1]


class _Transporte(Request):
    def __init__(self, pedir):
        self._pedir = pedir

    def __call__(self, url, method="GET", body=None, headers=None, timeout=None, **kwargs):
        if url != _TOKEN or method != "POST":
            raise ErroApp("endereco_proibido")
        resposta = self._pedir(method, url, corpo=body, cabecalhos=headers, prazo=30 if timeout is None else min(timeout, 30))
        return SimpleNamespace(status=resposta.status, headers=resposta.cabecalhos, data=resposta.corpo)


def acesso(cliente, refresh_token, *, pedir) -> str:
    credencial = Credentials(
        token=None, refresh_token=refresh_token, token_uri=_TOKEN,
        client_id=cliente["id"], client_secret=cliente["segredo"], scopes=[ESCOPO],
    )
    try:
        credencial.refresh(_Transporte(pedir))
    except RefreshError:
        raise ErroApp("login_vencido", _LOGIN_VENCIDO) from None
    except ErroApp as erro:
        if erro.codigo in {"pedido_recusado", "chave_recusada"}:
            raise ErroApp("login_vencido", _LOGIN_VENCIDO) from None
        raise
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
        raise ErroApp("resposta_ruim") from None
    if not isinstance(credencial.token, str) or not credencial.token.strip():
        raise ErroApp("resposta_ruim")
    return credencial.token


def _agenda(metodo, url, token, *, pedir, corpo=None):
    try:
        return pedir(metodo, url, cabecalhos={"Authorization": f"Bearer {token}"}, corpo=corpo)
    except ErroApp as erro:
        if erro.codigo == "chave_recusada":
            raise ErroApp("login_vencido", _LOGIN_VENCIDO) from None
        raise


def criar_agenda(token, *, pedir) -> str:
    resposta = _agenda("POST", _CALENDARIOS, token, pedir=pedir, corpo={"summary": "Radar do Cliente", "timeZone": _FUSO}).json()
    ident = resposta.get("id")
    if not isinstance(ident, str) or not 1 <= len(ident) <= 300:
        raise ErroApp("resposta_ruim")
    return ident


def agenda_existe(token, agenda, *, pedir) -> bool:
    try:
        _agenda("GET", f"{_CALENDARIOS}/{quote(agenda, safe='')}", token, pedir=pedir)
    except ErroApp as erro:
        if erro.codigo == "pedido_recusado":
            return False
        raise
    return True


def _identificador(ident):
    if not isinstance(ident, str) or not re.fullmatch(r"[a-v0-9]{5,1024}", ident):
        raise ErroApp("evento_invalido", "O compromisso está inválido. Confira os dados na Agenda.")
    return quote(ident, safe="")


def enviar(token, agenda, evento, *, pedir) -> None:
    ident = _identificador(evento.get("id"))
    inicio, fim = evento.get("inicio"), evento.get("fim")
    if not datas.valida(inicio) or (fim is not None and not datas.valida(fim)):
        raise ErroApp("evento_invalido", "Confira a data e a hora do compromisso na Agenda.")
    try:
        fim = datas.escrever(datas.ler(inicio) + timedelta(minutes=30)) if fim is None else fim
    except OverflowError:
        raise ErroApp("evento_invalido", "Confira a data e a hora do compromisso na Agenda.") from None
    corpo = {
        "id": evento["id"], "summary": evento["titulo"], "description": evento["detalhe"],
        "start": {"dateTime": inicio, "timeZone": _FUSO}, "end": {"dateTime": fim, "timeZone": _FUSO},
        "status": "confirmed",
        "reminders": {"useDefault": False, "overrides": [{"method": "popup", "minutes": 30}, {"method": "popup", "minutes": 5}]},
    }
    url = f"{_CALENDARIOS}/{quote(agenda, safe='')}/events"
    try:
        _agenda("POST", url, token, pedir=pedir, corpo=corpo)
    except ErroApp as erro:
        if erro.codigo != "pedido_recusado":
            raise
        _agenda("PUT", f"{url}/{ident}", token, pedir=pedir, corpo=corpo)


def apagar(token, agenda, ident, *, pedir) -> None:
    url = f"{_CALENDARIOS}/{quote(agenda, safe='')}/events/{_identificador(ident)}"
    try:
        _agenda("DELETE", url, token, pedir=pedir)
    except ErroApp as erro:
        if erro.codigo != "pedido_recusado":
            raise
        try:
            resposta = _agenda("GET", url, token, pedir=pedir).json()
        except ErroApp as conferencia:
            if conferencia.codigo == "pedido_recusado":
                return
            raise
        if resposta.get("status") != "cancelled":
            raise


def revogar(refresh_token, *, pedir) -> None:
    """E uma tentativa: se falhar, sair da conta continua."""
    with suppress(Exception):
        pedir("POST", "https://oauth2.googleapis.com/revoke", cabecalhos=_FORMULARIO,
              corpo=urlencode({"token": refresh_token}).encode())
