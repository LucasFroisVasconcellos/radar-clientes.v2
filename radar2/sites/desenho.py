"""Desenho proprio de cada site, em SVG, quando nao ha foto: um mosaico sorteado pelo numero do site, com os objetos do ramo."""
import random

from radar2.sites.cores import contraste, misturar


def _listras(c, r):
    return "".join(f'<path d="M{x} 100L{x + 50} 0h18L{x + 18} 100z" fill="{c[1]}"/>' for x in (-60, -24, 12, 48, 84))


def _quarto(c, r):
    x, y = r.choice(((0, 0), (100, 0), (0, 100), (100, 100)))
    return f'<circle cx="{x}" cy="{y}" r="100" fill="{c[1]}"/><circle cx="{x}" cy="{y}" r="52" fill="{c[2]}"/>'


def _meia(c, r):
    return f'<path d="M0 {r.choice((50, 100))}a50 50 0 0 1 100 0z" fill="{c[1]}"/>'


def _bola(c, r):
    return f'<circle cx="50" cy="50" r="34" fill="{c[1]}"/>'


def _pontos(c, r):
    return "".join(f'<circle cx="{x}" cy="{y}" r="6" fill="{c[1]}"/>' for x in (20, 50, 80) for y in (20, 50, 80))


def _ondas(c, r):
    return "".join(f'<path d="M0 {y}q25-22 50 0t50 0" fill="none" stroke="{c[1]}" stroke-width="7"/>' for y in (22, 44, 66, 88))


def _xadrez(c, r):
    return "".join(f'<path d="M{x * 25} {y * 25}h25v25h-25z" fill="{c[1]}"/>' for x in range(4) for y in range(4) if (x + y) % 2)


def _arcos(c, r):
    return "".join(f'<path d="M{50 - a} 100V{62}a{a} {a} 0 0 1 {2 * a} 0v38z" fill="{cor}"/>' for a, cor in ((42, c[1]), (28, c[0]), (15, c[2])))


def _tesoura(c, r):
    return (f'<g fill="none" stroke="{c[1]}" stroke-width="8" stroke-linecap="round"><circle cx="30" cy="76" r="12"/><circle cx="70" cy="76" r="12"/><path d="M37 66 68 16M63 66 32 16"/></g>'
            f'<circle cx="50" cy="46" r="4" fill="{c[0]}"/>')


def _pente(c, r):
    return f'<path d="M14 26h72a6 6 0 0 1 6 6v10H8V32a6 6 0 0 1 6-6z" fill="{c[1]}"/>' + "".join(f'<path d="M{x} 42h5v34h-5z" fill="{c[1]}"/>' for x in range(10, 90, 10))


def _bigode(c, r):
    return f'<path d="M50 46c-8-12-26-12-31 2-3 8-9 9-15 5 3 18 34 22 46 6 12 16 43 12 46-6-6 4-12 3-15-5-5-14-23-14-31-2z" fill="{c[1]}"/>'


def _flor(c, r):
    return "".join(f'<ellipse cx="50" cy="26" rx="13" ry="22" transform="rotate({a} 50 50)" fill="{c[1]}"/>' for a in range(0, 360, 60)) + f'<circle cx="50" cy="50" r="11" fill="{c[2]}"/>'


def _espelho(c, r):
    return f'<path d="M45 60h10v32H45z" fill="{c[1]}"/><circle cx="50" cy="40" r="30" fill="{c[1]}"/><circle cx="50" cy="40" r="21" fill="{c[2]}"/>'


def _pata(c, r):
    dedos = ((23, 44, -24), (40, 26, -8), (60, 26, 8), (77, 44, 24))
    return "".join(f'<ellipse cx="{x}" cy="{y}" rx="9" ry="13" transform="rotate({a} {x} {y})" fill="{c[1]}"/>' for x, y, a in dedos) + f'<path d="M50 48c14 0 27 16 25 28-2 11-14 9-25 9s-23 2-25-9c-2-12 11-28 25-28z" fill="{c[1]}"/>'


def _osso(c, r):
    return f'<g transform="rotate(-32 50 50)" fill="{c[1]}"><path d="M26 42h48v16H26z"/><circle cx="24" cy="39" r="11"/><circle cx="24" cy="61" r="11"/><circle cx="76" cy="39" r="11"/><circle cx="76" cy="61" r="11"/></g>'


def _lanche(c, r):
    return (f'<path d="M16 46a34 26 0 0 1 68 0z" fill="{c[1]}"/><path d="M12 50h76l-8 9-9-5-10 5-11-5-11 5-10-5-9 5z" fill="{c[2]}"/><path d="M15 62h70v7H15z" fill="{c[1]}"/>'
            f'<path d="M16 73h68v4a9 9 0 0 1-9 9H25a9 9 0 0 1-9-9z" fill="{c[1]}"/>')


def _copo(c, r):
    return f'<path d="M26 32h48l-6 56H32z" fill="{c[1]}"/><path d="M22 24h56v9H22z" fill="{c[2]}"/><path d="M52 24 60 4h12v6h-8l-5 14z" fill="{c[1]}"/>'


def _sol(c, r):
    return "".join(f'<path d="M50 50 44 0h12z" transform="rotate({a} 50 50)" fill="{c[1]}"/>' for a in range(0, 360, 30))


GERAIS = (_quarto, _meia, _bola, _pontos, _listras)
OBJETOS = {"barbearia": (_tesoura, _pente, _bigode, _listras), "salao": (_arcos, _flor, _espelho, _ondas), "petshop": (_pata, _osso, _pata, _bola), "lanchonete": (_lanche, _copo, _xadrez, _sol),
           "geral": (_quarto, _arcos, _ondas, _sol)}


def pares(cores: dict) -> list[tuple]:
    """Fundo, figura e detalhe de cada quadradinho, sempre com diferenca visivel."""
    p, d, f, t = (cores[c] for c in ("principal", "destaque", "fundo", "texto"))
    claro, meio = misturar(f, p, 0.14), misturar(p, t, 0.35)
    todos = [(p, d, f), (d, p, f), (claro, p, d), (t, d, f), (meio, claro, d), (f, p, d), (claro, d, p)]
    return [c for c in todos if contraste(c[0], c[1]) >= 1.35] or [("#1a1a1a", "#f2f2f2", "#8a8a8a")]


def mosaico(numero: int, visual: str, cores: dict, colunas: int = 4, linhas: int = 4) -> str:
    sorte, objetos, tons = random.Random(f"{numero}/{visual}"), OBJETOS.get(visual, OBJETOS["geral"]), pares(cores)  # noqa: S311  sorteio do desenho, nao e segredo
    partes, antes = [], None
    for y in range(linhas):
        for x in range(colunas):
            tom = sorte.choice([t for t in tons if t is not antes] or tons)
            antes = tom
            figura = sorte.choice(objetos if (x + y) % 2 == numero % 2 else GERAIS)
            partes.append(f'<svg x="{x * 100}" y="{y * 100}" width="100" height="100" viewBox="0 0 100 100"><path d="M0 0h100v100H0z" fill="{tom[0]}"/>{figura(tom, sorte)}</svg>')
    return f'<svg class="mosaico" viewBox="0 0 {colunas * 100} {linhas * 100}" preserveAspectRatio="xMidYMid slice" aria-hidden="true">{"".join(partes)}</svg>'


def peca(numero: int, visual: str, cores: dict) -> str:
    """Um quadradinho so, para o item sem foto."""
    sorte, tons, objetos = random.Random(f"{numero}/{visual}/peca"), pares(cores), OBJETOS.get(visual, OBJETOS["geral"])  # noqa: S311  sorteio do desenho, nao e segredo
    tom = tons[numero % len(tons)]
    return f'<svg class="mosaico" viewBox="0 0 100 100" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><path d="M0 0h100v100H0z" fill="{tom[0]}"/>{objetos[numero % len(objetos)](tom, sorte)}</svg>'
