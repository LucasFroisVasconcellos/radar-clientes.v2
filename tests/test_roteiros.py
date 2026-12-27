"""Roteiros e objecoes: prontos, os dele e os ajustados pela IA."""
import json
import re

import pytest

from radar2.config import recurso
from radar2.dados.textos import normal
from radar2.empresas.analise import SITUACOES
from radar2.erros import ErroApp
from radar2.ia import filtros
from radar2.rede import Resposta
from radar2.vendas import objecoes, roteiros
from tests.apoio import N, banco, empresa, inserir

RAMOS = ("barbearia", "salao", "lanchonete", "petshop", "oficina", "geral")
PARTES = ("entender", "responder", "provar", "perguntar")
TITULOS = ("Quebrar o gelo", "Mostrar a tela", "O que achou?", "Mudar algo na hora", "Oferta")
PRONTOS = json.loads(recurso("ia", "reserva", "conversa", "roteiros.json").read_text(encoding="utf-8"))
OBJECOES = json.loads(recurso("ia", "reserva", "conversa", "objecoes.json").read_text(encoding="utf-8"))
PROIBIDO = re.compile(r"garant|aument\w* (?:as |suas )?vendas|perdendo clientes?|concorren|ultima chance|so hoje|imperdivel|\d+ ?%|o melhor|a melhor|venho por meio|espero que esteja", re.I)


@pytest.fixture
def con(tmp_path):
    c = banco(tmp_path)
    yield c
    c.close()


def limpo(texto):
    sem = re.sub(r"\{\w+\}", "x", texto)
    assert not PROIBIDO.search(normal(sem)) and "!" not in sem and "—" not in sem and "–" not in sem and not re.search(r"\d", sem), texto
    assert filtros.saida(sem), texto


def test_ROT3_textos_prontos():
    assert tuple(PRONTOS) == RAMOS
    tamanhos = {"ligacao": (60, 160), "whatsapp": (25, 70), "reuniao": (90, 220)}
    for ramo, tipos in PRONTOS.items():
        assert set(tipos) == set(roteiros.TIPOS)
        for tipo, texto in tipos.items():
            limpo(texto)
            assert tamanhos[tipo][0] <= len(texto.split()) <= tamanhos[tipo][1], (ramo, tipo, len(texto.split()))
            assert set(re.findall(r"\{(\w+)\}", texto)) <= {"empresa", "cidade", "situacao", "preco"} and "{empresa}" in texto
            assert ("{preco}" in texto) == (tipo == "reuniao") and (tipo == "reuniao" or "{situacao}" in texto)
        linhas = tipos["reuniao"].split("\n")
        assert [x for x in linhas if x in TITULOS] == list(TITULOS) and "{preco}" not in tipos["reuniao"].split("\nOferta\n")[0]
    for tipo in roteiros.TIPOS:
        frases = [set(x.strip() for x in re.split(r"[.?\n]", PRONTOS[r][tipo]) if len(x.split()) > 4) for r in RAMOS]
        assert all(len(a & b) <= len(a) / 2 for n, a in enumerate(frases) for b in frases[n + 1:]), f"{tipo}: ramos quase iguais"


def test_V3_dez_objecoes_em_quatro_partes():
    assert [o["chave"] for o in OBJECOES] == ["caro", "sem_tempo", "manda_whatsapp", "vou_pensar", "ja_tem_quem_cuida", "ja_tem_site", "usa_instagram", "site_nao_traz", "ja_tentou", "negocio_pequeno"]
    for o in OBJECOES:
        assert set(o) == {"chave", "titulo", *PARTES} and "{fato}" in o["provar"] and o["perguntar"].endswith("?")
        for p in PARTES:
            limpo(o[p])
            assert 10 <= len(o[p]) <= 300


def test_molde_preenchido_sem_trocar_duas_vezes(con):
    ident = empresa(con, nome="Casa {preco} Exemplo", ramo="Barbearia", situacao_site="sem_site")
    texto = roteiros.ler(con, ident, "reuniao", 25000)
    assert texto["origem"] == "pronto" and "R$ 250,00" in texto["texto"] and "Casa {preco} Exemplo" in texto["texto"] and "{empresa}" not in texto["texto"]
    assert roteiros.pronto("whatsapp", "Restaurante") == PRONTOS["lanchonete"]["whatsapp"] and roteiros.pronto("whatsapp", "Contabilidade") == PRONTOS["geral"]["whatsapp"]
    frases = {s: roteiros.frase_da_situacao(s) for s in SITUACOES}
    assert all(frases.values()) and len(set(frases.values())) == len(SITUACOES) and [limpo(f) for f in frases.values()]


def test_ROT1_o_que_ele_escreveu_fica(con):
    um, dois = empresa(con), empresa(con, nome="Outra", telefone_e164="+5516900000002")
    roteiros.gravar(con, um, "whatsapp", "O meu jeito", N)
    roteiros.gravar(con, um, "whatsapp", "O meu jeito 2", N)
    assert roteiros.ler(con, um, "whatsapp", 1) == {"texto": "O meu jeito 2", "origem": "usuario"} and roteiros.ler(con, dois, "whatsapp", 1)["origem"] == "pronto"
    assert con.execute("SELECT count(*) FROM roteiros").fetchone()[0] == 1
    roteiros.gravar(con, None, "whatsapp", "Oi, {empresa}", N)
    assert roteiros.ler(con, dois, "whatsapp", 1)["texto"] == "Oi, Outra" and roteiros.molde(con, "whatsapp", "x") == ("Oi, {empresa}", True)
    roteiros.apagar(con, None, "whatsapp")
    assert roteiros.molde(con, "whatsapp", "x")[1] is False and roteiros.ler(con, um, "whatsapp", 1)["origem"] == "usuario"
    for ruim in ((None, "whatsapp", "Ligue {telefone}"), (um, "whatsapp", " "), (um, "whatsapp", "x" * 4001), (um, "carta", "x"), (999, "whatsapp", "x")):
        with pytest.raises(ErroApp):
            roteiros.gravar(con, *ruim, N)


def test_a_IA_so_ve_o_molde():
    molde, pedidos = PRONTOS["barbearia"]["whatsapp"], []

    def ia(texto):
        def pedir(metodo, url, *, corpo=None, **_):
            pedidos.append(json.dumps(corpo, ensure_ascii=False))
            return Resposta(200, {}, json.dumps({"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": json.dumps({"texto": texto})}]}}]}).encode())
        return pedir
    ajusta = lambda texto, tipo="whatsapp", base=molde: roteiros.ajustar(base, tipo, ramo="Barbearia", situacao="sem_site", modelo="gemini-x", chave="chave-inventada", pedir=ia(texto))      # noqa: E731
    novo = molde.replace("Oi", "Olá", 1) + " Fico à disposição."
    assert ajusta(novo) == novo and "{empresa}" in pedidos[0]
    for ruim in (molde + " {telefone}", molde.replace("{empresa}", "vocês"), molde + " Garanto mais vendas.", molde + " Custa R$ 100.", "{empresa} {situacao}", molde * 3):
        with pytest.raises(ErroApp) as erro:
            ajusta(ruim)
        assert erro.value.codigo == "texto_recusado"
    reuniao = PRONTOS["barbearia"]["reuniao"]
    with pytest.raises(ErroApp):
        ajusta(reuniao.replace("Mostrar a tela", "Outra coisa"), "reuniao", reuniao)


def test_objecoes_dele(con):
    assert len(objecoes.listar(con)) == 10 and con.execute("SELECT count(*) FROM objecoes").fetchone()[0] == 0
    d = {"titulo": "Minha", "entender": "a", "responder": "b", "provar": "c", "perguntar": "d"}
    ident = objecoes.gravar(con, d)
    objecoes.gravar(con, {**d, "id": ident, "titulo": "Minha 2"})
    objecoes.gravar(con, {**d, "chave": "caro", "titulo": "Achei caro"})
    lista = objecoes.listar(con)
    assert len(lista) == 11 and lista[0]["titulo"] == "Achei caro" and lista[0]["mudada"] and lista[-1]["titulo"] == "Minha 2" and lista[-1]["propria"]
    objecoes.apagar(con, chave="caro")
    objecoes.apagar(con, ident=ident)
    assert [o["titulo"] for o in objecoes.listar(con)] == [o["titulo"] for o in OBJECOES]
    for ruim in ({**d, "titulo": ""}, {**d, "provar": "x" * 1001}, {**d, "chave": "inventada"}, {**d, "id": 999}):
        with pytest.raises(ErroApp):
            objecoes.gravar(con, ruim)


def test_provar_so_com_fato(con):
    ident = empresa(con, situacao_site="so_rede_social")
    assert objecoes.fato(con, ident, N) == roteiros.frase_da_situacao("so_rede_social")
    s = inserir(con, "sites", empresa_id=ident, nome="s", modelo="simples", provedor_imagem="cloudflare", criado_em=N, atualizado_em=N)
    assert "amostra" in objecoes.fato(con, ident, N)
    inserir(con, "amostras", site_id=s, codigo="x" * 22, versao=1, publicada_em=N, expira_em="2026-12-26T17:00:00Z", conferida_em=N)
    f = objecoes.fato(con, ident, N)
    assert "no ar" in f and "Padaria Inventada" in f and "no ar" not in objecoes.fato(con, ident, "2027-01-01T10:00:00Z")
    assert f in objecoes.preencher(OBJECOES[0], f)["provar"]
