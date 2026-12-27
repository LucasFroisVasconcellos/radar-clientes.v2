"""Chaves cifradas pelo Windows (DPAPI). Fora do Windows recusa: nunca grava texto puro."""
import ctypes
import json
import sys

from radar2.config import pasta_dados
from radar2.erros import ErroApp

NOMES = {"serper", "gemini", "cloudflare_conta", "cloudflare_token", "cloudflare_kv", "pix", "google", "hmac"}
_ILEGIVEL = "Não consegui ler as chaves deste usuário do Windows. Digite-as de novo em Ajustes."


class _Blob(ctypes.Structure):
    _fields_ = [("tamanho", ctypes.c_uint32), ("dados", ctypes.POINTER(ctypes.c_char))]


def _dpapi(funcao: str, dados: bytes) -> bytes:
    if sys.platform != "win32":
        raise ErroApp("segredo_sem_windows", "As chaves só podem ser guardadas no Windows.")
    entrada, saida = _Blob(len(dados), ctypes.create_string_buffer(dados, len(dados))), _Blob()
    # 0x1 = CRYPTPROTECT_UI_FORBIDDEN
    if not getattr(ctypes.windll.crypt32, funcao)(ctypes.byref(entrada), None, None, None, None, 0x1, ctypes.byref(saida)):
        raise ErroApp("segredo_ilegivel", _ILEGIVEL)
    try:
        return ctypes.string_at(saida.dados, saida.tamanho)
    finally:
        livre = ctypes.windll.kernel32.LocalFree
        livre.argtypes = [ctypes.c_void_p]
        livre(ctypes.cast(saida.dados, ctypes.c_void_p))


def ler(cifra=_dpapi) -> dict[str, str]:
    arquivo = pasta_dados() / "segredos.bin"
    if not arquivo.exists():
        return {}
    try:
        return json.loads(cifra("CryptUnprotectData", arquivo.read_bytes()))
    except ValueError:
        raise ErroApp("segredo_ilegivel", _ILEGIVEL) from None


def _escrever(tudo: dict[str, str], cifra) -> None:
    destino = pasta_dados() / "segredos.bin"
    novo = destino.with_suffix(".novo")
    novo.write_bytes(cifra("CryptProtectData", json.dumps(tudo).encode()))
    novo.replace(destino)


def _ler_ou_separar(cifra) -> dict[str, str]:
    """Arquivo de outro usuario do Windows: fica guardado ao lado, nunca apagado, e as chaves sao digitadas de novo."""
    try:
        return ler(cifra)
    except ErroApp as erro:
        if erro.codigo != "segredo_ilegivel":
            raise
    arquivo, n = pasta_dados() / "segredos.bin", 1
    while (antigo := arquivo.with_name(f"segredos.ilegivel-{n}.bin")).exists():
        n += 1
    arquivo.rename(antigo)
    return {}


def gravar(nome: str | dict[str, str], valor: str | None, cifra=_dpapi) -> None:
    """Um segredo, ou varios de uma vez com `gravar({nome: valor}, None)`."""
    novos = nome if isinstance(nome, dict) else {nome: valor}
    if not novos.keys() <= NOMES:
        raise ValueError("segredo desconhecido")
    _escrever(_ler_ou_separar(cifra) | novos, cifra)


def apagar(nomes, cifra=_dpapi) -> None:
    fora = set(nomes)
    if not fora <= NOMES:
        raise ValueError("segredo desconhecido")
    tudo = ler(cifra)
    if fora & tudo.keys():
        _escrever({n: v for n, v in tudo.items() if n not in fora}, cifra)


def configurados(cifra=_dpapi) -> set[str]:
    """A tela so sabe QUAIS existem, nunca o valor."""
    return set(ler(cifra))
