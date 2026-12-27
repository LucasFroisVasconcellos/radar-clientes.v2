"""Provas que so valem no Windows de verdade. Tudo com dado inventado."""
import os
import struct
import subprocess
import sys

import pytest

from radar2 import segredos
from radar2.config import pasta_dados
from radar2.erros import ErroApp

pytestmark = [pytest.mark.pc, pytest.mark.skipif(sys.platform != "win32", reason="so no Windows")]
INVENTADA = "chave-inventada-para-teste"


def test_prova3_chave_volta_em_outro_processo():
    segredos.gravar("serper", INVENTADA)
    codigo = "import sys; from radar2 import segredos; sys.exit(0 if segredos.ler() == {'serper': sys.argv[1]} else 1)"
    assert subprocess.run([sys.executable, "-c", codigo, INVENTADA], env=dict(os.environ), timeout=30, check=False).returncode == 0
    assert segredos.configurados() == {"serper"}


def test_prova3_arquivo_cifrado_e_preso_ao_usuario():
    segredos.gravar("serper", INVENTADA)
    bruto = (pasta_dados() / "segredos.bin").read_bytes()
    assert INVENTADA.encode() not in bruto and b"serper" not in bruto and INVENTADA.encode("utf-16-le") not in bruto
    # Cabecalho do DPAPI: versao 4, provedor 16, versao da chave 4, chave 16, opcoes 4. O bit 0x4 abriria para qualquer usuario do PC.
    assert not struct.unpack_from("<I", bruto, 40)[0] & 0x4


def test_prova3_arquivo_estragado_avisa():
    segredos.gravar("serper", INVENTADA)
    arquivo = pasta_dados() / "segredos.bin"
    bruto = bytearray(arquivo.read_bytes())
    bruto[-10] ^= 0xFF
    arquivo.write_bytes(bruto)
    with pytest.raises(ErroApp, match="Digite-as de novo"):
        segredos.ler()
