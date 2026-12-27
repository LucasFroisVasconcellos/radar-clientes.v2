import random

import pytest

from radar2.erros import ErroApp
from radar2.sites.exemplo import exemplo
from radar2.sites.operacoes import aplicar
from radar2.sites.render import renderizar


def test_SIT4_tudo_ou_nada():
    doc = exemplo()
    with pytest.raises(ErroApp):
        aplicar(doc, [{"op": "definir", "id": "e_titulo", "valor": "Novo"}, {"op": "remover", "id": "s_naoexiste"}])
    assert doc == exemplo()


@pytest.mark.parametrize("op", [
    {"op": "definir", "id": "e_titulo", "valor": 1}, {"op": "definir", "id": "e_titulo", "valor": "x", "extra": 1}, {"op": "definir", "id": "s_capa", "valor": "x"},
    {"op": "estilo", "id": "e_titulo", "prop": "cor", "valor": "red;}"}, {"op": "estilo", "id": "e_titulo", "prop": "tamanho", "valor": True},
    {"op": "tema", "campo": "principal", "valor": "url(x)"}, {"op": "remover", "id": "e_titulo"}, {"op": "mover", "id": "s_capa", "depois_de": "i_01"},
    {"op": "apagar_tudo"}, "texto", {"op": "definir", "id": "e_titulo", "valor": "x" * 2001}])
def test_operacao_invalida(op):
    with pytest.raises(ErroApp):
        aplicar(exemplo(), [op])


def test_mover_e_duplicar():
    doc = aplicar(exemplo(), [{"op": "mover", "id": "s_cont", "depois_de": None}, {"op": "duplicar", "id": "s_serv"}])
    assert [s["tipo"] for s in doc["secoes"]] == ["contato", "capa", "servicos", "servicos"]
    ids = [parte.split('"')[0] for parte in renderizar(doc).split('data-id="')[1:]]
    assert len(ids) == len(set(ids))


def test_cem_mudancas_nao_alteram_o_original():
    sorte, historia = random.Random(7), [exemplo()]
    for n in range(100):
        doc = historia[-1]
        alvo = sorte.choice(doc["secoes"])["id"]
        op = sorte.choice([{"op": "duplicar", "id": alvo}, {"op": "mover", "id": alvo, "depois_de": None}, {"op": "definir", "id": "e_titulo", "valor": str(n)}])
        try:
            historia.append(aplicar(doc, [op]))
        except ErroApp:
            historia.append(doc)
    assert historia[0] == exemplo()


def test_texto_malicioso_vira_texto():
    html = renderizar(aplicar(exemplo(), [{"op": "definir", "id": "e_titulo", "valor": "</title><script>alert(1)</script>\"onload="}]), script="")
    assert "<script" not in html and "&lt;script&gt;" in html
