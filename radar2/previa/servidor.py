"""Pagina local do site em edicao, mostrada na tela do editor. So em 127.0.0.1, com endereco sorteado a cada edicao."""
import json
import re
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from radar2.config import ID_ELEMENTO, recurso

CSP = ("default-src 'none'; script-src 'self'; connect-src 'self'; style-src 'unsafe-inline'; img-src 'self' data:; font-src 'self'; "
       "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
_IMAGEM = re.compile(r"img/([0-9a-f]{64})\.webp")
_FONTE = re.compile(r"fontes/([a-z]{3,20})\.woff2")


class Previa:
    """`ao_clicar(id)` e chamado fora da thread da tela: quem usa precisa repassar por sinal do Qt."""
    def __init__(self, renderizar, ao_clicar=lambda _id: None, imagem=lambda _sha: None, amostra=None):
        self.renderizar, self.ao_clicar, self.imagem, self.amostra = renderizar, ao_clicar, imagem, amostra or (lambda: renderizar(""))
        self.codigo, self.versao = secrets.token_urlsafe(16), 1
        self.mudou = threading.Condition()
        self.aberta = True
        previa = self

        class Pedido(_Pedido):
            dona = previa
        self.servidor = ThreadingHTTPServer(("127.0.0.1", 0), Pedido)
        self.servidor.daemon_threads = True
        self.porta = self.servidor.server_address[1]
        threading.Thread(target=self.servidor.serve_forever, name="previa", daemon=True).start()

    @property
    def endereco(self) -> str:
        return f"http://127.0.0.1:{self.porta}/{self.codigo}/"

    def atualizar(self) -> None:
        with self.mudou:
            self.versao += 1
            self.mudou.notify_all()

    def fechar(self) -> None:
        with self.mudou:
            self.aberta = False
            self.mudou.notify_all()
        self.servidor.shutdown()
        self.servidor.server_close()


class _Pedido(BaseHTTPRequestHandler):
    dona: Previa
    server_version, sys_version, timeout = "radar", "", 40

    def log_message(self, *_):
        return

    def _responder(self, codigo: int, tipo: str = "text/plain", corpo: bytes = b"") -> None:
        self.send_response(codigo)
        for nome, valor in (("Content-Type", tipo), ("Content-Length", str(len(corpo))), ("Content-Security-Policy", CSP), ("Cache-Control", "no-store"),
                            ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"), ("Cross-Origin-Resource-Policy", "same-origin")):
            self.send_header(nome, valor)
        try:
            self.end_headers()
            self.wfile.write(corpo)
        except ConnectionError:      # a pagina recarregou enquanto esperava
            self.close_connection = True

    def _rota(self) -> str | None:
        """None = recusar. Confere Host (contra DNS trocado), origem do pedido e codigo sorteado."""
        partes = urlsplit(self.path).path.split("/", 2)
        host_certo = self.headers.get("Host") == f"127.0.0.1:{self.dona.porta}"
        origem = self.headers.get("Sec-Fetch-Site", "none")
        if not host_certo or origem not in ("none", "same-origin") or len(partes) != 3 or not secrets.compare_digest(partes[1].encode(), self.dona.codigo.encode()):
            return None
        return partes[2]

    def do_GET(self):
        rota = self._rota()
        if rota is None:
            return self._responder(403)
        if rota == "":
            script = f'<script src="previa.js" data-versao="{self.dona.versao}"></script>'
            return self._responder(200, "text/html; charset=utf-8", self.dona.renderizar(script).encode())
        if rota == "previa.js":
            return self._responder(200, "text/javascript; charset=utf-8", recurso("previa", "previa.js").read_bytes())
        if rota == "animar.js":
            return self._responder(200, "text/javascript; charset=utf-8", recurso("sites", "animar.js").read_bytes())
        if (achada := _FONTE.fullmatch(rota)) and (arquivo := recurso("sites", "fontes", achada[1] + ".woff2")).is_file():
            return self._responder(200, "font/woff2", arquivo.read_bytes())
        if rota == "pronto":     # aberto no navegador dele: o site como o cliente ve, sem o nosso script
            return self._responder(200, "text/html; charset=utf-8", self.dona.renderizar("").encode())
        if rota == "amostra":    # so para a imagem do link: sem foto da empresa que o dono nao autorizou
            return self._responder(200, "text/html; charset=utf-8", self.dona.amostra().encode())
        if rota == "versao":
            tenho = urlsplit(self.path).query.removeprefix("tenho=")
            with self.dona.mudou:
                self.dona.mudou.wait_for(lambda: str(self.dona.versao) != tenho or not self.dona.aberta, timeout=25)
                return self._responder(200 if self.dona.aberta else 410, corpo=str(self.dona.versao).encode())
        if achado := _IMAGEM.fullmatch(rota):
            dados = self.dona.imagem(achado[1])
            return self._responder(200, "image/webp", dados) if dados else self._responder(404)
        return self._responder(404)

    def do_POST(self):
        rota, tamanho = self._rota(), self.headers.get("Content-Length", "")
        if rota is None or self.headers.get("Origin") != f"http://127.0.0.1:{self.dona.porta}":
            return self._responder(403)
        if self.headers.get("Content-Type") != "application/json" or not tamanho.isdigit() or int(tamanho) > 200:
            return self._responder(400)
        try:
            dados = json.loads(self.rfile.read(int(tamanho)))
        except ValueError:
            return self._responder(400)
        if rota == "clique" and isinstance(dados, dict) and set(dados) == {"id"} and isinstance(dados["id"], str) and ID_ELEMENTO.fullmatch(dados["id"]):
            self.dona.ao_clicar(dados["id"])
        else:
            return self._responder(400)
        return self._responder(204)
