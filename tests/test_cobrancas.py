"""Cobrancas, mensalidade, recibos, indicacoes e metas. Tudo com dados inventados."""
import re

import pytest

from radar2.dados import datas
from radar2.erros import ErroApp
from radar2.vendas import cobrancas, indicacoes, metas
from tests.apoio import N, banco, empresa

HOJE = datas.dia(N).isoformat()
PEDIDO = "0123456789abcdef0123456789abcdef"


@pytest.fixture
def con(tmp_path):
    c = banco(tmp_path)
    yield c
    c.close()


def dia(n):
    return datas.dia(datas.mais_dias(N, n)).isoformat()


def cria(con, total=25001, pagamento="vista", pedido=PEDIDO, **k):
    datas_ = [dia(0)] if pagamento == "vista" else [dia(0), dia(5)]
    return cobrancas.criar(con, N, **{"pedido": pedido, "total": total, "pagamento": pagamento, "vencimentos": datas_, "descricao": "Site Completo", "nome_cliente": "Cliente Inventado", **k})


def erro(codigo, funcao, *a, **k):
    with pytest.raises(ErroApp) as e:
        funcao(*a, **k)
    assert codigo is None or e.value.codigo == codigo
    assert not re.search(r"[!—]", e.value.mensagem)


def test_COB2_metades_somam_e_dois_cliques_criam_uma_vez(con):
    ids = cria(con, pagamento="metade")
    assert cria(con, pagamento="metade") == ids and con.execute("SELECT count(*) FROM cobrancas").fetchone()[0] == 2
    um, dois = (cobrancas.ler(con, i, N) for i in ids)
    assert (um["valor_centavos"], dois["valor_centavos"]) == (12501, 12500) and um["descricao"].endswith(", entrada") and dois["descricao"].endswith(", entrega")
    assert um["txid"] == "R0123456789ABCDEF01231" and dois["txid"][-1] == "2"


def test_criar_recusa_o_que_esta_errado(con):
    for errado in ({"pedido": "x"}, {"total": 0}, {"total": True}, {"vencimentos": [dia(-1)]}, {"vencimentos": []}, {"vencimentos": ["28/12"]}, {"descricao": " "}, {"nome_cliente": ""}, {"pagamento": "fiado"}):
        erro(None, cria, con, **errado)
    erro(None, cria, con, pagamento="metade", vencimentos=[dia(5), dia(0)])
    erro("nao_achei", cria, con, empresa_id=99)
    assert con.execute("SELECT count(*) FROM cobrancas").fetchone()[0] == 0


def test_COB3_pagar_duas_vezes_gera_um_recibo_e_desmarcar_nao_repete_o_numero(con):
    a, b = cria(con, pagamento="metade")
    assert cobrancas.pagar(con, a, HOJE, N) == 1 == cobrancas.pagar(con, a, HOJE, N)
    erro(None, cobrancas.pagar, con, b, dia(1), N)
    erro(None, cobrancas.desmarcar, con, a, "x", N)
    cobrancas.desmarcar(con, a, "Marquei a errada", N)
    c = cobrancas.ler(con, a, N)
    assert c["situacao"] == "aberta" and c["paga_em"] is None and c["recibo_numero"] is None
    r = con.execute("SELECT * FROM recibos").fetchall()
    assert len(r) == 1 and r[0]["cancelado_em"] and r[0]["motivo"] == "Marquei a errada"
    assert cobrancas.pagar(con, b, HOJE, N) == 2 and cobrancas.pagar(con, a, HOJE, N) == 3
    erro(None, cobrancas.cancelar, con, a)


def test_cancelar_reabrir_e_atrasada_na_hora(con):
    a, = cria(con)
    assert not cobrancas.ler(con, a, N)["atrasada"] and cobrancas.listar(con, "atrasadas", N) == []
    depois = datas.mais_dias(N, 1)
    assert cobrancas.ler(con, a, depois)["atrasada"] and [c["id"] for c in cobrancas.listar(con, "atrasadas", depois)] == [a]
    cobrancas.cancelar(con, a)
    erro("cobranca_cancelada", cobrancas.pagar, con, a, HOJE, N)
    assert cobrancas.listar(con, "abertas", depois) == [] and len(cobrancas.listar(con, "canceladas", N)) == 1
    cobrancas.reabrir(con, a)
    assert len(cobrancas.listar(con, "abertas", N)) == 1
    erro(None, cobrancas.listar, con, "x' OR 1=1", N)


def test_COB4_mensalidade_parada_3_meses_cria_as_3_uma_vez(con):
    hoje = datas.dia(N)
    c = cobrancas.criar_mensal(con, N, valor=3000, dia=5, inicio=HOJE, nome_cliente="Cliente Inventado")
    assert cobrancas.criar_mensal(con, N, valor=3000, dia=5, inicio=HOJE, nome_cliente="Cliente Inventado") == c
    mes = lambda n: divmod(hoje.year * 12 + hoje.month - 1 + n, 12)      # noqa: E731
    primeiro = 0 if hoje.day <= 5 else 1
    ultimo = mes(primeiro + 2)
    agora = datas.no_dia(hoje.replace(year=ultimo[0], month=ultimo[1] + 1, day=5), 0, 1)
    assert cobrancas.completar(con, agora) == 3 and cobrancas.completar(con, agora) == 0
    feitas = con.execute("SELECT * FROM cobrancas ORDER BY competencia").fetchall()
    assert [f["competencia"] for f in feitas] == [f"{a}-{m + 1:02d}" for a, m in (mes(primeiro + i) for i in range(3))]
    assert all(f["vencimento"] == f["competencia"] + "-05" for f in feitas) and feitas[0]["descricao"].startswith("Mensalidade ")
    cobrancas.cancelar(con, feitas[0]["id"])
    assert cobrancas.completar(con, agora) == 0
    cobrancas.encerrar_mensal(con, c, agora)
    assert cobrancas.completar(con, datas.mais_dias(agora, 60)) == 0 and cobrancas.mensais(con) == []
    erro(None, cobrancas.criar_mensal, con, N, valor=3000, dia=31, inicio=HOJE, nome_cliente="X")


def test_mensagem_educada(con):
    a, = cria(con)
    texto = cobrancas.mensagem(cobrancas.ler(con, a, N), "Pessoa", datas.dia(N))
    tarde = datas.mais_dias(N, 3)
    atrasada = cobrancas.mensagem(cobrancas.ler(con, a, tarde), "", datas.dia(tarde))
    for t in (texto, atrasada):
        assert "Cliente Inventado" in t and "250,01" in t and "Site Completo" in t and not re.search(r"[!—–]", t)
        assert not re.search(r"juros|multa|protesto|urgente|imediat|negativ", t, re.I)
    assert "Pessoa" in texto and texto != atrasada and "?" in atrasada


def test_COB6_comissao_so_depois_de_pago(con):
    e = empresa(con)
    i = indicacoes.criar(con, N, quem="Quem Indicou", contato="", tipo="percentual", valor=1000, empresa_id=e)
    erro(None, indicacoes.criar, con, N, quem="Outro", contato="", tipo="fixo", valor=5000, empresa_id=e)
    a, b = cria(con, pagamento="metade", empresa_id=e)
    assert indicacoes.listar(con)[0]["devido_centavos"] is None
    erro(None, indicacoes.marcar_paga, con, i, HOJE, N)
    cobrancas.pagar(con, a, HOJE, N)
    linha = indicacoes.listar(con)[0]
    assert linha["devido_centavos"] == 1250 and linha["falta_receber"]
    erro(None, indicacoes.marcar_paga, con, i, HOJE, N)
    cobrancas.desmarcar(con, a, "engano meu", N)
    assert indicacoes.listar(con)[0]["devido_centavos"] is None
    cobrancas.pagar(con, a, HOJE, N)
    cobrancas.pagar(con, b, HOJE, N)
    cobrancas.criar_mensal(con, N, valor=3000, dia=datas.dia(N).day if datas.dia(N).day <= 28 else 1, inicio=HOJE, empresa_id=e)
    mais = datas.mais_dias(N, 32)
    cobrancas.completar(con, mais)
    cobrancas.pagar(con, cobrancas.listar(con, "abertas", mais)[0]["id"], datas.dia(mais).isoformat(), mais)
    assert indicacoes.listar(con)[0]["devido_centavos"] == 2500
    indicacoes.marcar_paga(con, i, HOJE, N)
    erro(None, indicacoes.apagar, con, i)
    cobrancas.desmarcar(con, b, "engano meu", N)
    assert indicacoes.listar(con)[0]["devido_centavos"] == 2500


def test_comissao_fixa_e_validacao(con):
    e = empresa(con)
    for errado in ({"tipo": "x"}, {"valor": 0}, {"valor": 10001}, {"quem": ""}):
        erro(None, indicacoes.criar, con, N, **{"quem": "A", "contato": "", "tipo": "percentual", "valor": 1000, **errado})
    a, = cria(con, empresa_id=e)
    cobrancas.pagar(con, a, HOJE, N)
    i = indicacoes.criar(con, N, quem="Quem Indicou", contato="", tipo="fixo", valor=5000, empresa_id=e)
    assert indicacoes.listar(con)[0]["devido_centavos"] == 5000
    indicacoes.editar(con, i, quem="Quem Indicou", contato="", tipo="percentual", valor=333, empresa_id=e)
    assert indicacoes.listar(con)[0]["devido_centavos"] == 25001 * 333 // 10000
    indicacoes.apagar(con, i)
    assert indicacoes.listar(con) == []


def test_metas_sao_contadas(con):
    zero = {m["tipo"]: m for m in metas.resumo(con, N)}
    assert set(zero) == set(metas.TIPOS) and all(m["feito"] == 0 and m["alvo"] == 0 for m in zero.values())
    empresa(con, etapa="convertido", abordado_em=N, fechado_em=N)
    a, = cria(con)
    cobrancas.pagar(con, a, HOJE, N)
    con.execute("INSERT INTO compromissos(tipo,titulo,inicio,situacao,chave_unica,criado_em) VALUES('reuniao','R',?,'feito','k1',?)", (N, N))
    metas.gravar(con, "contatos", 20, N)
    metas.gravar(con, "faturamento", 100000, N)
    m = {x["tipo"]: x for x in metas.resumo(con, N)}
    assert (m["contatos"]["feito"], m["contatos"]["alvo"], m["reunioes"]["feito"], m["vendas"]["feito"], m["faturamento"]["feito"]) == (1, 20, 1, 1, 25001)
    outro_mes = {x["tipo"]: x for x in metas.resumo(con, datas.mais_dias(N, 40))}
    assert outro_mes["contatos"]["alvo"] == 20 and outro_mes["contatos"]["feito"] == 0
    metas.gravar(con, "contatos", 0, N)
    assert {x["tipo"]: x for x in metas.resumo(con, N)}["contatos"]["alvo"] == 0
    erro(None, metas.gravar, con, "outra", 1, N)
    erro(None, metas.gravar, con, "vendas", -1, N)
