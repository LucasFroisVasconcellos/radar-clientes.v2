"""Inicio (V8): cada numero abre a lista que o forma (INI1); vazio mostra os 3 passos (INI2)."""
import pytest

from radar2.empresas import inicio
from tests.apoio import N, banco, empresa, inserir

DEZ, NOV = "2026-12-10T12:00:00Z", "2026-11-10T12:00:00Z"


@pytest.fixture
def con(tmp_path):
    c = banco(tmp_path)
    yield c
    c.close()


def test_INI2_vazio_mostra_3_passos(con):
    r = inicio.resumo(con, N)
    assert r["vazio"] is True and len(r["passos"]) == 3 and all(p["texto"] and p["tela"] for p in r["passos"])


def test_INI1_numero_bate_com_a_lista(con):
    a = empresa(con, abordado_em=DEZ, respondeu_em=DEZ, etapa="convertido", fechado_em=DEZ, valor_venda_centavos=25000)
    empresa(con, abordado_em=DEZ, telefone_e164=None)
    empresa(con, abordado_em=NOV, telefone_e164=None)
    empresa(con, abordado_em="2027-01-01T01:00:00Z", telefone_e164=None)       # 31/12, 22h em Brasilia: ainda e dezembro
    empresa(con, abordado_em=DEZ, excluido_em=N, telefone_e164=None)
    s = inserir(con, "sites", empresa_id=a, nome="s", modelo="simples", provedor_imagem="cloudflare", criado_em=DEZ, atualizado_em=DEZ)
    base = dict(empresa_id=a, nome_cliente="X", descricao="Site", criado_em=DEZ)
    inserir(con, "cobrancas", **base, valor_centavos=12500, vencimento="2026-12-10", txid="A", situacao="paga", paga_em="2026-12-10")
    inserir(con, "cobrancas", **base, valor_centavos=12500, vencimento="2026-12-20", txid="B")
    inserir(con, "cobrancas", **base, valor_centavos=3000, vencimento="2027-01-05", txid="C")
    r = inicio.resumo(con, N)
    n = {x["id"]: x["valor"] for x in r["mes"]}
    assert n == {"contatos": 3, "respostas": 1, "sites": 1, "vendas_pagas": 12500, "a_receber": 15500, "atrasado": 12500} and s
    for ident, valor in n.items():
        lista = inicio.lista(con, ident, N)
        assert sum(x["centavos"] for x in lista) == valor if ident in ("vendas_pagas", "a_receber", "atrasado") else len(lista) == valor


def test_hoje_traz_vencidos_e_do_dia(con):
    e = empresa(con)
    for chave, inicio_em, situacao in (("a", "2026-12-20T13:00:00Z", "aberto"), ("b", "2026-12-25T20:00:00Z", "aberto"), ("c", "2026-12-26T02:00:00Z", "aberto"), ("d", "2026-12-26T13:00:00Z", "aberto"), ("e", "2026-12-25T13:00:00Z", "feito")):
        inserir(con, "compromissos", empresa_id=e, tipo="retorno", titulo=chave, inicio=inicio_em, situacao=situacao, chave_unica=chave, criado_em=N)
    assert [x["titulo"] for x in inicio.resumo(con, N)["hoje"]] == ["a", "b", "c"]
