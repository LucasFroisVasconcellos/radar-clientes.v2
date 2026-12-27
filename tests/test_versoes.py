"""Versoes do site: desfazer, refazer, voltar, e nada se perde (S6)."""
import json

import pytest

from radar2.erros import ErroApp
from radar2.sites import documento, operacoes, projetos, versoes
from tests.apoio import N, banco, empresa


@pytest.fixture
def aberto(tmp_path):
    con = banco(tmp_path)
    e = empresa(con, nome="Barbearia Exemplo", ramo="Barbearia", endereco="Rua Exemplo, 10")
    site = projetos.criar(con, e, "completo", "barbearia", "cloudflare", N)
    yield con, site
    con.close()


def test_SIT3_cem_mudancas_ida_e_volta(aberto):
    con, site = aberto
    doc = versoes.ler(con, site)
    capa = next(s for s in doc["secoes"] if s["tipo"] == "capa")["campos"]["titulo"]["id"]
    guardados = [doc]
    for n in range(100):
        ops = [[{"op": "definir", "id": capa, "valor": f"Título {n}"}], [{"op": "tema", "campo": "raio", "valor": n % 40}], [{"op": "estilo", "id": capa, "prop": "tamanho", "valor": 20 + n % 60}],
               [{"op": "duplicar", "id": next(s for s in doc["secoes"] if s["tipo"] == "servicos")["itens"][0]["id"]}, {"op": "remover", "id": next(s for s in doc["secoes"] if s["tipo"] == "servicos")["itens"][-1]["id"]}]][n % 4]
        doc = operacoes.aplicar(doc, ops)
        versoes.gravar(con, site, doc, "clique", "x", N)
        guardados.append(doc)
    for esperado in reversed(guardados[:-1]):
        assert versoes.desfazer(con, site, N) and versoes.ler(con, site) == esperado
    assert versoes.desfazer(con, site, N) is None and versoes.pode(con, site) == (False, True)
    for esperado in guardados[1:]:
        assert versoes.refazer(con, site, N) and versoes.ler(con, site) == esperado
    assert versoes.refazer(con, site, N) is None and versoes.pode(con, site) == (True, False)


def test_mudar_depois_de_desfazer_guarda_os_dois_caminhos(aberto):
    con, site = aberto
    um = operacoes.aplicar(versoes.ler(con, site), [{"op": "tema", "campo": "raio", "valor": 1}])
    versoes.gravar(con, site, um, "clique", "um", N)
    versoes.desfazer(con, site, N)
    dois = operacoes.aplicar(versoes.ler(con, site), [{"op": "tema", "campo": "raio", "valor": 2}])
    versoes.gravar(con, site, dois, "clique", "dois", N)
    versoes.desfazer(con, site, N)
    versoes.refazer(con, site, N)
    assert versoes.ler(con, site) == dois
    assert versoes.voltar_para(con, site, 2, N) == 4 and versoes.ler(con, site) == um
    lista = versoes.listar(con, site)
    assert [v["numero"] for v in lista] == [4, 3, 2, 1] and lista[0]["atual"] and versoes.ler(con, site, 3) == dois


def test_documento_estragado_nao_entra_e_avisa_ao_abrir(aberto):
    con, site = aberto
    with pytest.raises(ErroApp):
        versoes.gravar(con, site, {**versoes.ler(con, site), "script": "x"}, "clique", "", N)
    assert len(versoes.listar(con, site)) == 1
    for ruim in ('{"v":1}', "[" * 5000, '{"v": NaN}', "texto"):
        with pytest.raises(ErroApp) as erro:
            documento.abrir(ruim)
        assert erro.value.codigo == "site_estragado"


def test_imagem_usada_fica_ligada_ao_site(aberto):
    con, site = aberto
    con.execute("INSERT INTO imagens(sha256,formato,largura,altura,bytes,origem,criado_em) VALUES(?,'webp',1,1,1,'arquivo',?)", ("a" * 64, N))
    doc = versoes.ler(con, site)
    capa = next(s for s in doc["secoes"] if s["tipo"] == "capa")
    versoes.gravar(con, site, operacoes.aplicar(doc, [{"op": "imagem", "id": capa["id"], "sha256": "a" * 64}]), "clique", "", N)
    assert [r[0] for r in con.execute("SELECT sha256 FROM site_imagens WHERE site_id=?", (site,))] == ["a" * 64]
    assert json.loads(con.execute("SELECT conteudo FROM site_versoes WHERE site_id=? AND numero=1", (site,)).fetchone()[0]) == doc
