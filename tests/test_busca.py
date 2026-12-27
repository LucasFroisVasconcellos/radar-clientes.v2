"""Busca no Serper (B1, B2). A rede e um falso; nenhum credito e gasto."""
import json

import pytest

from radar2.busca import cidades, serper, servico
from radar2.dados import ajustes
from radar2.empresas import marcados
from radar2.erros import ErroApp
from radar2.rede import Resposta
from tests.apoio import SEGREDO, N, banco, empresa, lugar

PEDIDO = servico.Pedido(uf="SP", cidade="Vila Exemplo", bairro="", ramo="Barbearia", quantidade=40)


@pytest.fixture
def con(tmp_path):
    c = banco(tmp_path)
    yield c
    c.close()


class Controle:
    def __init__(self, parar_em=None):
        self.passos, self.parar_em = [], parar_em

    def passo(self, dados):
        self.passos.append(dados)
        if self.parar_em and len(self.passos) >= self.parar_em:
            raise InterruptedError


class Rede:
    def __init__(self, *paginas):
        self.paginas, self.pedidos = list(paginas), []

    def __call__(self, metodo, url, **k):
        self.pedidos.append((metodo, url, k))
        r = self.paginas.pop(0)
        if isinstance(r, Exception):
            raise r
        return Resposta(200, {}, json.dumps(r).encode())


def pagina(inicio, total=20, creditos=3):
    return {"places": [lugar(n) for n in range(inicio, inicio + total)], "credits": creditos}


def executar(con, rede, pedido=PEDIDO, controle=None, **k):
    return servico.executar(controle or Controle(), con, pedido, chave="chave-inventada", pedir=rede, agora=lambda: N, segredo=SEGREDO, **k)


def test_BUS1_previsao_e_saldo_antes(con):
    ajustes.gravar(con, "serper_saldo", 2431, N)
    p = servico.prever(con, PEDIDO, N)
    assert (p["paginas"], p["creditos"], p["saldo"], p["repetida"], p["da"]) == (2, 6, 2431, None, True)
    assert servico.prever(con, PEDIDO._replace(quantidade=41), N)["paginas"] == 3


def test_BUS1_custo_se_corrige_pela_resposta(con):
    executar(con, Rede(pagina(1, creditos=1), pagina(21, creditos=1)))
    assert servico.prever(con, PEDIDO._replace(cidade="Outra"), N)["creditos"] == 2


def test_BUS2_repetida_em_30_dias_gasta_zero(con):
    busca = executar(con, Rede(pagina(1), pagina(21)))
    igual = PEDIDO._replace(cidade="VILA  EXEMPLO ", ramo="barbeária")
    assert servico.prever(con, igual, "2027-01-20T00:00:00Z") | {"saldo": 0} == {"paginas": 0, "creditos": 0, "saldo": 0, "repetida": busca, "da": True}
    assert servico.prever(con, igual, "2027-01-25T00:00:00Z")["repetida"] is None
    assert servico.prever(con, PEDIDO._replace(bairro="Centro"), N)["repetida"] is None


def test_BUS2_parada_nao_conta_como_repetida(con):
    with pytest.raises(InterruptedError):
        executar(con, Rede(pagina(1), pagina(21)), controle=Controle(parar_em=1))
    assert servico.prever(con, PEDIDO, N)["repetida"] is None


def test_BUS3_saldo_insuficiente_nao_chama(con):
    ajustes.gravar(con, "serper_saldo", 5, N)
    rede = Rede()
    assert servico.prever(con, PEDIDO, N)["da"] is False
    with pytest.raises(ErroApp) as e:
        executar(con, rede)
    assert e.value.codigo == "sem_saldo" and rede.pedidos == [] and con.execute("SELECT count(*) FROM buscas").fetchone()[0] == 0


def test_BUS4_parar_guarda_o_que_veio(con):
    with pytest.raises(InterruptedError):
        executar(con, Rede(pagina(1), pagina(21)), controle=Controle(parar_em=1))
    b = dict(con.execute("SELECT * FROM buscas").fetchone())
    assert (b["situacao"], b["creditos"]) == ("parada", 3) and len(servico.resultados(con, b["id"], SEGREDO)) == 20


def test_queda_no_meio_guarda_e_diz(con):
    with pytest.raises(ErroApp) as e:
        executar(con, Rede(pagina(1), ErroApp("gasto_incerto", "x")))
    assert e.value.codigo == "gasto_incerto"
    b = dict(con.execute("SELECT * FROM buscas").fetchone())
    assert b["situacao"] == "falhou" and con.execute("SELECT count(*) FROM busca_resultados").fetchone()[0] == 20


def test_pedido_ao_serper(con):
    rede = Rede(pagina(1), pagina(21))
    ajustes.gravar(con, "serper_saldo", 100, N)
    executar(con, rede, PEDIDO._replace(bairro="Centro"))
    metodo, url, k = rede.pedidos[0]
    assert (metodo, url) == ("POST", "https://google.serper.dev/maps") and k["gasta"] is True and k["cabecalhos"]["X-API-KEY"] == "chave-inventada"
    assert k["corpo"] == {"q": "Barbearia em Centro, Vila Exemplo - SP", "hl": "pt-br"}
    assert rede.pedidos[1][2]["corpo"]["page"] == 2 and rede.pedidos[1][2]["corpo"]["ll"].startswith("@-21.1")
    assert ajustes.ler(con, "serper_saldo") == 94 and con.execute("SELECT unidades FROM uso_servicos WHERE servico='serper'").fetchone()[0] == 6


def test_pagina_curta_acaba_antes_e_limite_de_quantidade(con):
    rede = Rede(pagina(1, 7))
    busca = executar(con, rede)
    assert len(rede.pedidos) == 1 and con.execute("SELECT situacao FROM buscas WHERE id=?", (busca,)).fetchone()[0] == "completa"
    busca = executar(con, Rede(pagina(100)), PEDIDO._replace(quantidade=10, cidade="Outra"))
    assert len(servico.resultados(con, busca, SEGREDO)) == 10


def test_BUS5_a_mesma_empresa_e_uma_linha_so(con):
    executar(con, Rede({"places": [lugar(1), lugar(1), lugar(2, placeId=None, cid=None, phoneNumber="(16) 90000-0001"), lugar(3, placeId=None, cid=None, phoneNumber=None)], "credits": 3}))
    executar(con, Rede({"places": [lugar(1, ratingCount=99), lugar(3, placeId=None, cid=None, phoneNumber=None, title="BARBEARIA  Exemplo 3")], "credits": 3}), PEDIDO._replace(bairro="Centro"))
    linhas = [dict(x) for x in con.execute("SELECT * FROM empresas ORDER BY id")]
    assert len(linhas) == 2 and linhas[0]["avaliacoes"] == 99 and linhas[0]["no_funil"] == 0 and linhas[0]["telefone_e164"] == "+5516900000001" and linhas[0]["cep"] == "14000000"


def test_dado_novo_nao_apaga_o_que_ele_editou(con):
    executar(con, Rede({"places": [lugar(1)], "credits": 3}))
    con.execute("UPDATE empresas SET nome='Nome dele', campos_editados='[\"nome\"]'")
    executar(con, Rede({"places": [lugar(1, address="Rua Nova, 9 - Centro, Vila Exemplo - SP")], "credits": 3}), PEDIDO._replace(bairro="Centro"))
    e = dict(con.execute("SELECT * FROM empresas").fetchone())
    assert e["nome"] == "Nome dele" and e["endereco"].startswith("Rua Nova")


def test_BUS6_nao_contatar_fica_escondida_e_abordado_tem_selo(con):
    marcados.marcar(con, "+5516900000001", "nao_contatar", "radar2", N, SEGREDO)
    marcados.marcar(con, "+5516900000002", "ja_abordado", "radar_antigo", N, SEGREDO)
    busca = executar(con, Rede(pagina(1, 3)))
    r = servico.resultados(con, busca, SEGREDO)
    assert [x["telefone_e164"][-1] for x in r] == ["2", "3"] and [x["ja_abordado"] for x in r] == [True, False]
    assert "900000001" not in json.dumps([list(x) for x in con.execute("SELECT * FROM telefones_marcados")])


def test_excluida_na_lixeira_nao_volta_sozinha(con):
    empresa(con, chave_externa="g:place_inventado_1", excluido_em=N, no_funil=0)
    busca = executar(con, Rede(pagina(1, 2)))
    assert [x["nome"] for x in servico.resultados(con, busca, SEGREDO)] == ["Barbearia Exemplo 2"]


@pytest.mark.parametrize("campos", [{"uf": "XX"}, {"cidade": ""}, {"ramo": "x" * 90}, {"quantidade": 0}, {"quantidade": 201}, {"cidade": "a\nb"}, {"quantidade": True}])
def test_pedido_errado_e_recusado(con, campos):
    with pytest.raises(ErroApp):
        servico.prever(con, PEDIDO._replace(**campos), N)


@pytest.mark.parametrize("ruim", [{"places": "x"}, {"places": [1, {"title": ""}, {"title": 5}]}])
def test_resposta_estranha_nao_grava_lixo(con, ruim):
    try:
        executar(con, Rede(ruim))
    except ErroApp as e:
        assert e.codigo == "resposta_ruim"
    assert con.execute("SELECT count(*) FROM empresas").fetchone()[0] == 0


def test_link_perigoso_nao_entra():
    assert serper.limpar(lugar(1, website="javascript:alert(1)"))["site"] is None and serper.limpar(lugar(1, website="https://exemplo.com.br/x"))["site"] == "https://exemplo.com.br/x"
    assert serper.limpar(lugar(1, title="A\u202eB\x00C"))["nome"].isprintable()


def test_cidades_do_ibge(con):
    bruto = [{"id": 3500001, "nome": "São José Exemplo", "microrregiao": {"mesorregiao": {"UF": {"sigla": "SP"}}}}, {"id": 3500002, "nome": "Sao Joao Modelo", "microrregiao": {"mesorregiao": {"UF": {"sigla": "SP"}}}},
             {"id": 3100001, "nome": "São José Exemplo", "microrregiao": None, "regiao-imediata": {"regiao-intermediaria": {"UF": {"sigla": "MG"}}}}, {"id": "x", "nome": None}]
    vezes = []

    def pedir(metodo, url, **k):
        vezes.append(url)
        return Resposta(200, {}, json.dumps(bruto).encode())
    assert cidades.garantir(con, pedir=pedir) == 3 and cidades.garantir(con, pedir=pedir) == 3 and len(vezes) == 1 and vezes[0].startswith("https://servicodados.ibge.gov.br/")
    assert [c["nome"] for c in cidades.sugerir(con, "SP", "sao jo")] == ["Sao Joao Modelo", "São José Exemplo"]
    assert cidades.sugerir(con, "MG", "SÃO")[0]["codigo_ibge"] == "3100001" and cidades.sugerir(con, "SP", "%") == []


def test_link_do_google_so_como_texto():
    assert servico.nome_do_link("https://www.google.com/maps/place/Padaria+Inventada+-+Centro/@-21.1,-47.8,17z/data=x") == "Padaria Inventada - Centro"
    for ruim in ("https://malvado.com/maps/place/X", "javascript:1", "https://maps.app.goo.gl/abc", "http://www.google.com/maps/place/X", ""):
        with pytest.raises(ErroApp):
            servico.nome_do_link(ruim)


def test_B9_guarda_so_foto_hospedada_pelo_google(con):
    boa = "https://lh3.googleusercontent.com/p/abc=w400-h300-k-no"
    ruins = ["https://malvado.com/x.jpg", "http://lh3.googleusercontent.com/p/a", "https://lh3.googleusercontent.com.malvado.com/a", "https://streetviewpixels-pa.googleapis.com/v1/x", 5]
    executar(con, Rede({"places": [lugar(1, thumbnailUrl=boa), *(lugar(n + 2, thumbnailUrl=r) for n, r in enumerate(ruins))], "credits": 3}))
    assert [r[0] for r in con.execute("SELECT foto_google FROM empresas ORDER BY id")] == [boa] + [None] * len(ruins)
    executar(con, Rede({"places": [lugar(1)], "credits": 3}), PEDIDO._replace(bairro="Centro"))
    assert con.execute("SELECT foto_google FROM empresas ORDER BY id").fetchone()[0] == boa, "busca sem foto nao apaga a que ja tinha"
