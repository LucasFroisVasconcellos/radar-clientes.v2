"""Baixa a pagina de uma empresa sem alcancar o proprio PC nem a rede de casa (SSRF)."""
import http.client
import ipaddress
import socket
import time
from urllib.parse import urljoin, urlsplit

from radar2 import rede

MAX_BYTES, MAX_SALTOS, PRAZO = 1_000_000, 5, 12.0


SemEndereco = socket.gaierror


class Bloqueado(Exception):
    """Endereco proibido. Nunca vira 'fora do ar'."""


def resolver(host: str, porta: int) -> str:
    """Resolve uma vez e devolve o IP que sera usado. Se QUALQUER resposta for interna, recusa."""
    ips = {i[4][0].split("%")[0] for i in socket.getaddrinfo(host, porta, type=socket.SOCK_STREAM)}
    for texto in ips:
        ip = ipaddress.ip_address(texto)
        ip = getattr(ip, "ipv4_mapped", None) or ip
        if not ip.is_global or ip.is_multicast or ip.is_reserved:
            raise Bloqueado("endereco interno")
    return sorted(ips, key=lambda x: ":" in x)[0]


def conferir(url: str) -> tuple[str, str, int, str]:
    p = urlsplit(url)
    if p.scheme not in ("http", "https") or p.username or p.password or not p.hostname:
        raise Bloqueado("endereco nao permitido")
    porta = p.port or (443 if p.scheme == "https" else 80)
    if porta not in (80, 443):
        raise Bloqueado("porta nao permitida")
    host = p.hostname.encode("idna").decode()
    return p.scheme, host, porta, (p.path or "/") + (f"?{p.query}" if p.query else "")


def _ler(resposta, fim: float) -> bytes:
    """Prazo do pedido inteiro: servidor que solta um byte por vez nao prende o app."""
    corpo = b""
    while len(corpo) < MAX_BYTES and (pedaco := resposta.read1(65_536)):
        corpo += pedaco
        if time.monotonic() > fim:
            raise TimeoutError
    return corpo[:MAX_BYTES]


def _pedir(esquema, host, ip, porta, caminho, resta):
    fim = time.monotonic() + resta
    con = http.client.HTTPConnection(host, porta, timeout=resta)
    cru = socket.create_connection((ip, porta), timeout=resta)      # conecta no IP ja conferido
    try:
        con.sock = rede.contexto().wrap_socket(cru, server_hostname=host) if esquema == "https" else cru
        con.request("GET", caminho, headers={"User-Agent": "Mozilla/5.0 (compatible)", "Accept": "text/html", "Accept-Encoding": "identity"})
        r = con.getresponse()
        return r.status, r.getheader("Location"), r.getheader("Content-Type", ""), _ler(r, fim)
    finally:
        con.close()
        cru.close()


def baixar(url: str, pedir=_pedir, resolver=resolver) -> dict:
    fim = time.monotonic() + PRAZO
    for _ in range(MAX_SALTOS + 1):
        esquema, host, porta, caminho = conferir(url)
        resta = fim - time.monotonic()
        if resta <= 0:
            raise TimeoutError
        status, destino, tipo, corpo = pedir(esquema, host, resolver(host, porta), porta, caminho, resta)
        if status in (301, 302, 303, 307, 308) and destino:
            url = urljoin(url, destino)
            continue
        return {"url": url, "status": status, "tipo": tipo, "corpo": corpo}
    raise Bloqueado("redirecionamentos demais")
