"""Contrato do Gemini, sem buscar credenciais nem expor a resposta em erros."""
import base64
import binascii
import re

from radar2 import rede
from radar2.erros import ErroApp


def gerar(modelo, corpo, *, chave, pedir=rede.pedir, gasta=False) -> dict:
    if not isinstance(modelo, str) or not re.fullmatch(r"[A-Za-z0-9._-]+", modelo):
        raise ErroApp("ajuste_invalido")
    resposta = pedir(
        "POST", f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent",
        cabecalhos={"x-goog-api-key": chave}, corpo=corpo,
        prazo=120 if gasta else 30, gasta=gasta, limite=30_000_000,
    ).json()
    try:
        if resposta.get("promptFeedback", {}).get("blockReason"):
            raise ValueError
        candidato = resposta["candidates"][0]
        if candidato.get("finishReason", "STOP") != "STOP":
            raise ValueError
        conteudo = candidato["content"]
        _partes(conteudo)
        return conteudo
    except (KeyError, IndexError, TypeError, AttributeError, ValueError):
        raise ErroApp("resposta_ruim") from None


def _partes(conteudo):
    if not isinstance(conteudo, dict):
        raise ErroApp("resposta_ruim")
    partes = conteudo.get("parts")
    if not isinstance(partes, list) or not partes or not all(isinstance(p, dict) for p in partes):
        raise ErroApp("resposta_ruim")
    return partes


def texto(conteudo) -> str:
    partes = _partes(conteudo)
    textos = [p["text"] for p in partes if "text" in p]
    if not textos or not all(isinstance(t, str) for t in textos):
        raise ErroApp("resposta_ruim")
    return "".join(textos)


def imagem(conteudo) -> bytes:
    for parte in _partes(conteudo):
        dados = parte.get("inlineData", parte.get("inline_data"))
        if dados is None:
            continue
        try:
            valor = dados["data"]
            if not isinstance(valor, str) or not valor:
                raise ValueError
            return base64.b64decode(valor, validate=True)
        except (KeyError, TypeError, ValueError, binascii.Error):
            raise ErroApp("resposta_ruim") from None
    raise ErroApp("resposta_ruim")
