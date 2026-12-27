import socket

import pytest

from radar2.empresas import busca_segura as b


def dns(monkeypatch, *ips):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", (ip, 80)) for ip in ips])


@pytest.mark.parametrize("ips", [["127.0.0.1"], ["10.0.0.5"], ["192.168.0.1"], ["169.254.169.254"], ["::1"], ["::ffff:127.0.0.1"], ["100.64.0.1"], ["0.0.0.0"], ["8.8.8.8", "127.0.0.1"]])
def test_recusa_endereco_interno(monkeypatch, ips):
    dns(monkeypatch, *ips)
    with pytest.raises(b.Bloqueado):
        b.resolver("x", 80)


def test_aceita_publico(monkeypatch):
    dns(monkeypatch, "8.8.8.8")
    assert b.resolver("x", 80) == "8.8.8.8"


@pytest.mark.parametrize("url", ["file:///c:/x", "http://a:b@x.com", "http://x.com:8770/", "ftp://x.com", "http:///x"])
def test_recusa_url(url):
    with pytest.raises(b.Bloqueado):
        b.conferir(url)


def test_redirecionamento_para_dentro(monkeypatch):
    dns(monkeypatch, "127.0.0.1")
    with pytest.raises(b.Bloqueado):
        b.baixar("http://x.com", lambda *_: (302, "http://127.0.0.1/", "", b""), lambda h, p: b.resolver(h, p) if h == "127.0.0.1" else "8.8.8.8")
