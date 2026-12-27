"""rede.py: unica porta para os servicos. Transporte de mentira; nada sai para a internet."""
import json

import pytest

from radar2 import rede
from radar2.erros import ErroApp

BOM = "https://google.serper.dev/maps"


class Falso:
    """Cada resposta e uma tupla (status, cabecalhos, corpo) ou uma excecao."""
    def __init__(self, *respostas):
        self.respostas, self.pedidos, self.sonos = list(respostas), [], []

    def __call__(self, metodo, host, caminho, cabecalhos, corpo, prazo, limite):
        self.pedidos.append((metodo, host, caminho, cabecalhos, corpo, prazo))
        r = self.respostas.pop(0)
        if isinstance(r, BaseException):
            raise r
        return r

    def pedir(self, url=BOM, metodo="GET", **k):
        return rede.pedir(metodo, url, transporte=self, dormir=self.sonos.append, **k)


def codigo(falso, *a, **k):
    with pytest.raises(ErroApp) as e:
        falso.pedir(*a, **k)
    assert "segredo-inventado" not in str(e.value)
    return e.value.codigo


OK = (200, {"content-type": "application/json"}, b'{"a": 1}')


@pytest.mark.parametrize("url", ["http://google.serper.dev/maps", "https://google.serper.dev.malvado.com/", "https://malvado.com/", "https://x@google.serper.dev/", "https://google.serper.dev:8443/",
                                 "https://127.0.0.1/", "https://publica.cnpj.ws/", "https://qualquer.workers.dev/a/x", "file:///c:/x"])
def test_so_https_e_so_a_lista(url):
    f = Falso(OK)
    assert codigo(f, url) == "endereco_proibido" and f.pedidos == []


@pytest.mark.parametrize("host", ["google.serper.dev", "generativelanguage.googleapis.com", "api.cloudflare.com", "www.googleapis.com", "oauth2.googleapis.com", "arquivos.receitafederal.gov.br",
                                  "servicodados.ibge.gov.br", "api.cnpja.com"])
def test_lista_da_arquitetura(host):
    assert Falso(OK).pedir(f"https://{host}/x?y=1").json() == {"a": 1}


def test_worker_so_o_dele():
    assert Falso(OK).pedir("https://amostra-de-site.fulano.workers.dev/a/x", meu_worker="amostra-de-site.fulano.workers.dev").status == 200
    assert codigo(Falso(OK), "https://outro.workers.dev/", meu_worker="amostra-de-site.fulano.workers.dev") == "endereco_proibido"
    assert codigo(Falso(OK), "https://malvado.com/", meu_worker="malvado.com") == "endereco_proibido"


def test_redirecionamento():
    fora = Falso((302, {"location": "https://malvado.com/"}, b""), OK)
    assert codigo(fora, cabecalhos={"X-API-KEY": "segredo-inventado"}) == "endereco_proibido" and len(fora.pedidos) == 1
    dentro = Falso((302, {"location": "/outra"}, b""), OK)
    assert dentro.pedir().status == 200 and dentro.pedidos[1][2] == "/outra"
    volta = Falso(*[(302, {"location": "/x"}, b"")] * 9)
    assert codigo(volta) == "resposta_ruim" and len(volta.pedidos) <= 6


def test_corpo_json_e_prazos():
    f = Falso(OK)
    f.pedir(metodo="POST", corpo={"q": "padaria"}, prazo=120)
    metodo, host, caminho, cab, corpo, prazo = f.pedidos[0]
    assert (metodo, host, caminho, prazo) == ("POST", "google.serper.dev", "/maps", 120) and json.loads(corpo) == {"q": "padaria"} and cab["Content-Type"] == "application/json"
    f = Falso(OK)
    f.pedir()
    assert f.pedidos[0][5] == 30


def test_429_espera_o_que_o_servico_pede():
    f = Falso((429, {"retry-after": "5"}, b""), OK)
    assert f.pedir().status == 200 and f.sonos == [5]
    f = Falso((429, {"retry-after": "3600"}, b""))
    assert codigo(f) == "cota" and f.sonos == []


def test_5xx_e_queda_tentam_3_vezes():
    f = Falso((503, {}, b""), TimeoutError(), (500, {}, b""), (502, {}, b""))
    assert codigo(f) == "servico_fora" and f.sonos == [1, 4, 10]
    f = Falso(*[ConnectionResetError()] * 4)
    assert codigo(f) == "sem_internet"
    f = Falso((503, {}, b""), (503, {}, b""))
    assert codigo(f, repetir=1) == "servico_fora" and len(f.pedidos) == 2


@pytest.mark.parametrize("status, esperado", [(400, "pedido_recusado"), (404, "pedido_recusado"), (401, "chave_recusada"), (403, "chave_recusada")])
def test_4xx_nao_repete(status, esperado):
    f = Falso((status, {}, b"segredo-inventado"))
    assert codigo(f) == esperado and f.sonos == []


def test_o_que_gasta_nao_repete_depois_de_enviado():
    f = Falso(TimeoutError(), OK)
    assert codigo(f, metodo="POST", corpo={}, gasta=True) == "gasto_incerto" and len(f.pedidos) == 1
    f = Falso((500, {}, b""), OK)
    assert codigo(f, metodo="POST", corpo={}, gasta=True) == "gasto_incerto" and len(f.pedidos) == 1
    f = Falso(rede.NaoEnviado(), OK)
    assert f.pedir(metodo="POST", corpo={}, gasta=True).status == 200 and f.sonos == [1]


def test_resposta_grande_ou_fora_do_formato():
    assert codigo(Falso((200, {}, b"x" * 11)), limite=10) == "resposta_grande"
    for ruim in (b"{", b"[1]", b"\xff"):
        with pytest.raises(ErroApp) as e:
            Falso((200, {}, ruim)).pedir().json()
        assert e.value.codigo == "resposta_ruim"


def test_transporte_de_verdade_separa_antes_e_depois_do_envio(monkeypatch):
    """Sem conexao = NaoEnviado. Os limites de 10 s para conectar e de tamanho valem no transporte real."""
    import http.client
    vistos = {}

    def recusa(self):
        vistos["conectar"] = self.timeout
        raise ConnectionRefusedError
    monkeypatch.setattr(http.client.HTTPSConnection, "connect", recusa)
    with pytest.raises(rede.NaoEnviado):
        rede.transporte_padrao("GET", "google.serper.dev", "/", {}, None, 30, 100)
    assert vistos["conectar"] == 10


@pytest.mark.parametrize("jeito, esperado", [("tamanho", b"x" * 200_000), ("pedacos", b"x" * 200_000), ("vazio", b""), ("erro", b"nao"), ("cortado", None), ("grande", b"x" * 300_001)])
def test_transporte_de_verdade_le_a_resposta_ate_o_fim(monkeypatch, jeito, esperado):
    """Servidor local de verdade. Com Content-Length, o Python fecha a conexao no ultimo byte: antes isso virava 'sem internet'."""
    import http.client
    import socket
    import threading
    casa = socket.socket()
    casa.bind(("127.0.0.1", 0))
    casa.listen(1)
    corpo = b"x" * 200_000
    manda = {"tamanho": b"200 OK\r\nContent-Length: 200000\r\n\r\n" + corpo, "vazio": b"200 OK\r\nContent-Length: 0\r\n\r\n", "erro": b"404 Not Found\r\nContent-Length: 3\r\n\r\nnao",
             "pedacos": b"200 OK\r\nTransfer-Encoding: chunked\r\n\r\n30D40\r\n" + corpo + b"\r\n0\r\n\r\n", "cortado": b"200 OK\r\nContent-Length: 200000\r\n\r\n" + corpo[:900],
             "grande": b"200 OK\r\nContent-Length: 900000\r\n\r\n" + corpo * 3}[jeito]

    def servir():
        c, _ = casa.accept()
        with c:
            while b"\r\n\r\n" not in c.recv(65_536):
                pass
            try:
                c.sendall(b"HTTP/1.1 " + manda)
            except OSError:
                pass
    fio = threading.Thread(target=servir, daemon=True)
    fio.start()

    def ligar(self):
        self.sock = socket.socket()
        self.sock.connect(casa.getsockname())
    monkeypatch.setattr(http.client.HTTPSConnection, "connect", ligar)
    try:
        if esperado is None:
            with pytest.raises((OSError, http.client.HTTPException)):
                rede.transporte_padrao("GET", "google.serper.dev", "/", {}, None, 10, 300_000)
        else:
            status, _cab, veio = rede.transporte_padrao("GET", "google.serper.dev", "/", {}, None, 10, 300_000)
            assert veio == esperado and status == (404 if jeito == "erro" else 200)
    finally:
        casa.close()
        fio.join(5)


def test_B9_foto_so_dos_enderecos_do_google():
    assert Falso(OK).pedir("https://lh3.googleusercontent.com/p/abc=w1600").status == 200
    for url in ("https://lh3.googleusercontent.com.malvado.com/a", "https://xlh3.googleusercontent.com/a", "https://drive.googleusercontent.com/a"):
        assert codigo(Falso(OK), url) == "endereco_proibido"


def test_certificado_vencido_do_windows_fica_de_fora_e_a_conferencia_continua():
    """O Windows guarda copias vencidas, e o Python se prendia nelas: a amostra nunca abria."""
    import ssl
    import time
    fichas = [{"notAfter": "Sep 15 16:00:00 2025 GMT"}, {"notAfter": "Sep 15 16:00:00 2035 GMT"}]
    assert rede._validos(fichas, [b"velho", b"bom"], ssl.cert_time_to_seconds("Dec 26 00:00:00 2026 GMT")) == b"bom"
    c = rede.contexto()
    assert c.verify_mode == ssl.CERT_REQUIRED and c.check_hostname, "a seguranca nao pode afrouxar"
    assert c.get_ca_certs() and all(ssl.cert_time_to_seconds(x["notAfter"]) > time.time() for x in c.get_ca_certs())
    assert rede._HTTPS(10)._context is c, "todo pedido do app passa por aqui"


def test_o_app_se_apresenta_com_o_proprio_nome(monkeypatch):
    """Com o nome padrao do Python, a Cloudflare responde 403 na pagina da amostra."""
    vistos = []

    def recusa(self, pedido, **_):
        vistos.append(dict(pedido.header_items()))
        raise OSError
    monkeypatch.setattr(rede._HTTPS, "https_open", recusa)
    with pytest.raises(OSError):
        rede.transporte_padrao("GET", "google.serper.dev", "/", {"X-Teste": "1"}, None, 5, 100)
    assert vistos[0]["User-agent"] == "RadarDoCliente/2.0" and vistos[0]["X-teste"] == "1"
