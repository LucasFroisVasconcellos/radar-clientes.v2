import pytest

from radar2 import registro, segredos
from radar2.empresas.pontuacao import pontuar


def test_NOT1_NOT2_nota_quente_e_morna():
    assert pontuar("sem_site", "celular", 168, 4.8)["total"] == 99
    r = pontuar("sem_site", "fixo", 5, 4.6)
    assert (r["total"], r["faixa"]) == (70, "morno")
    assert pontuar("com_problemas", "nenhum", 0, None, frozenset({"ssl", "celular", "contato"}))["partes"]["site"] == 30


@pytest.mark.parametrize("texto", ["ligar (16) 90000-0001", "a.b@exemplo.com", "CPF 529.982.247-25", "12.ABC.345/01DE-35", "Bearer abc123", "token=abc123"])
def test_registro_mascara(texto):
    limpo = registro.mascarar(texto)
    assert "[" in limpo and not any(p in limpo for p in ("90000", "exemplo", "529", "ABC", "abc123"))


def test_segredos_ida_e_volta(isolado):
    troca = lambda _f, d: bytes(b ^ 0x5A for b in d)  # noqa: E731
    segredos.gravar("serper", "valor-inventado", troca)
    assert segredos.ler(troca) == {"serper": "valor-inventado"} and segredos.configurados(troca) == {"serper"}
    assert b"valor-inventado" not in (isolado / "dados" / "segredos.bin").read_bytes()
    with pytest.raises(ValueError):
        segredos.gravar("qualquer", "x", troca)
