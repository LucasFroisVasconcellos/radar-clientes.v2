import io

import pytest

from radar2.receita import leitura as r


def linha(**troca):
    c = [""] * 30
    c[0:6] = ["12ABC345", "01DE", "35", "1", "BAR; DO ZÉ", "02"]
    c[10], c[11], c[13], c[14], c[15], c[19], c[20], c[21], c[22] = "20261210", "5611203", "RUA", "XV", "10", "SP", "7079", "16", "90000001"
    for k, v in troca.items():
        c[int(k[1:])] = v
    return c


def test_linha_do_arquivo():
    cru = (";".join(f'"{x}"' for x in linha()) + "\r\n").encode("latin-1")
    e = r.estabelecimento(next(r.linhas(io.BytesIO(cru))), "SP", {"7079"})
    assert (e["cnpj"], e["fantasia"], e["abertura"], e["telefone"]) == ("12ABC34501DE35", "BAR; DO ZÉ", "2026-12-10", "+5516990000001")


def test_fora_do_filtro_e_quebrada():
    assert r.estabelecimento(linha(c19="RJ"), "SP", {"7079"}) is None
    assert r.estabelecimento(linha(c5="08"), "SP", {"7079"}) is None
    with pytest.raises(ValueError):
        r.estabelecimento(["x"], "SP", {"7079"})


@pytest.mark.parametrize("valor", ["", "0", "00000000", "20261340", "18000101"])
def test_data_ruim(valor):
    assert r.dia(valor) is None


@pytest.mark.parametrize("cru,limpo", [("MARIA DE EXEMPLO 52998224725", "MARIA DE EXEMPLO"), ("12.345.678 MARIA DE EXEMPLO", "MARIA DE EXEMPLO"),
                                       ("PADARIA 7 DE SETEMBRO LTDA", "PADARIA 7 DE SETEMBRO LTDA"), ("3 IRMAOS LTDA", "3 IRMAOS LTDA")])
def test_nome_sem_cpf(cru, limpo):
    assert r.nome_sem_documento(cru) == limpo
