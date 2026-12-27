"""Retira contatos da entrada e confere afirmações que a IA não pode inventar."""
import re

from radar2.dados.textos import normal

_EMAIL = r"(?<![\w.+-])[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}(?!\w)"
_URL = r"(?:https?://|www\.)[^\s<>\"']+|(?<![\w@])(?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,24}(?:/[^\s<>\"']*)?"
_PERFIL = r"(?<!\w)@[\w.]+"
_TELEFONE = r"(?<!\w)(?:\+?55[ .-]*)?(?:\(?\d{2}\)?[ .-]*)?\d{4,5}[ .-]*\d{4}(?!\w)"
_DOCUMENTO = r"(?<!\d)(?:\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}|\d{3}\.?\d{3}\.?\d{3}-?\d{2})(?!\d)"
_CEP = r"(?<!\d)\d{5}-?\d{3}(?!\d)"
_ENDERECO = (
    r"\b(?:rua\b|r\.|avenida\b|av\.|travessa\b|praça\b|praca\b|rodovia\b|alameda\b|estrada\b)"
    r"\s+[^\d\n;!?]{1,120}?\s*,?\s*(?:(?:n[ºo°.]|número|numero)\s*)?\d+[a-zA-Z]?\b"
)
_ENTRADA = tuple(re.compile(p, re.IGNORECASE) for p in (_EMAIL, _URL, _PERFIL, _ENDERECO, _DOCUMENTO, _CEP, _TELEFONE))
_SAIDA = tuple(re.compile(p, re.IGNORECASE) for p in (
    r"r\$\s*(?:\d+(?:[.,]\d+)*)?",
    r"\b\d+(?:[.,]\d+)*\s+reais\b",
    r"\d+(?:[.,]\d+)?\s*%|%",
    r"\bdesde\s+(?:19|20)\d{2}\b",
    r"\b(?:\d+\s+)?anos\s+de\s+(?:experiencia|mercado|tradicao)\b",
    r"\bha\s+\d+\s+anos\b",
    r"\b(?:o melhor|a melhor|os melhores|as melhores)\b",
    r"\b(?:n[oº°.]|numero)\s*1\b",
    r'"[^"\n]+"|“[^”\n]+”|‘[^’\n]+’|\x27[^\x27\n]+\x27',
    _TELEFONE, _EMAIL, _PERFIL, _URL,
))
_ASPAS = 8


def entrada(texto: str) -> str:
    for padrao in _ENTRADA:
        texto = padrao.sub(" ", texto)
    return " ".join(texto.split())


def saida(texto: str, *, permitido: str = "") -> bool:
    texto, permitido = normal(texto), normal(permitido)
    for indice, padrao in enumerate(_SAIDA):
        for achado in padrao.finditer(texto):
            trecho = achado.group()
            if indice == _ASPAS and len(trecho[1:-1].split()) < 3:
                continue
            if trecho not in permitido:
                return False
    return True
