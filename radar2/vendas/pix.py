"""BR Code estatico do Pix. Conferido com o exemplo do Manual do Banco Central (CRC 1D3D)."""
import re
import unicodedata

_TXID = re.compile(r"[A-Za-z0-9]{1,25}")


def crc16(dados: str) -> str:
    crc = 0xFFFF
    for byte in dados.encode("ascii"):
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return f"{crc:04X}"


def _campo(ident: str, valor: str) -> str:
    if not 1 <= len(valor) <= 99:
        raise ValueError(f"campo {ident} com tamanho invalido")
    return f"{ident}{len(valor):02d}{valor}"


def _ascii(texto: str, limite: int) -> str:
    limpo = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    limpo = re.sub(r"[^A-Za-z0-9 .\-]", "", limpo)
    limpo = re.sub(r"\s+", " ", limpo).strip()[:limite].strip()
    if not limpo:
        raise ValueError("nome ou cidade vazio")
    return limpo


def _dv(numeros: str, pesos) -> int:
    resto = sum((ord(c) - 48) * p for c, p in zip(numeros, pesos)) % 11
    return 0 if resto < 2 else 11 - resto


def cpf_valido(cpf: str) -> bool:
    if not re.fullmatch(r"\d{11}", cpf) or len(set(cpf)) == 1:
        return False
    d1 = _dv(cpf[:9], range(10, 1, -1))
    return cpf[9:] == f"{d1}{_dv(cpf[:9] + str(d1), range(11, 1, -1))}"


def cnpj_valido(cnpj: str) -> bool:
    """Aceita CNPJ com letras: valor de cada caractere = codigo ASCII menos 48."""
    if not re.fullmatch(r"[0-9A-Z]{12}\d{2}", cnpj) or len(set(cnpj)) == 1:
        return False
    d1 = _dv(cnpj[:12], [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    return cnpj[12:] == f"{d1}{_dv(cnpj[:12] + str(d1), [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])}"


def normalizar_chave(tipo: str, chave: str) -> str:
    chave = chave.strip()
    if tipo == "cpf":
        chave = re.sub(r"[.\-\s]", "", chave)
        valida = cpf_valido(chave)
    elif tipo == "cnpj":
        chave = re.sub(r"[./\-\s]", "", chave).upper()
        valida = cnpj_valido(chave)
    elif tipo == "telefone":
        chave = "+" + re.sub(r"\D", "", chave)
        valida = bool(re.fullmatch(r"\+55[1-9]\d(9\d{8}|[2-5]\d{7})", chave))
    elif tipo == "email":
        chave = chave.lower()
        valida = len(chave) <= 77 and bool(re.fullmatch(r"[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}", chave))
    elif tipo == "aleatoria":
        chave = chave.lower()
        valida = bool(re.fullmatch(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", chave))
    else:
        valida = False
    if not valida:
        raise ValueError("chave Pix invalida")
    return chave


def copia_e_cola(chave: str, nome: str, cidade: str, centavos: int | None, txid: str = "***") -> str:
    """`chave` ja normalizada por normalizar_chave()."""
    if txid != "***" and not _TXID.fullmatch(txid):
        raise ValueError("txid invalido")
    if centavos is not None and (isinstance(centavos, bool) or not isinstance(centavos, int) or not 0 < centavos <= 99_999_999):
        raise ValueError("valor invalido")
    corpo = _campo("00", "01") + _campo("26", _campo("00", "br.gov.bcb.pix") + _campo("01", chave))
    corpo += _campo("52", "0000") + _campo("53", "986")
    if centavos is not None:
        corpo += _campo("54", f"{centavos // 100}.{centavos % 100:02d}")
    corpo += _campo("58", "BR") + _campo("59", _ascii(nome, 25)) + _campo("60", _ascii(cidade, 15))
    corpo += _campo("62", _campo("05", txid)) + "6304"
    return corpo + crc16(corpo)
