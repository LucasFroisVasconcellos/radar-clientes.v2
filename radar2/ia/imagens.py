"""Imagens com cota reservada e confirmação de gasto de uso único."""
import base64
import binascii
import re
import secrets
import threading

from radar2 import rede
from radar2.erros import ErroApp
from radar2.ia import filtros, gemini, reserva_textos, uso

GRATIS_POR_DIA = 10_000
UNIDADES_POR_MP = 104.2
CUSTO_GEMINI = 33_600
PROPORCOES = {"capa": (1152, 896), "fundo": (1536, 864), "item": (1024, 768), "logo": (1024, 1024)}
_FINAL = "no text, no letters, no logo, no brand names, no people, no faces"
_SEM_GASTO = {"sem_internet", "chave_recusada", "pedido_recusado", "cota"}
_CONFIRME = "Confirme o valor antes de gerar a imagem."
_CRIADOR = object()


def _proporcao(uso_da_imagem):
    if not isinstance(uso_da_imagem, str) or uso_da_imagem not in PROPORCOES:
        raise ErroApp("pedido_recusado", "Escolha capa, fundo, item ou logo para a imagem.")
    return PROPORCOES[uso_da_imagem]


def descrever(ramo, uso, assunto="", cena="") -> str:
    """`cena`: a descricao que o Gemini escreveu para este lugar (`cenas.py`). Sem ela, vale a pronta do ramo."""
    _proporcao(uso)
    textos = reserva_textos.do_ramo(ramo)
    if uso == "logo":
        descricao = "simple flat symbol inspired by " + textos["imagem_item"] + ", solid plain background"
    elif cena:
        descricao = cena
    elif uso == "item":
        descricao = textos["imagem_item"]
        servico = filtros.entrada(assunto)[:60].strip()
        if servico:
            descricao += ", service: " + servico
    else:
        descricao = textos["imagem_capa"]
    return descricao + ", " + _FINAL


def previsao(uso_da_imagem) -> float:
    largura, altura = _proporcao(uso_da_imagem)
    return max(1.0, largura * altura / (1024 * 1024)) * UNIDADES_POR_MP


def restam_gratis(con, agora) -> int:
    """Quantas imagens de tamanho grande ainda cabem hoje na cota da Cloudflare. Aproximado."""
    return max(0, int((GRATIS_POR_DIA - uso.do_dia(con, "cloudflare", agora)) // previsao("fundo")))


def _formulario(descricao, uso_da_imagem):
    largura, altura = _proporcao(uso_da_imagem)
    campos = {"prompt": descricao, "width": str(largura), "height": str(altura)}
    valores = {nome: valor.encode("utf-8") for nome, valor in campos.items()}
    marca = secrets.token_hex(24)
    while any(marca.encode() in valor for valor in valores.values()):
        marca = secrets.token_hex(24)
    corpo = b"".join(
        f'--{marca}\r\nContent-Disposition: form-data; name="{nome}"\r\n\r\n'.encode() + valor + b"\r\n"
        for nome, valor in valores.items()
    ) + f"--{marca}--\r\n".encode()
    return marca, corpo


def da_cloudflare(con, descricao, uso_da_imagem, agora, *, conta, token, modelo, pedir=rede.pedir) -> bytes:
    if (not isinstance(conta, str) or not re.fullmatch(r"[a-fA-F0-9]{32}", conta)
            or not isinstance(modelo, str) or not re.fullmatch(r"@cf/[A-Za-z0-9_-]+/[A-Za-z0-9._-]+", modelo)):
        raise ErroApp("ajuste_invalido")
    unidades = previsao(uso_da_imagem)
    marca, corpo = _formulario(descricao, uso_da_imagem)
    uso.reservar(con, "cloudflare", agora, unidades=unidades, limite_dia=GRATIS_POR_DIA)
    try:
        resposta = pedir(
            "POST", f"https://api.cloudflare.com/client/v4/accounts/{conta}/ai/run/{modelo}",
            cabecalhos={"Authorization": "Bearer " + token, "Content-Type": "multipart/form-data; boundary=" + marca},
            corpo=corpo, prazo=120, gasta=True, limite=30_000_000,
        ).json()
        resultado = resposta.get("result")
        valor = resultado.get("image") if isinstance(resultado, dict) else None
        if valor is None:
            valor = resposta.get("image")
        try:
            if resposta.get("success") is False or not isinstance(valor, str) or not valor:
                raise ValueError
            return base64.b64decode(valor, validate=True)
        except (ValueError, binascii.Error):
            raise ErroApp("resposta_ruim") from None
    except ErroApp as erro:
        if erro.codigo in _SEM_GASTO:
            uso.somar(con, "cloudflare", agora, unidades=-unidades)
        if erro.codigo == "cota":
            raise ErroApp("cota", uso.COTA) from None
        raise


class Autorizacao:
    __slots__ = ("_valor", "_usada", "_trava")

    def __init__(self, valor_microdolar, *, _criador=None):
        if _criador is not _CRIADOR:
            raise ErroApp("sem_confirmacao", _CONFIRME)
        self._valor = valor_microdolar
        self._usada = False
        self._trava = threading.Lock()

    @property
    def valor_microdolar(self):
        return self._valor

    def usar(self):
        with self._trava:
            if self._usada:
                raise ErroApp("sem_confirmacao", _CONFIRME)
            self._usada = True


def autorizar(valor_microdolar):
    if type(valor_microdolar) is not int or valor_microdolar < 0:
        raise ErroApp("sem_confirmacao", _CONFIRME)
    return Autorizacao(valor_microdolar, _criador=_CRIADOR)


def do_gemini(con, descricao, uso_da_imagem, agora, *, autorizacao, teto, modelo, chave, pedir=rede.pedir) -> bytes:
    if not isinstance(autorizacao, Autorizacao) or autorizacao.valor_microdolar != CUSTO_GEMINI:
        raise ErroApp("sem_confirmacao", _CONFIRME)
    autorizacao.usar()
    _proporcao(uso_da_imagem)
    proporcao = {"fundo": "16:9", "logo": "1:1"}.get(uso_da_imagem, "4:3")
    uso.reservar(con, "gemini", agora, custo_microdolar=CUSTO_GEMINI, teto_mes=teto)
    corpo = {
        "contents": [{"role": "user", "parts": [{"text": descricao}]}],
        "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": proporcao}},
    }
    try:
        return gemini.imagem(gemini.gerar(modelo, corpo, chave=chave, pedir=pedir, gasta=True))
    except ErroApp as erro:
        if erro.codigo in _SEM_GASTO:
            uso.somar(con, "gemini", agora, custo_microdolar=-CUSTO_GEMINI)
        raise
