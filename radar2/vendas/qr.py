"""QR Code do Pix, feito aqui e so na memoria: leva a chave dele."""
import io

import qrcode


def matriz(texto: str) -> list[list[bool]]:
    q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=0)
    q.add_data(texto, optimize=0)
    q.make(fit=True)
    return q.get_matrix()


def png(texto: str, ponto: int = 10) -> bytes:
    """Preto no branco nos dois temas, com a margem de 4 pontos que os leitores pedem."""
    q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=4, box_size=ponto)
    q.add_data(texto, optimize=0)
    q.make(fit=True)
    saida = io.BytesIO()
    q.make_image(fill_color="black", back_color="white").save(saida, "PNG")
    return saida.getvalue()
