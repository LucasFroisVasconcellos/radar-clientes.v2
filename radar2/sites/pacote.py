"""Amostra autocontida, sem rastreamento nem fotos sem autorização."""
import base64
import hashlib
import io
import warnings
from copy import deepcopy
from html import escape
from typing import NamedTuple

from PIL import Image, ImageOps, UnidentifiedImageError

from radar2.config import recurso
from radar2.erros import ErroApp
from radar2.sites import documento, imagens, render


class Pacote(NamedTuple):
    html: bytes
    script: str
    reduziu: bool


def tirar_imagens(doc: dict, tirar: set[str], trocas: dict | None = None) -> int:
    """`trocas`: a imagem que entra em cada lugar. Sem ela, fica o fundo do tema."""
    quantidade, trocas = 0, trocas or {}
    for secao in doc["secoes"]:
        for no in (secao, *secao["itens"]):
            if no.get("imagem") in tirar:
                no["imagem"] = trocas.get(no["id"])
                quantidade += 1
        if secao["fundo"]["tipo"] == "imagem" and secao["fundo"]["valor"] in tirar:
            nova = trocas.get("fundo:" + secao["id"])
            secao["fundo"] = {"tipo": "imagem", "valor": nova} if nova else {"tipo": "cor", "valor": "suave"}
            quantidade += 1
    return quantidade


def _da_ia(con, site_id: int, doc: dict, tirar: set[str]) -> dict:
    """A imagem de IA mais nova que ja esteve em cada lugar que vai perder a foto."""
    def lugares(d):
        for s in d["secoes"]:
            yield from ((no["id"], no["imagem"]) for no in (s, *s["itens"]) if no.get("imagem"))
            if s["fundo"]["tipo"] == "imagem":
                yield "fundo:" + s["id"], s["fundo"]["valor"]
    faltam, achadas = {lugar for lugar, sha in lugares(doc) if sha in tirar}, {}
    for r in con.execute("SELECT conteudo FROM site_versoes WHERE site_id=? ORDER BY numero DESC", (site_id,)):
        if not faltam:
            break
        try:
            antiga = documento.abrir(r[0])
        except ErroApp:
            continue
        for lugar, sha in lugares(antiga):
            if lugar in faltam and imagens.origem(con, sha) in imagens.DE_IA:
                achadas[lugar] = sha
                faltam.discard(lugar)
    return achadas


def sem_fotos(con, doc, autorizadas: bool, site_id: int = 0) -> tuple[dict, int]:
    copia = deepcopy(documento.conferir(doc))
    tirar = set()
    for sha in documento.imagens(copia):
        origem = imagens.origem(con, sha)
        if not origem or (origem == "foto_empresa" and not autorizadas):
            tirar.add(sha)
    quantidade = tirar_imagens(copia, tirar, _da_ia(con, site_id, copia, tirar) if site_id and tirar else None)
    return documento.conferir(copia), quantidade


def _data(tipo: str, dados: bytes) -> str:
    return f"data:{tipo};base64," + base64.b64encode(dados).decode("ascii")


def montar(doc, *, endereco="", com_previa=False, assinatura="", limite=8_000_000) -> Pacote:
    copia = deepcopy(documento.conferir(doc))
    copia["extras"].update(pixel="", ga4="")
    originais = {sha: imagens.ler(sha) for sha in documento.imagens(copia)}
    tirar_imagens(copia, {sha for sha, dados in originais.items() if dados is None})
    originais = {sha: dados for sha, dados in originais.items() if dados is not None}
    documento.conferir(copia)
    fontes = {
        nome: _data("font/woff2", recurso("sites", "fontes", f"{nome}.woff2").read_bytes())
        for nome in {copia["tema"]["fonte_titulo"], copia["tema"]["fonte_texto"]}
    }
    script = recurso("sites", "animar.js").read_text(encoding="utf-8")
    soma = base64.b64encode(hashlib.sha256(script.encode("utf-8")).digest()).decode("ascii")
    cabeca = (
        f'<meta property="og:title" content="{escape(copia["seo"]["titulo"], quote=True)}">'
        f'<meta property="og:description" content="{escape(copia["seo"]["descricao"], quote=True)}">'
    )
    if com_previa:
        cabeca += (
            f'<meta property="og:image" content="{escape(endereco + "/previa.jpg", quote=True)}">'
            '<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
        )
    for ajuste in (None, (1200, 72), (900, 62), (640, 50)):
        fotos = {
            sha: _data("image/webp", imagens.converter(dados, *ajuste)[0] if ajuste else dados)
            for sha, dados in originais.items()
        }
        html = render.renderizar(
            copia, True, assinatura=assinatura, imagem=fotos.__getitem__, fonte=fontes.__getitem__,
            script=f"<script>{script}</script>", cabeca=cabeca,
        ).encode("utf-8")
        if len(html) <= limite:
            return Pacote(html, soma, ajuste is not None)
    raise ErroApp("amostra_grande", "O site ficou grande demais para a amostra. Tire algumas imagens.")


def previa(dados: bytes) -> bytes:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(dados), formats=("PNG", "JPEG")) as foto:
                if foto.width * foto.height > imagens.PIXELS:
                    raise ErroApp("imagem_grande", "A imagem tem pixels demais. Use uma de até 40 megapixels.")
                recorte = ImageOps.fit(
                    ImageOps.exif_transpose(foto).convert("RGB"), (1200, 630),
                    method=Image.Resampling.LANCZOS, centering=(0.5, 0.0),
                )
        limpa = Image.new("RGB", (1200, 630))
        limpa.paste(recorte)
        for qualidade in range(85, 39, -5):
            saida = io.BytesIO()
            limpa.save(saida, "JPEG", quality=qualidade, optimize=True)
            if saida.tell() <= 300_000:
                return saida.getvalue()
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise ErroApp("imagem_invalida", "Não consegui usar essa prévia. Escolha uma foto PNG ou JPG.") from None
    raise ErroApp("imagem_grande", "A prévia ficou grande demais. Escolha outra foto.")
