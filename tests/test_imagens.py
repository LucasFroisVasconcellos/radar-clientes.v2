"""Imagem que entra: conferida, reduzida e sem localizacao (ataque A5)."""
import io
import struct
import zlib

import pytest
from PIL import Image

from radar2.erros import ErroApp
from radar2.sites import imagens
from tests.apoio import N, banco


def arquivo(formato="JPEG", tamanho=(3000, 2000), modo="RGB", **k):
    saida = io.BytesIO()
    Image.effect_noise(tamanho, 40).convert(modo).save(saida, formato, **k)
    return saida.getvalue()


def bomba():
    def parte(tipo, dados):
        return struct.pack(">I", len(dados)) + tipo + dados + struct.pack(">I", zlib.crc32(tipo + dados))
    return b"\x89PNG\r\n\x1a\n" + parte(b"IHDR", struct.pack(">IIBBBBB", 60000, 60000, 8, 2, 0, 0, 0)) + parte(b"IDAT", zlib.compress(b"\0" * 1000)) + parte(b"IEND", b"")


def test_reduz_e_tira_a_localizacao(tmp_path):
    exif = Image.Exif()
    exif[0x010F] = "CameraInventada"
    exif[0x0112] = 6
    exif.get_ifd(0x8825)[1] = "S"
    exif.get_ifd(0x8825)[2] = (21.0, 10.0, 5.0)
    dados = arquivo(exif=exif)
    assert Image.open(io.BytesIO(dados)).getexif().get_ifd(0x8825)
    con = banco(tmp_path)
    sha = imagens.guardar(con, dados, "foto_empresa", N)
    saiu = imagens.ler(sha)
    foto = Image.open(io.BytesIO(saiu))
    assert foto.format == "WEBP" and foto.size == (1067, 1600) and not foto.getexif() and b"CameraInventada" not in saiu and b"EXIF" not in saiu
    assert imagens.guardar(con, dados, "arquivo", N) == sha and con.execute("SELECT count(*), max(origem) FROM imagens").fetchone()[:] == (1, "foto_empresa")
    assert not list(imagens.caminho(sha).parent.glob("*.parte"))
    con.close()


@pytest.mark.parametrize("dados", [b"", b"MZ\x90" + b"\0" * 500, b"<svg xmlns='http://www.w3.org/2000/svg'><script>x</script></svg>", b"\xff\xd8\xff\xe0" + b"lixo" * 50, b"GIF89a" + b"\0" * 50, bomba(), arquivo()[:9000]])
def test_arquivo_falso_e_bomba_sao_recusados(dados, tmp_path):
    con = banco(tmp_path)
    with pytest.raises(ErroApp):
        imagens.guardar(con, dados, "arquivo", N)
    assert con.execute("SELECT count(*) FROM imagens").fetchone()[0] == 0
    con.close()


def test_transparencia_fica(tmp_path):
    saida = io.BytesIO()
    Image.new("RGBA", (50, 50), (10, 20, 30, 0)).save(saida, "PNG")
    assert Image.open(io.BytesIO(imagens.converter(saida.getvalue())[0])).mode == "RGBA"


@pytest.mark.parametrize("sha", ["../../dados", "A" * 64, "a" * 63, ""])
def test_caminho_so_com_sha(sha):
    assert imagens.ler(sha) is None
