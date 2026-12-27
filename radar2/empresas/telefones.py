"""Telefone brasileiro: +55DDDNUMERO e o tipo. Na duvida, recusa."""
import re

DDDS = frozenset(int(d) for d in "11 12 13 14 15 16 17 18 19 21 22 24 27 28 31 32 33 34 35 37 38 41 42 43 44 45 46 47 48 49 51 53 54 55 61 62 63 64 65 66 67 68 69 "
                 "71 73 74 75 77 79 81 82 83 84 85 86 87 88 89 91 92 93 94 95 96 97 98 99".split())


def normalizar(bruto) -> tuple[str, str] | None:
    """(numero, 'celular' ou 'fixo') ou None."""
    if not isinstance(bruto, str) or len(bruto) > 40:
        return None
    digitos = re.sub(r"[^0-9]", "", bruto)
    if digitos.startswith("55") and len(digitos) in (12, 13):
        digitos = digitos[2:]
    if digitos.startswith("0") and len(digitos) in (11, 12):
        digitos = digitos[1:]
    if len(digitos) not in (10, 11) or int(digitos[:2]) not in DDDS:
        return None
    numero = digitos[2:]
    if len(numero) == 9 and numero[0] == "9":
        return "+55" + digitos, "celular"
    if len(numero) == 8 and numero[0] in "2345":
        return "+55" + digitos, "fixo"
    return None


def mostrar(e164: str | None) -> str:
    if not e164:
        return ""
    d = e164[3:]
    return f"({d[:2]}) {d[2:-4]}-{d[-4:]}"
