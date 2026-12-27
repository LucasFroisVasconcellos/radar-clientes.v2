"""Dono: pontos, selo, empate (REC6), CNPJ com letras (REC5), sem CPF (REC4), e a conferencia no Google."""
from contextlib import closing

import pytest

from radar2 import rede
from radar2.busca import servico
from radar2.config import pasta_dados
from radar2.dados import ajustes, db
from radar2.empresas import dono, repositorio
from radar2.erros import ErroApp
from radar2.receita import importar, recentes
from tests.receita_falsa import BASE, CPF, Receita, carregar, empresa, estab, socio

AGORA, SEGREDO = "2026-12-25T12:00:00Z", b"s" * 32


@pytest.fixture
def con():
    c = db.migrar(pasta_dados() / "dados.db")
    yield c
    c.close()


def nova(con, nome="Lanchonete Exemplo", telefone="(16) 3333-0001", endereco="R. XV de Novembro, 10 - Centro", cep="", **mais):
    ident = repositorio.cadastrar(con, {"nome": nome, "telefone": telefone, "endereco": endereco, "cidade": "São Carlos", "uf": "SP"} | mais, AGORA, SEGREDO)
    con.execute("UPDATE empresas SET cep=? WHERE id=?", (cep, ident))
    return ident


def procurar(con, ident):
    with closing(importar.abrir()) as r:
        return dono.procurar(con, r, ident, AGORA)


def ficha(con, ident):
    return con.execute("SELECT dono_nome, dono_certeza, dono_fonte, cnpj FROM empresas WHERE id=?", (ident,)).fetchone()[:]


def test_confirmado_so_com_telefone_e_endereco(con):
    carregar(con)
    a = nova(con)
    assert procurar(con, a)["situacao"] == "achou"
    assert ficha(con, a) == ("DONA INVENTADA, OUTRO SOCIO INVENTADO", "confirmado", "Receita, dezembro de 2026", "11111111000100")
    con.execute("DELETE FROM empresas")
    b = nova(con, endereco="Avenida Outra, 999")
    assert procurar(con, b)["situacao"] == "achou" and ficha(con, b)[1] == "provavel"
    con.execute("DELETE FROM empresas")
    c = nova(con, telefone="")                    # rua, numero e nome: 55
    assert procurar(con, c)["situacao"] == "achou" and ficha(con, c)[1] == "provavel"
    con.execute("DELETE FROM empresas")
    d = nova(con, telefone="", nome="Padaria Diferente", cep="13560000")       # 40
    assert procurar(con, d) == {"situacao": "nada", "candidatas": []} and ficha(con, d) == (None, None, None, None)


def test_mei_usa_a_razao_sem_numeros_e_cnpj_com_letras(con):
    carregar(con)
    a = nova(con, nome="Maria", telefone="(16) 99999-0003", endereco="")
    assert procurar(con, a)["situacao"] == "achou" and ficha(con, a)[0] == "MARIA INVENTADA"
    b = nova(con, nome="Bar do Zé", telefone="(16) 99999-0002", endereco="Rua XV de Novembro, 55")
    assert procurar(con, b)["situacao"] == "achou" and ficha(con, b) == ("ZE INVENTADO", "confirmado", "Receita, dezembro de 2026", "12ABC34501DE35")


def test_telefone_do_contador_nao_vale(con):
    muitas = [estab(f"7000000{n}", fantasia=f"CLIENTE {n}", numero=str(200 + n), fone="33339999") for n in range(6)]
    carregar(con, Receita(Estabelecimentos0=muitas, Empresas0=[empresa(f"7000000{n}", f"CLIENTE {n} LTDA") for n in range(6)]))
    assert procurar(con, nova(con, nome="Contabilidade", telefone="(16) 3333-9999", endereco=""))["situacao"] == "nada"


def test_REC6_empate_e_ele_quem_escolhe(con):
    gemea = estab("88888888", fantasia="LANCHONETE EXEMPLO")
    carregar(con, Receita(Estabelecimentos0=[*BASE["Estabelecimentos0"], gemea], Empresas0=[*BASE["Empresas0"], empresa("88888888", "LANCHONETE EXEMPLO LTDA")],
                          Socios0=[*BASE["Socios0"], socio("88888888", f"SOCIA GEMEA {CPF}")]))
    a = nova(con)
    r = procurar(con, a)
    assert r["situacao"] == "empate" and [c["cnpj"][:8] for c in r["candidatas"]] == ["11111111", "88888888"] and ficha(con, a)[0] is None
    with closing(importar.abrir()) as c:
        assert dono.escolher(con, c, a, "88888888000100", AGORA) == "achou"
        with pytest.raises(ErroApp):
            dono.escolher(con, c, a, "12ABC34501DE35", AGORA)
    assert ficha(con, a)[0] == "SOCIA GEMEA"


def test_sem_base_sem_socio_e_nome_digitado(con):
    a = nova(con)
    assert dono.procurar(con, None, a, AGORA)["situacao"] == "nada"
    carregar(con, dono=False)
    assert procurar(con, a)["situacao"] == "sem_nome"
    dono.informar(con, a, f"  Ana <b>Fictícia</b> {CPF} ", AGORA)
    assert ficha(con, a)[:3] == ("Ana <b>Fictícia</b>", "informado", "você")
    with pytest.raises(ErroApp):
        procurar(con, a)
    dono.informar(con, a, "", AGORA)
    assert ficha(con, a)[:3] == (None, None, None)


def test_cnpj_digitos_e_letras():
    assert dono.cnpj_valido("12.ABC.345/01DE-35") == "12ABC34501DE35" and dono.cnpj_valido("11.222.333/0001-81") == "11222333000181"
    for ruim in ("12ABC34501DE36", "11222333000180", "00000000000000", "", "1", "11222333000181/../x"):
        assert dono.cnpj_valido(ruim) is None


def test_cnpja_so_leva_o_cnpj_e_espera_12_s(con):
    a, pedidos, sonos, hora = nova(con), [], [], [100.0]
    corpo = b'{"company": {"name": "X LTDA", "partners": [{"name": "Dona Consultada 52998224725"}, {"person": {"name": "Segunda", "taxId": "***982247**"}}]}}'

    def pedir(metodo, url, **k):
        pedidos.append((metodo, url, k.get("corpo")))
        return rede.Resposta(200, {}, corpo)
    dono._ultima[0] = 0.0
    extra = {"dormir": sonos.append, "relogio": lambda: hora[0]}
    assert dono.pela_cnpja(con, a, "11.222.333/0001-81", AGORA, pedir, **extra) == "achou"
    assert ficha(con, a) == ("Dona Consultada, Segunda", "provavel", "CNPJá, consulta pública", "11222333000181")
    assert pedidos == [("GET", "https://api.cnpja.com/v2/establishments/11222333000181", None)] and sonos == []
    hora[0] += 5
    dono.pela_cnpja(con, a, "11222333000181", AGORA, pedir, **extra)
    assert sonos == [7.0]
    with pytest.raises(ErroApp):
        dono.pela_cnpja(con, a, "123", AGORA, pedir, **extra)
    assert len(pedidos) == 2


def lugar(**troca):
    return {"title": "Lanchonete Exemplo", "placeId": "ChIJexemplo1", "phoneNumber": "(16) 3333-0001", "address": "R. XV de Novembro, 10 - Centro, São Carlos - SP, 13560-000", "rating": 4.8, "ratingCount": 40} | troca


def google(*lugares):
    import json
    return lambda *_a, **_k: rede.Resposta(200, {}, json.dumps({"places": lugares, "credits": 3}).encode())


def test_conferir_no_google_responde_se_tem_site(con):
    carregar(con)
    with closing(importar.abrir()) as r:
        ident = recentes.guardar(con, r, "11111111000100", AGORA, SEGREDO)[0]
    ajustes.gravar(con, "serper_saldo", 10, AGORA)
    assert not servico.conferir_empresa(con, ident, chave="k", segredo=SEGREDO, pedir=google(lugar(title="Outra Coisa", phoneNumber="")))
    assert ajustes.ler(con, "serper_saldo") == 7 and con.execute("SELECT situacao_site FROM empresas").fetchone()[0] == "desconhecida"
    assert servico.conferir_empresa(con, ident, chave="k", segredo=SEGREDO, pedir=google(lugar()))
    e = repositorio.ficha(con, ident)
    assert (e["situacao_site"], e["nota"], e["chave_externa"], e["cnpj"], e["ramo"]) == ("sem_site", 4.8, "g:ChIJexemplo1", "11111111000100", "Lanchonetes, casas de chá, de sucos e similares")
    ajustes.gravar(con, "serper_saldo", 2, AGORA)
    with pytest.raises(ErroApp):
        servico.conferir_empresa(con, ident, chave="k", segredo=SEGREDO, pedir=google(lugar()))


def test_busca_depois_nao_repete_a_que_veio_da_receita(con):
    carregar(con)
    with closing(importar.abrir()) as r:
        ident = recentes.guardar(con, r, "11111111000100", AGORA, SEGREDO)[0]
    from radar2.busca import serper
    p = servico.Pedido("SP", "São Carlos", "", "lanchonete", 20)
    contador = serper.limpar(lugar(title="Contabilidade Silva", placeId="ChIJcontador"))
    assert servico._guardar_lugar(con, contador, p, AGORA, SEGREDO) != ident, "telefone igual com outro nome e outra empresa"
    assert servico._guardar_lugar(con, serper.limpar(lugar()), p, AGORA, SEGREDO) == ident
    assert con.execute("SELECT count(*) FROM empresas").fetchone()[0] == 2
