"""Ajustes conhecidos, validados e guardados como JSON; nunca chaves de acesso."""
import json
import re
from urllib.parse import urlsplit

from radar2.dados import db
from radar2.erros import ErroApp

PADROES = {
    "tema_escuro": False,
    "movimento": "sistema",
    "menos_efeitos": False,
    "gemini_texto": "gemini-3.5-flash-lite",
    "gemini_imagem": "gemini-3.1-flash-lite-image",
    "cloudflare_imagem": "@cf/black-forest-labs/flux-2-klein-4b",
    "teto_microdolar": 0,
    "receita_endereco": "https://arquivos.receitafederal.gov.br/public.php/webdav/",
    "receita_semanal": False,
    "agenda_google": False,
    "meu_worker": "",
    "pasta_copia": "",
    "meu_nome": "",                  # assinatura no rodape dos sites (S10) e nas mensagens
    "minha_cidade": "",    # na apresentacao da mensagem
    "meu_contato": "",               # telefone ou e-mail dele no fim da proposta
    "provedor_imagem": "cloudflare",
    "pix_testado": "",               # carimbo da chave que passou no Pix de teste; chave nova, teste novo
    "serper_saldo": -1,              # -1: ainda nao perguntei ao Serper
    "serper_custo_pagina": 3,        # medido; se corrige pela resposta
}
_MODELO = re.compile(r"[a-zA-Z0-9@/._-]{3,80}")
_HOST_WORKER = re.compile(r"(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+workers\.dev")


def _chave(chave):
    if not isinstance(chave, str) or chave not in PADROES:
        raise ErroApp("ajuste_invalido") from None


def _valido(chave, valor):
    if isinstance(PADROES[chave], bool):
        return type(valor) is bool
    if chave == "serper_saldo":
        return type(valor) is int and -1 <= valor <= 1_000_000_000
    if chave == "serper_custo_pagina":
        return type(valor) is int and 1 <= valor <= 1000
    if chave == "teto_microdolar":
        return type(valor) is int and 0 <= valor <= 100_000_000
    if not isinstance(valor, str):
        return False
    if chave == "pix_testado":
        return re.fullmatch(r"([0-9a-f]{64})?", valor) is not None
    if chave == "movimento":
        return valor in {"sistema", "sim", "nao"}
    if chave == "provedor_imagem":
        return valor in {"cloudflare", "gemini"}
    if chave in {"meu_nome", "minha_cidade", "meu_contato"}:
        return len(valor) <= (80 if chave == "meu_contato" else 60) and valor.isprintable()
    if chave in {"gemini_texto", "gemini_imagem", "cloudflare_imagem"}:
        return _MODELO.fullmatch(valor) is not None and ".." not in valor
    if chave == "receita_endereco":
        try:
            endereco = urlsplit(valor)
            return (not any(ord(c) <= 32 or ord(c) == 127 for c in valor)
                    and endereco.scheme == "https" and endereco.hostname == "arquivos.receitafederal.gov.br"
                    and endereco.username is None and endereco.password is None and endereco.port in (None, 443))
        except ValueError:
            return False
    if chave == "meu_worker":
        return valor == "" or (len(valor) <= 253 and _HOST_WORKER.fullmatch(valor) is not None)
    return chave == "pasta_copia" and len(valor) <= 400


def ler(con, chave):
    _chave(chave)
    linha = con.execute("SELECT valor FROM ajustes WHERE chave=?", (chave,)).fetchone()
    if linha is not None:
        try:
            valor = json.loads(linha[0])
        except (ValueError, TypeError, RecursionError):
            return PADROES[chave]
        if _valido(chave, valor):
            return valor
    return PADROES[chave]


def escrever(con, chave, valor, agora):
    """Dentro de uma escrita ja aberta."""
    _chave(chave)
    if not _valido(chave, valor):
        raise ErroApp("ajuste_invalido") from None
    texto = json.dumps(valor, ensure_ascii=False, allow_nan=False)
    con.execute(
        "INSERT INTO ajustes(chave, valor, atualizado_em) VALUES(?,?,?) "
        "ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor, atualizado_em=excluded.atualizado_em",
        (chave, texto, agora),
    )


def gravar(con, chave, valor, agora):
    with db.escrita(con):
        escrever(con, chave, valor, agora)


def todos(con):
    return {chave: ler(con, chave) for chave in PADROES}
