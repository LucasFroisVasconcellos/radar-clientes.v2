"""Texto de fora: limpar para guardar e normalizar para comparar."""
import re
import unicodedata
from difflib import SequenceMatcher

_SOBRA = re.compile(r"\b(?:ltda|eireli|epp|mei|me|s a|sa)\b")


def limpar(valor, limite: int) -> str:
    """Uma linha, sem controle nem marca invisivel de direcao. O que nao e texto vira vazio."""
    if not isinstance(valor, str):
        return ""
    texto = unicodedata.normalize("NFC", valor.encode("utf-8", "ignore").decode())
    texto = "".join(" " if unicodedata.category(c) in ("Cc", "Zl", "Zp", "Zs") else c for c in texto if unicodedata.category(c) not in ("Cf", "Co", "Cn"))
    return re.sub(r" +", " ", texto).strip()[:limite].strip()


def normal(valor: str | None) -> str:
    """Sem acento, em minusculas e com um espaco so. Serve so para comparar."""
    if not valor:
        return ""
    if not valor.isascii():
        valor = "".join(c for c in unicodedata.normalize("NFKD", valor) if not unicodedata.combining(c))
    return " ".join(valor.casefold().split())


def parecido(a: str | None, b: str | None) -> float:
    """0 a 1, entre dois nomes de empresa, sem contar LTDA, ME e parecidos."""
    x, y = (" ".join(_SOBRA.sub(" ", " ".join(re.findall(r"[a-z0-9]+", normal(n)))).split()) for n in (a, b))
    return SequenceMatcher(None, x, y).ratio() if x and y else 0.0
