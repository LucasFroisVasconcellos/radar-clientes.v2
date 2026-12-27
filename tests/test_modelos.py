"""Sites gerados: diferentes entre si, completos sem IA, legiveis e seguros."""
import re
import time

import pytest

from radar2.config import recurso
from radar2.erros import ErroApp
from radar2.sites import cores, documento, geracao, operacoes, projetos, versoes
from radar2.sites.documento import CORES, FUNDOS, MODELOS, TIPOS
from radar2.sites.render import renderizar
from tests.apoio import N, banco, empresa

CONTATO = {"whatsapp": "5516900000001", "telefone": "", "endereco": "Rua Exemplo, 10", "instagram": "exemplo"}


def negocio(nome="Barbearia Exemplo", ramo="Barbearia", descricao=""):
    return geracao.Negocio(nome, ramo, "Vila Exemplo", descricao, CONTATO)


def sem_ids(html):
    return re.sub(r"\b[esi]_[0-9a-f]{4,}\b", "", html)


@pytest.mark.parametrize("modelo", MODELOS)
@pytest.mark.parametrize("ramo", ["Barbearia", "Lanchonete", "Pet shop", "Salão de beleza", "Ferreiro de armadura", ""])
def test_modelo_sai_completo_para_qualquer_ramo(modelo, ramo):
    doc = geracao.gerar(negocio(ramo=ramo), modelo, geracao.visual_do_ramo(ramo), 7)
    tipos = {s["tipo"] for s in doc["secoes"]}
    assert {"capa", "servicos", "local", "contato"} <= tipos and ({"demo_agenda", "demo_pedidos"} & tipos != set()) == (modelo == "sistema")
    html = renderizar(doc)
    assert "Barbearia Exemplo" in html and "Amostra de site" in html and "{" not in re.sub(r"<style.*?</style>", "", html, flags=re.S)
    assert ("não agenda de verdade" in html or "não envia pedido de verdade" in html) == (modelo == "sistema")


def test_SIT12_vinte_do_mesmo_ramo_saem_diferentes_e_o_mesmo_sai_igual():
    paginas = [sem_ids(renderizar(geracao.gerar(negocio(), "completo", "barbearia", n))) for n in range(1, 21)]
    assert len(set(paginas)) == 20
    assert geracao.gerar(negocio(), "completo", "barbearia", 5) == geracao.gerar(negocio(), "completo", "barbearia", 5)


@pytest.mark.parametrize("visual", list(geracao.visuais()))
def test_SIT5_contraste_do_que_o_ajuste_permite(visual):
    for n in range(12):
        t = geracao.gerar(negocio(), "completo", visual, n)["tema"]["cores"]
        assert cores.contraste(t["texto"], t["fundo"]) >= 4.5
    for fundo in ("#ffffff", "#000000", "#777777", "#ff0000", "#ffff00", "#1b4fbf"):
        for cor in ("#ffffff", "#808080", "#ff0000", "#00ff00", fundo):
            assert cores.contraste(cores.legivel(cor, fundo), fundo) >= 4.5, (cor, fundo)


def test_QUA4_SIT9_rapido():
    inicio = time.perf_counter()
    doc = geracao.gerar(negocio(), "completo", "barbearia", 3)
    criado = time.perf_counter() - inicio
    tempos = []
    for _ in range(5):
        inicio = time.perf_counter()
        renderizar(doc)
        tempos.append(time.perf_counter() - inicio)
    assert criado < 1.5 and sorted(tempos)[2] < 0.15, (criado, tempos)


def test_SIT8_faixa_e_aprovacao(tmp_path):
    con = banco(tmp_path)
    site = projetos.criar(con, empresa(con, ramo="Barbearia"), "simples", "barbearia", "cloudflare", N)
    doc = versoes.ler(con, site)
    assert projetos.exemplos(doc) > 0 and all(i["exemplo"] for s in doc["secoes"] if s["tipo"] == "servicos" for i in s["itens"])
    with pytest.raises(ErroApp) as erro:
        projetos.aprovar(con, site, N)
    assert erro.value.codigo == "tem_exemplo"
    doc = operacoes.aplicar(doc, [{"op": "conferido", "id": i["id"]} for s in doc["secoes"] for i in s["itens"]])
    versoes.gravar(con, site, doc, "clique", "", N)
    projetos.aprovar(con, site, N)
    assert projetos.ficha(con, site)["situacao"] == "aprovado"
    con.close()


def test_I5_depoimento_e_numero_so_com_origem():
    doc = geracao.gerar(negocio(), "completo", "barbearia", 1)
    for tipo in ("depoimentos", "numeros"):
        s = documento.secao(tipo, itens=[documento.item(tipo, {"nome": "Pessoa inventada", "texto": "Texto sem origem"}, exemplo=False)])
        com = {**doc, "secoes": [*doc["secoes"][:-1], s, doc["secoes"][-1]]}
        assert "Pessoa inventada" not in renderizar(com)
        s["itens"][0]["origem"]["texto"] = "Google, 12/2026"
        assert "Pessoa inventada" in renderizar(com)


@pytest.mark.parametrize("tipo, valor, certo", [("https", "https://exemplo.com.br/a", True), ("https", "http://exemplo.com.br", False), ("https", "javascript:alert(1)", False), ("https", "https://a.com\" onclick=\"x", False), ("https", "https://u:s@a.com", False),
                                               ("https", "https://[", False), ("email", "oi@exemplo.com.br", True), ("email", "oi@x\nBcc:a", False), ("telefone", "tel:1", False), ("data", "x", False)])
def test_SIT7_ligacoes(tipo, valor, certo):
    doc = geracao.gerar(negocio(), "simples", "geral", 1)
    botao = next(s for s in doc["secoes"] if s["tipo"] == "capa")["campos"]["botao"]["id"]
    op = [{"op": "ligacao", "id": botao, "tipo": tipo, "valor": valor}]
    if not certo:
        with pytest.raises(ErroApp):
            operacoes.aplicar(doc, op)
        return
    html = renderizar(operacoes.aplicar(doc, op))
    assert valor in html
    assert all(re.match(r"https://|tel:|mailto:|#", alvo) for alvo in re.findall(r'href="([^"]*)"', html))


@pytest.mark.parametrize("ruim", ['<script>alert(1)</script>', '"><img src=x onerror=alert(1)>', "</style><script>x</script>", "{{7*7}} ${x}", "a\u202eb\x00c", "' OR 1=1 --"])
def test_SIT10_texto_malicioso_em_todo_lugar(ruim):
    limpo = documento.limpar(ruim)
    n = geracao.Negocio(limpo, "Barbearia", limpo, limpo, {**CONTATO, "endereco": limpo})
    doc = geracao.gerar(n, "sistema", "barbearia", 2)
    ops = [{"op": "definir", "id": c["id"], "valor": ruim} for s in doc["secoes"] for c in s["campos"].values()]
    html = renderizar(operacoes.aplicar(doc, ops), script="")
    assert "<script" not in html and not re.search(r"<[^>]*\sonerror\s*=", re.sub(r'"[^"]*"', '""', html)) and "\u202e" not in html


def test_operacoes_novas_aceitam_e_recusam():
    doc = geracao.gerar(negocio(), "completo", "barbearia", 1)
    capa, serv = (next(s for s in doc["secoes"] if s["tipo"] == t) for t in ("capa", "servicos"))
    topo = next(s for s in doc["secoes"] if s["tipo"] == "topo")
    boas = [{"op": "inserir", "tipo": "livre", "variante": None, "depois_de": capa["id"]}, {"op": "inserir_item", "secao": serv["id"], "depois_de": None}, {"op": "variante", "id": capa["id"], "valor": "letras"},
            {"op": "fundo", "id": capa["id"], "tipo": "degrade", "valor": "destaque"}, {"op": "fundo", "id": capa["id"], "tipo": "cor", "valor": "#aabbcc"}, {"op": "imagem", "id": serv["itens"][0]["id"], "sha256": "b" * 64},
            {"op": "contato", "campo": "whatsapp", "valor": "5516900000002"}, {"op": "seo", "campo": "titulo", "valor": "Título"}, {"op": "extra", "campo": "ga4", "valor": "G-ABC1234"}, {"op": "tema", "campo": "fonte_titulo", "valor": "oswald"}]
    ruins = [{"op": "inserir", "tipo": "topo", "variante": None, "depois_de": None}, {"op": "inserir", "tipo": "inventada", "variante": None, "depois_de": None}, {"op": "inserir_item", "secao": capa["id"], "depois_de": None},
             {"op": "variante", "id": capa["id"], "valor": "outra"}, {"op": "fundo", "id": capa["id"], "tipo": "cor", "valor": "red;}"}, {"op": "imagem", "id": serv["itens"][0]["id"], "sha256": "../x"}, {"op": "imagem", "id": serv["id"], "sha256": None},
             {"op": "contato", "campo": "whatsapp", "valor": "abc"}, {"op": "contato", "campo": "horarios", "valor": [{"dias": "x"}]}, {"op": "seo", "campo": "outro", "valor": ""}, {"op": "extra", "campo": "pixel", "valor": "1');x("},
             {"op": "tema", "campo": "fonte_titulo", "valor": "Comic"}, {"op": "tema", "campo": "raio", "valor": True}, {"op": "duplicar", "id": topo["id"]}, {"op": "mover", "id": serv["itens"][0]["id"], "depois_de": capa["id"]}, {"op": "conferido", "id": capa["id"]}]
    for op in boas:
        assert operacoes.aplicar(doc, [op]) != doc or op["op"] == "variante", op
    for op in ruins:
        with pytest.raises(ErroApp):
            operacoes.aplicar(doc, [boas[0], op])


def test_secao_removida_solta_o_botao():
    doc = geracao.gerar(negocio(), "completo", "geral", 1)
    capa, serv = (next(s for s in doc["secoes"] if s["tipo"] == t) for t in ("capa", "servicos"))
    doc = operacoes.aplicar(doc, [{"op": "ligacao", "id": capa["campos"]["botao2"]["id"], "tipo": "secao", "valor": serv["id"]}])
    doc = operacoes.aplicar(doc, [{"op": "remover", "id": serv["id"]}])
    assert next(s for s in doc["secoes"] if s["tipo"] == "capa")["campos"]["botao2"]["ligacao"] == {"tipo": "whatsapp", "valor": ""}


def test_S7_modelo_proprio_nao_leva_nada_da_empresa(tmp_path):
    con = banco(tmp_path)
    um = projetos.criar(con, empresa(con, nome="Padaria Segredo", ramo="Barbearia", endereco="Rua Secreta, 99", rede_social="https://instagram.com/segredo"), "completo", "barbearia", "cloudflare", N, descricao="Descrição secreta")
    doc = versoes.ler(con, um)
    capa = next(s for s in doc["secoes"] if s["tipo"] == "capa")
    doc = operacoes.aplicar(doc, [{"op": "imagem", "id": capa["id"], "sha256": "c" * 64}, {"op": "fundo", "id": capa["id"], "tipo": "imagem", "valor": "d" * 64}, {"op": "estilo", "id": capa["campos"]["titulo"]["id"], "prop": "tamanho", "valor": 77}, {"op": "tema", "campo": "raio", "valor": 33}])
    con.executemany("INSERT INTO imagens(sha256,formato,largura,altura,bytes,origem,criado_em) VALUES(?,'webp',1,1,1,'arquivo',?)", [("c" * 64, N), ("d" * 64, N)])
    versoes.gravar(con, um, doc, "clique", "", N)
    modelo = projetos.salvar_modelo(con, um, "Meu escuro", N)
    guardado = con.execute("SELECT conteudo FROM modelos_proprios").fetchone()[0].lower()
    assert not any(x in guardado for x in ("segredo", "secret", "900000001", "c" * 64, "d" * 64, "vila exemplo"))
    with pytest.raises(ErroApp):
        projetos.salvar_modelo(con, um, "Meu escuro", N)
    dois = versoes.ler(con, projetos.criar(con, empresa(con, nome="Outra Empresa", ramo="Barbearia", telefone_e164="+5516900000009"), "simples", "geral", "gemini", N, proprio=modelo))
    capa2 = next(s for s in dois["secoes"] if s["tipo"] == "capa")
    assert dois["tema"]["raio"] == 33 and [s["tipo"] for s in dois["secoes"]] == [s["tipo"] for s in doc["secoes"]] and capa2["campos"]["titulo"]["estilo"] == {"tamanho": 77}
    assert dois["contato"]["whatsapp"] == "5516900000009" and "segredo" not in str(dois).lower()
    projetos.apagar_modelo(con, modelo)
    assert projetos.modelos_proprios(con) == []
    con.close()


def test_criar_recusa_quem_nao_pode(tmp_path):
    con = banco(tmp_path)
    with pytest.raises(ErroApp):
        projetos.criar(con, 999, "simples", "geral", "cloudflare", N)
    with pytest.raises(ErroApp) as erro:
        projetos.criar(con, empresa(con, etapa="nao_contatar"), "simples", "geral", "cloudflare", N)
    assert erro.value.codigo == "nao_contatar" and projetos.listar(con) == []
    con.close()


def test_tipos_tem_desenhos_suficientes():
    assert len(TIPOS["capa"].variantes) >= 3 and all(len(t.variantes) >= 2 for t in TIPOS.values()) and set(CORES) <= set(FUNDOS)


def test_animado_move_a_capa_tambem_com_foto():
    """Precos: o Animado tem "movimento na capa". Com foto, o desenho que se mexia some."""
    estilo = recurso("sites", "estilo.css").read_text(encoding="utf-8")
    assert "body[data-movimento=forte] .capa img{animation:chega" in estilo and "@keyframes chega" in estilo
    script = recurso("sites", "animar.js").read_text(encoding="utf-8")
    assert "prefers-reduced-motion" not in estilo + script, "S12: vale a opcao do site, nao a do Windows"
    movimento = {m: geracao.gerar(negocio(), m, "barbearia", 3)["tema"]["movimento"] for m in documento.MODELOS}
    assert [m for m, x in movimento.items() if x == "forte"] == ["animado"]
