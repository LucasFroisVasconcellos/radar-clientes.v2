"""Gravação e leitura do KV pela porta de rede do app."""
import json
import re
import secrets
from typing import NamedTuple
from urllib.parse import quote

from radar2 import rede
from radar2.erros import ErroApp

_IDENTIFICADOR = re.compile(r"[0-9a-fA-F]{32}")
_MENSAGEM_PERMISSAO = (
    "A Cloudflare recusou o token. Ele precisa da permissão Workers KV Storage: Edit. "
    "Troque em Ajustes, aba Chaves."
)


class Acesso(NamedTuple):
    conta: str
    token: str
    kv: str


def _endereco(acesso: Acesso, chave: str) -> str:
    if not all(isinstance(v, str) and _IDENTIFICADOR.fullmatch(v) for v in (acesso.conta, acesso.kv)):
        raise ErroApp("ajuste_invalido")
    return (
        f"https://api.cloudflare.com/client/v4/accounts/{acesso.conta}"
        f"/storage/kv/namespaces/{acesso.kv}/values/{quote(chave, safe='')}"
    )


def _pedir(metodo, url, acesso, pedir, **opcoes):
    cabecalhos = {"Authorization": f"Bearer {acesso.token}", **opcoes.pop("cabecalhos", {})}
    try:
        return pedir(metodo, url, cabecalhos=cabecalhos, **opcoes)
    except ErroApp as erro:
        if erro.codigo == "chave_recusada":
            raise ErroApp("chave_recusada", _MENSAGEM_PERMISSAO) from None
        raise


def gravar(acesso, chave, conteudo: bytes, *, expira: int, metadata=None, pedir=rede.pedir):
    url = _endereco(acesso, chave) + f"?expiration={expira}"
    marca = secrets.token_hex(24)
    corpo = (
        f'--{marca}\r\nContent-Disposition: form-data; name="value"; filename="value"\r\n'
        'Content-Type: application/octet-stream\r\n\r\n'
    ).encode() + conteudo + (
        f'\r\n--{marca}\r\nContent-Disposition: form-data; name="metadata"\r\n'
        'Content-Type: application/json\r\n\r\n'
    ).encode() + json.dumps(metadata, ensure_ascii=False, allow_nan=False).encode("utf-8") + f"\r\n--{marca}--\r\n".encode()
    resposta = _pedir(
        "PUT", url, acesso, pedir, corpo=corpo, prazo=120,
        cabecalhos={"Content-Type": f"multipart/form-data; boundary={marca}"},
    )
    if resposta.json().get("success") is not True:
        raise ErroApp("resposta_ruim")


def apagar(acesso, chave, *, pedir=rede.pedir):
    try:
        _pedir("DELETE", _endereco(acesso, chave), acesso, pedir)
    except ErroApp as erro:
        if erro.codigo != "pedido_recusado" or ler(acesso, chave, pedir=pedir) is not None:
            raise


def ler(acesso, chave, *, pedir=rede.pedir) -> str | None:
    try:
        resposta = _pedir("GET", _endereco(acesso, chave), acesso, pedir)
    except ErroApp as erro:
        if erro.codigo == "pedido_recusado":
            return None
        raise
    try:
        return resposta.corpo.decode("utf-8")
    except UnicodeError:
        raise ErroApp("resposta_ruim") from None
