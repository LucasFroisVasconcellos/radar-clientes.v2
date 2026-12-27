"""Pedidos aos serviços permitidos, com limites e repetição sem gasto duplicado."""
import http.client
import json
import re
import socket
import ssl
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from functools import cache
from urllib.parse import urljoin, urlsplit

from radar2.erros import ErroApp

_HOSTS = frozenset({
    "google.serper.dev", "generativelanguage.googleapis.com", "api.cloudflare.com",
    "www.googleapis.com", "oauth2.googleapis.com", "arquivos.receitafederal.gov.br",
    "servicodados.ibge.gov.br", "api.cnpja.com",
})
FOTO_GOOGLE = re.compile(r"lh\d{1,2}\.(?:googleusercontent|ggpht)\.com")      # so a foto do negocio que veio na busca (B9)
_REDIRECIONAMENTOS = {301, 302, 303, 307, 308}
_ESPERAS = (1, 4, 10)
_QUEM = "RadarDoCliente/2.0"           # sem nome proprio, a Cloudflare recusa o Python (erro 1010) e a amostra nunca abre


def _validos(certificados, prontos, agora) -> bytes:
    """`certificados` e `prontos` vem na mesma ordem: a ficha e o arquivo de cada um."""
    return b"".join(arquivo for ficha, arquivo in zip(certificados, prontos, strict=True) if ssl.cert_time_to_seconds(ficha["notAfter"]) > agora)


@cache
def contexto() -> ssl.SSLContext:
    """Conferencia completa do certificado, sem as copias vencidas que o Windows guarda.
    Com a copia vencida do ISRG Root X2, o Python recusava site certo, e a amostra nunca abria."""
    base = ssl.create_default_context()
    return ssl.create_default_context(cadata=_validos(base.get_ca_certs(), base.get_ca_certs(binary_form=True), time.time()) or None)


class NaoEnviado(OSError):
    """A conexão falhou antes de qualquer envio do pedido."""


@dataclass
class Resposta:
    status: int
    cabecalhos: dict
    corpo: bytes

    def __post_init__(self):
        self.cabecalhos = {nome.lower(): valor for nome, valor in self.cabecalhos.items()}

    def json(self) -> dict:
        try:
            valor = json.loads(self.corpo.decode("utf-8"))
        except (UnicodeError, ValueError, RecursionError):
            raise ErroApp("resposta_ruim") from None
        if not isinstance(valor, dict):
            raise ErroApp("resposta_ruim") from None
        return valor


def _endereco(url, meu_worker):
    try:
        if not isinstance(url, str) or any(ord(c) <= 32 or ord(c) == 127 for c in url):
            raise ValueError
        partes = urlsplit(url)
        host = partes.hostname
        worker = isinstance(meu_worker, str) and meu_worker.endswith(".workers.dev") and len(meu_worker) > len(".workers.dev")
        if (partes.scheme != "https" or partes.username is not None or partes.password is not None
                or partes.port not in (None, 443) or not host
                or (host not in _HOSTS and not FOTO_GOOGLE.fullmatch(host) and not (worker and host == meu_worker))):
            raise ValueError
    except (ValueError, UnicodeError):
        raise ErroApp("endereco_proibido") from None
    caminho = partes.path or "/"
    if partes.query:
        caminho += "?" + partes.query
    return host, caminho


class _Conexao(http.client.HTTPSConnection):
    def __init__(self, host, *, prazo, **opcoes):
        opcoes["timeout"] = min(10, prazo)
        super().__init__(host, **opcoes)
        self.prazo = prazo
        self.socket_leitura = None
        self.fim = None

    def connect(self):
        try:
            super().connect()
        except (OSError, http.client.HTTPException):
            raise NaoEnviado() from None
        self.socket_leitura = self.sock
        self.fim = time.monotonic() + self.prazo
        self.sock.settimeout(self.prazo)

    def limitar_leitura(self):
        restante = self.fim - time.monotonic()
        if restante <= 0:
            raise TimeoutError
        self.socket_leitura.settimeout(restante)


class _HTTPS(urllib.request.HTTPSHandler):
    def __init__(self, prazo):
        super().__init__(context=contexto())
        self.prazo = prazo
        self.conexao = None

    def _criar_conexao(self, host, **opcoes):
        self.conexao = _Conexao(host, prazo=self.prazo, **opcoes)
        return self.conexao

    def https_open(self, pedido):
        return self.do_open(self._criar_conexao, pedido, context=self._context)


class _SemRedirecionamento(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def transporte_padrao(metodo, host, caminho_com_query, cabecalhos, corpo, prazo, limite):
    https = _HTTPS(prazo)
    abridor = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), https, _SemRedirecionamento(),
    )
    # O host foi conferido por pedir; o opener não usa proxy nem segue outro endereço.
    pedido = urllib.request.Request(  # noqa: S310
        "https://" + host + caminho_com_query, data=corpo, headers={"User-Agent": _QUEM, **cabecalhos}, method=metodo,
    )
    try:
        resposta = abridor.open(pedido, timeout=min(10, prazo))
    except urllib.error.HTTPError as erro:
        resposta = erro
    except urllib.error.URLError as erro:
        if isinstance(erro.reason, (OSError, http.client.HTTPException)):
            raise erro.reason from None
        raise OSError() from None
    with resposta:
        partes, tamanho = [], 0
        while tamanho < limite + 1:
            if https.conexao.socket_leitura.fileno() == -1:       # com Content-Length, o Python fecha a conexao no ultimo byte
                break
            https.conexao.limitar_leitura()
            trecho = resposta.read1(min(65_536, limite + 1 - tamanho))
            if time.monotonic() >= https.conexao.fim:
                raise TimeoutError
            if not trecho:
                break
            partes.append(trecho)
            tamanho += len(trecho)
        esperado = resposta.headers.get("Content-Length", "")
        if esperado.isdecimal() and tamanho < min(int(esperado), limite + 1):
            raise http.client.IncompleteRead(b"")
        return resposta.status, dict(resposta.headers.items()), b"".join(partes)


def tem_internet() -> bool:
    try:
        socket.getaddrinfo("www.google.com", 443)
    except OSError:
        return False
    return True


def pedir(metodo, url, *, cabecalhos=None, corpo=None, prazo=30, limite=2_000_000,
          gasta=False, repetir=3, meu_worker="", transporte=None, dormir=time.sleep) -> Resposta:
    transporte = transporte if transporte is not None else transporte_padrao
    metodo = metodo.upper()
    cabecalhos = dict(cabecalhos or {})
    if isinstance(corpo, dict):
        corpo = json.dumps(corpo, ensure_ascii=False, allow_nan=False).encode("utf-8")
        cabecalhos = {k: v for k, v in cabecalhos.items() if k.lower() != "content-type"}
        cabecalhos["Content-Type"] = "application/json"
    tentativas = saltos = 0
    while True:
        host, caminho = _endereco(url, meu_worker)
        espera = _ESPERAS[min(tentativas, len(_ESPERAS) - 1)]
        try:
            resposta = Resposta(*transporte(metodo, host, caminho, cabecalhos, corpo, prazo, limite))
        except (OSError, http.client.HTTPException) as erro:
            if gasta and not isinstance(erro, NaoEnviado):
                raise ErroApp("gasto_incerto") from None
            codigo = "sem_internet"
        else:
            if len(resposta.corpo) > limite:
                raise ErroApp("resposta_grande") from None
            if resposta.status in _REDIRECIONAMENTOS:
                destino = resposta.cabecalhos.get("location")
                if metodo not in {"GET", "PROPFIND"} or saltos >= 5 or not destino:
                    raise ErroApp("resposta_ruim") from None
                try:
                    novo = urljoin(url, destino)
                except ValueError:
                    raise ErroApp("endereco_proibido") from None
                proximo_host, _ = _endereco(novo, meu_worker)
                if proximo_host != host:
                    # Credenciais de um serviço não acompanham o salto para outro.
                    cabecalhos = {}
                url = novo
                saltos += 1
                continue
            if resposta.status == 429:
                codigo = "cota"
                atraso = resposta.cabecalhos.get("retry-after")
                if atraso is not None:
                    try:
                        espera = float(atraso)
                    except (TypeError, ValueError):
                        raise ErroApp("cota") from None
                    if not 0 <= espera <= 60:
                        raise ErroApp("cota") from None
            elif resposta.status in {401, 403}:
                raise ErroApp("chave_recusada") from None
            elif 400 <= resposta.status < 500:
                raise ErroApp("pedido_recusado") from None
            elif 500 <= resposta.status < 600:
                if gasta:
                    raise ErroApp("gasto_incerto") from None
                codigo = "servico_fora"
            elif 200 <= resposta.status < 300:
                return resposta
            else:
                raise ErroApp("resposta_ruim") from None
        if tentativas >= repetir:
            raise ErroApp(codigo) from None
        dormir(espera)
        tentativas += 1
