"""Dinheiro: guardado em centavos inteiros, escrito em portugues."""
import re


def escrever(centavos: int) -> str:
    inteiro, resto = divmod(abs(centavos), 100)
    return f"{'-' if centavos < 0 else ''}R$ " + f"{inteiro:,}".replace(",", ".") + f",{resto:02d}"


def ler(texto: str) -> int | None:
    """'1.250,00', '1250', 'R$ 250,5' -> centavos. Duvida vira None."""
    if not isinstance(texto, str):
        return None
    limpo = re.sub(r"^R\$\s*", "", texto.strip())
    achado = re.fullmatch(r"(\d{1,3}(?:\.\d{3})+|\d{1,7})(?:,(\d{1,2}))?", limpo)
    if not achado:
        return None
    return int(achado[1].replace(".", "")) * 100 + int((achado[2] or "0").ljust(2, "0"))
