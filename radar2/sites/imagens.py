"""Imagens dos sites: conferidas, reduzidas, sem localizacao e guardadas uma vez so, pelo sha256 (ataque A5)."""
import hashlib
import io
import os
import warnings
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from radar2.config import pasta_dados
from radar2.dados import db
from radar2.erros import ErroApp
from radar2.sites.documento import SHA

LADO, PIXELS, MAX_ARQUIVO = 1600, 40_000_000, 30_000_000
DE_IA = ("cloudflare", "gemini")
ORIGENS = {"cloudflare": "Imagem ilustrativa", "gemini": "Imagem ilustrativa", "arquivo": "Do seu computador", "foto_empresa": "Foto da empresa", "modelo": "Do modelo"}


def _pasta() -> Path:
    pasta = pasta_dados() / "imagens"
    pasta.mkdir(exist_ok=True)
    return pasta


def caminho(sha: str) -> Path:
    if not SHA.fullmatch(sha):
        raise ErroApp("imagem_invalida", "Essa imagem não existe.")
    return _pasta() / f"{sha}.webp"


def ler(sha: str) -> bytes | None:
    try:
        return caminho(sha).read_bytes()
    except (OSError, ErroApp):
        return None


def converter(dados: bytes, lado: int = LADO, qualidade: int = 82) -> tuple[bytes, int, int]:
    """Qualquer imagem comum vira WebP nosso. SVG, arquivo falso e bomba de pixels sao recusados."""
    ruim = ErroApp("imagem_invalida", "Não consegui usar esse arquivo. Escolha uma foto JPG, PNG ou WebP.")
    if not dados or len(dados) > MAX_ARQUIVO:
        raise ErroApp("imagem_grande", "A imagem é grande demais. Use uma de até 30 MB.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            foto = Image.open(io.BytesIO(dados), formats=("JPEG", "PNG", "WEBP"))
        if foto.width * foto.height > PIXELS:
            raise ErroApp("imagem_grande", "A imagem tem pixels demais. Use uma de até 40 megapixels.")
        foto = ImageOps.exif_transpose(foto)
        foto = foto.convert("RGBA" if foto.mode in ("RGBA", "LA", "P", "PA") else "RGB")
        if foto.mode == "RGBA" and foto.getextrema()[3][0] == 255:
            foto = foto.convert("RGB")
        foto.thumbnail((lado, lado), Image.Resampling.LANCZOS)
        limpa = Image.new(foto.mode, foto.size)      # so os pixels passam: EXIF, GPS e perfil ficam para tras
        limpa.paste(foto)
        saida = io.BytesIO()
        limpa.save(saida, "WEBP", quality=qualidade, method=4)
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise ruim from None
    return saida.getvalue(), foto.width, foto.height


def guardar(con, dados: bytes, origem: str, agora: str) -> str:
    webp, largura, altura = converter(dados)
    sha = hashlib.sha256(webp).hexdigest()
    alvo = caminho(sha)
    if not alvo.exists():
        meio = alvo.with_suffix(".parte")
        try:
            meio.write_bytes(webp)
            os.replace(meio, alvo)
        except OSError:
            raise ErroApp("sem_espaco", "Não consegui guardar a imagem. Veja se o disco está cheio e tente de novo.") from None
    with db.escrita(con):
        con.execute("INSERT OR IGNORE INTO imagens(sha256,formato,largura,altura,bytes,origem,criado_em) VALUES(?,'webp',?,?,?,?,?)", (sha, largura, altura, len(webp), origem, agora))
    return sha


def do_arquivo(con, arquivo: Path, origem: str, agora: str) -> str:
    try:
        if arquivo.stat().st_size > MAX_ARQUIVO:
            raise ErroApp("imagem_grande", "A imagem é grande demais. Use uma de até 30 MB.")
        dados = arquivo.read_bytes()
    except OSError:
        raise ErroApp("imagem_invalida", "Não consegui ler esse arquivo.") from None
    return guardar(con, dados, origem, agora)


def miniatura(foto: bytes, pasta: Path, site_id: int, versao: int) -> None:
    """O comeco da foto do site, pequeno, ao lado da versao. Sai junto com as fotos quando a empresa e apagada."""
    with Image.open(io.BytesIO(foto), formats=("PNG",)) as inteira:
        if inteira.width * inteira.height > PIXELS:
            return
        pequena = ImageOps.fit(inteira.convert("RGB"), (192, 144), method=Image.Resampling.LANCZOS, centering=(0.5, 0.0))
    destino = pasta / f"site-{site_id}-v{versao}.jpg"
    novo = destino.with_suffix(".parte")
    pequena.save(novo, "JPEG", quality=80)
    os.replace(novo, destino)


def miniaturas(site_id: int) -> dict[int, Path]:
    return {int(a.stem.rpartition("-v")[2]): a for a in (pasta_dados() / "fotos").glob(f"site-{site_id}-v*.jpg")}


def origem(con, sha: str) -> str:
    r = con.execute("SELECT origem FROM imagens WHERE sha256=?", (sha,)).fetchone()
    return r[0] if r else ""
