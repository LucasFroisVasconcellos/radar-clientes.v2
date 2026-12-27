"""Conta de cores do site. SIT5: todo texto sobre cor fica com contraste de 4,5 ou mais."""
MINIMO = 4.5


def _rgb(cor: str) -> tuple[int, int, int]:
    return tuple(int(cor[i:i + 2], 16) for i in (1, 3, 5))


def misturar(a: str, b: str, parte: float) -> str:
    """`parte` de b dentro de a."""
    return "#" + "".join(f"{round(x + (y - x) * parte):02x}" for x, y in zip(_rgb(a), _rgb(b)))


def luz(cor: str) -> float:
    canais = [c / 255 for c in _rgb(cor)]
    r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in canais)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(a: str, b: str) -> float:
    x, y = sorted((luz(a), luz(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def legivel(cor: str, fundo: str, minimo: float = MINIMO) -> str:
    """A mesma cor, escurecida ou clareada so o quanto precisa para dar leitura."""
    if contraste(cor, fundo) >= minimo:
        return cor
    ponta = max("#000000", "#ffffff", key=lambda p: contraste(p, fundo))
    for passo in range(1, 20):
        if contraste(nova := misturar(cor, ponta, passo / 20), fundo) >= minimo:
            return nova
    return ponta


def quadro(fundo: str, tema: dict) -> dict:
    """Todas as cores usadas em cima de um fundo: texto, apoio, realce, botao, cartao e fio."""
    texto = max((tema["texto"], tema["fundo"], "#ffffff", "#111111"), key=lambda c: (contraste(c, fundo) >= 7, c == tema["texto"], c == tema["fundo"], contraste(c, fundo)))
    texto = legivel(texto, fundo)
    claro = luz(fundo) > 0.4
    cartao = misturar(fundo, "#ffffff", 0.75 if claro else 0.08)
    if claro and contraste(cartao, fundo) < 1.03:
        cartao = misturar(fundo, tema["principal"], 0.05)
    botao = max((tema["principal"], tema["destaque"]), key=lambda c: (contraste(c, fundo) >= 1.8, c == tema["principal"] and claro, c == tema["destaque"] and not claro, contraste(c, fundo)))
    return {"bg": fundo, "c": texto, "c2": legivel(misturar(texto, fundo, 0.28), fundo), "a": legivel(tema["destaque"] if not claro else tema["principal"], fundo),
            "b": botao, "bc": legivel(max(("#ffffff", tema["texto"], "#111111"), key=lambda c: contraste(c, botao)), botao),
            "k": cartao, "kc": legivel(texto, cartao), "kc2": legivel(misturar(texto, cartao, 0.28), cartao), "ka": legivel(tema["destaque"] if not claro else tema["principal"], cartao),
            "l": misturar(fundo, texto, 0.16)}
