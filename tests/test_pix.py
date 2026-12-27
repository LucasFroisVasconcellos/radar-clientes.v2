import pytest

from radar2.vendas import pix

BC = "00020126580014br.gov.bcb.pix0136123e4567-e12b-12d1-a456-4266554400005204000053039865802BR5913Fulano de Tal6008BRASILIA62070503***63041D3D"


def test_COB1_vetor_do_banco_central():
    assert pix.copia_e_cola("123e4567-e12b-12d1-a456-426655440000", "Fulano de Tal", "BRASILIA", None) == BC


def test_valor_e_acentos():
    c = pix.copia_e_cola("a@b.co", "João da Silva Ção", "São Carlos", 25000, "RC1")
    assert "5406250.00" in c and "Joao da Silva Cao" in c and pix.crc16(c[:-4]) == c[-4:]


@pytest.mark.parametrize("valor", [0, -1, 1.5, True, 100_000_000])
def test_valor_invalido(valor):
    with pytest.raises(ValueError):
        pix.copia_e_cola("a@b.co", "A", "B", valor)


@pytest.mark.parametrize("tipo,entrada,saida", [("cpf", "529.982.247-25", "52998224725"), ("cnpj", "12.ABC.345/01DE-35", "12ABC34501DE35"),
                                                 ("cnpj", "11.222.333/0001-81", "11222333000181"), ("telefone", "+55 (16) 90000-0001", "+5516900000001")])
def test_chave_boa(tipo, entrada, saida):
    assert pix.normalizar_chave(tipo, entrada) == saida


@pytest.mark.parametrize("tipo,entrada", [("cpf", "52998224724"), ("cpf", "11111111111"), ("cnpj", "12ABC34501DE36"), ("telefone", "123"), ("email", "x"), ("outro", "x")])
def test_COB5_chave_ruim(tipo, entrada):
    with pytest.raises(ValueError):
        pix.normalizar_chave(tipo, entrada)


def ler_qr(m):
    """Leitor pequeno, escrito pela norma (modo byte): le a mascara do desenho, desfaz e junta os blocos."""
    from qrcode import base, util
    n, versao = len(m), (len(m) - 17) // 4
    fixo = [[False] * n for _ in range(n)]
    def marca(l0, l1, c0, c1):
        for linha in range(max(l0, 0), min(l1, n)):
            for coluna in range(max(c0, 0), min(c1, n)):
                fixo[linha][coluna] = True
    marca(0, 9, 0, 9); marca(0, 9, n - 8, n); marca(n - 8, n, 0, 9); marca(6, 7, 0, n); marca(0, n, 6, 7)      # noqa: E702
    alinha = util.pattern_position(versao)
    for a in alinha:
        for b in alinha:
            if not ((a < 9 and b < 9) or (a < 9 and b > n - 10) or (a > n - 10 and b < 9)):
                marca(a - 2, a + 3, b - 2, b + 3)
    if versao >= 7:
        marca(0, 6, n - 11, n - 8); marca(n - 11, n - 8, 0, 6)      # noqa: E702
    formato = sum(m[8][c] << (4 - i) for i, c in enumerate(range(5))) ^ 0b10101
    nivel, mascara = formato >> 3, formato & 7
    tampa, bits, coluna, sobe = util.mask_func(mascara), [], n - 1, True
    while coluna > 0:
        coluna -= coluna == 6
        for linha in (range(n - 1, -1, -1) if sobe else range(n)):
            bits += [m[linha][c] ^ tampa(linha, c) for c in (coluna, coluna - 1) if not fixo[linha][c]]
        coluna, sobe = coluna - 2, not sobe
    palavras = [int("".join("01"[b] for b in bits[i:i + 8]), 2) for i in range(0, len(bits) - 7, 8)]
    tamanhos = [b.data_count for b in base.rs_blocks(versao, nivel)]
    blocos, fila = [[] for _ in tamanhos], iter(palavras)
    for i in range(max(tamanhos)):
        for bloco, t in zip(blocos, tamanhos, strict=True):
            if i < t:
                bloco.append(next(fila))
    corrente = "".join(f"{p:08b}" for b in blocos for p in b)
    conta = 8 if versao < 10 else 16
    assert corrente[:4] == "0100"
    quantos = int(corrente[4:4 + conta], 2)
    return bytes(int(corrente[4 + conta + i * 8:12 + conta + i * 8], 2) for i in range(quantos)).decode("ascii")


@pytest.mark.parametrize("centavos,nome", [(None, "A"), (1, "Fulano de Tal"), (99_999_999, "Nome Bem Comprido de Teste")])
def test_COB1_o_qr_lido_de_volta_da_o_mesmo_texto(centavos, nome):
    from radar2.vendas import qr
    texto = pix.copia_e_cola("123e4567-e12b-12d1-a456-426655440000", nome, "BRASILIA", centavos, "R0123456789ABCDEF01231")
    assert ler_qr(qr.matriz(texto)) == texto
    assert qr.png(texto).startswith(b"\x89PNG")
