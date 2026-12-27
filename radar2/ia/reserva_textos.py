"""Textos prontos por ramo: o app inteiro funciona sem IA (I6)."""
import json
from functools import lru_cache

from radar2.config import recurso
from radar2.dados.textos import normal


@lru_cache(maxsize=1)
def todos() -> dict[str, dict]:
    return {a.stem: json.loads(a.read_text(encoding="utf-8")) for a in sorted(recurso("ia", "reserva").glob("*.json"))}


def do_ramo(ramo: str) -> dict:
    """A primeira palavra do ramo pesa mais: 'Clinica veterinaria' e pet; 'Auto eletrica' e oficina."""
    nome, melhor = normal(ramo), None
    for ident, r in todos().items():
        for chave in r["chaves"]:
            lugar = nome.find(chave)
            if lugar == 0 or (lugar > 0 and nome[lugar - 1] == " "):
                peso = (len(chave), -lugar)
                if melhor is None or peso > melhor[0]:
                    melhor = (peso, ident)
    return todos()[melhor[1] if melhor else "geral"]


def comum(ramo: str, servico: str) -> bool:
    """Servico conhecido do ramo? O que nao for, a IA nao poe no site sozinha."""
    r, alvo = do_ramo(ramo), normal(servico)
    return bool(alvo) and (any(c and c in alvo for c in r["comuns"]) or any(normal(s[0]) == alvo for s in r["servicos"]))
