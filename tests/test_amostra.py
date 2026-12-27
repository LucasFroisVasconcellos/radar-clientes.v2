"""Amostra de 1 dia: publicar, renovar, tirar. O KV e o Worker sao falsos e guardam o que recebem."""
import base64
import hashlib
import io
import json
import re
from urllib.parse import parse_qs, unquote, urlsplit

import pytest
from PIL import Image

from radar2.config import recurso
from radar2.dados import datas
from radar2.erros import ErroApp
from radar2.publicar.kv import Acesso
from radar2.rede import Resposta
from radar2.sites import amostra, documento, imagens, operacoes, pacote, projetos, versoes
from tests.apoio import N, banco, empresa

ACESSO, WORKER = Acesso("a" * 32, "token-inventado", "b" * 32), "amostra.inventada.workers.dev"
DEPOIS = "2026-12-26T10:30:00Z"


def foto(formato="PNG", cor=None):
    saida = io.BytesIO()
    (Image.new("RGB", (1280, 3000), cor) if cor else Image.effect_noise((1280, 3000), 60).convert("RGB")).save(saida, formato)
    return saida.getvalue()


class Nuvem:
    def __init__(self, falha=None, demora=0, erro="servico_fora"):
        self.kv, self.pedidos, self.falha, self.demora, self.erro = {}, [], falha, demora, erro

    def __call__(self, metodo, url, *, cabecalhos=None, corpo=None, meu_worker="", **_):
        p = urlsplit(url)
        assert "token-inventado" not in url
        if p.hostname == WORKER:
            assert meu_worker == WORKER and p.query == "eu=1"
            codigo = p.path.rsplit("/", 1)[1]
            self.demora -= 1
            if self.demora >= 0 or f"a:{codigo}" not in self.kv:
                raise ErroApp("pedido_recusado")
            return Resposta(200, {}, self.kv[f"a:{codigo}"]["valor"])
        assert p.hostname == "api.cloudflare.com" and cabecalhos["Authorization"] == "Bearer token-inventado"
        assert p.path.startswith(f"/client/v4/accounts/{'a' * 32}/storage/kv/namespaces/{'b' * 32}/values/")
        chave = unquote(p.path.rsplit("/", 1)[1])
        self.pedidos.append((metodo, chave))
        if self.falha == (metodo, chave[:2]):
            raise ErroApp(self.erro)
        if metodo == "PUT":
            marca = re.fullmatch(r"multipart/form-data; boundary=(\S+)", cabecalhos["Content-Type"])[1].encode()
            partes = {}
            for parte in corpo.split(b"--" + marca)[1:-1]:
                cab, valor = parte.removeprefix(b"\r\n").removesuffix(b"\r\n").split(b"\r\n\r\n", 1)
                partes[re.search(rb'name="(\w+)"', cab)[1].decode()] = valor
            self.kv[chave] = {"valor": partes["value"], "metadata": json.loads(partes.get("metadata", b"null") or b"null"), "expira": int(parse_qs(p.query)["expiration"][0])}
        elif chave not in self.kv:
            raise ErroApp("pedido_recusado")
        elif metodo == "GET":
            return Resposta(200, {}, self.kv[chave]["valor"])
        else:
            del self.kv[chave]
        return Resposta(200, {}, b'{"success": true}')


@pytest.fixture
def pronto(tmp_path):
    con = banco(tmp_path)
    ident = empresa(con, ramo="Barbearia", endereco="Rua Exemplo, 10")
    yield con, projetos.criar(con, ident, "completo", "barbearia", "cloudflare", N), ident
    con.close()


def publicar(con, site, nuvem, agora=N, **k):
    return amostra.publicar(con, site, agora, acesso=ACESSO, worker=WORKER, pedir=nuvem, dormir=lambda _s: None, **k)


def linhas(con):
    return [dict(r) for r in con.execute("SELECT * FROM amostras ORDER BY id")]


def test_AMO1_prazo_exato_no_kv_e_no_worker(pronto):
    con, site, _ = pronto
    nuvem = Nuvem(demora=3)
    r = publicar(con, site, nuvem, foto=foto())
    fim = int(datas.ler(N).timestamp()) + 86_400
    codigo = r["codigo"]
    assert re.fullmatch(r"[A-Za-z0-9_-]{22}", codigo) and r["endereco"] == f"https://{WORKER}/padaria-inventada/{codigo}" and not r["renovou"]
    pagina, previa = nuvem.kv["a:" + codigo], nuvem.kv["i:" + codigo]
    assert pagina["expira"] == previa["expira"] == pagina["metadata"]["expira"] == fim and datas.ler(r["expira_em"]).timestamp() == fim
    assert [c[:2] for _, c in nuvem.pedidos if _ == "PUT"] == ["i:", "a:"]
    img = Image.open(io.BytesIO(previa["valor"]))
    assert img.format == "JPEG" and img.size == (1200, 630) and len(previa["valor"]) <= 300_000
    assert linhas(con)[0]["conferida_em"] == N and con.execute("SELECT count(*) FROM eventos_empresa WHERE tipo='amostra' AND para='publicada'").fetchone()[0] == 1


def test_pagina_e_um_arquivo_so_e_o_script_bate(pronto):
    con, site, _ = pronto
    doc = operacoes.aplicar(versoes.ler(con, site), [{"op": "extra", "campo": "pixel", "valor": "123456789012"}, {"op": "extra", "campo": "ga4", "valor": "G-ABC1234"}, {"op": "seo", "campo": "titulo", "valor": 'Nome "><script>x</script>'}])
    p = pacote.montar(doc, endereco="https://x.workers.dev/a/c", com_previa=True, assinatura="Pessoa Inventada")
    html = p.html.decode()
    script = re.findall(r"<script>(.*?)</script>", html, re.S)
    assert script == [recurso("sites", "animar.js").read_text(encoding="utf-8")] and base64.b64encode(hashlib.sha256(script[0].encode()).digest()).decode() == p.script
    assert "Amostra de site" in html and "noindex" in html and "123456789012" not in html and "G-ABC1234" not in html and not p.reduziu
    assert 'property="og:image" content="https://x.workers.dev/a/c/previa.jpg"' in html and "data:font/woff2;base64," in html
    assert not re.search(r'(?:src|url\()\s*=?\s*["\']?(?!data:)[\w./]+\.(?:webp|woff2|js)', html), "arquivo de fora"
    assert "og:image" not in pacote.montar(doc).html.decode()


def test_AMO2_falha_na_segunda_desfaz_a_primeira(pronto):
    con, site, _ = pronto
    nuvem = Nuvem(falha=("PUT", "a:"))
    with pytest.raises(ErroApp):
        publicar(con, site, nuvem, foto=foto())
    assert nuvem.kv == {} and linhas(con) == []
    r = publicar(con, site, nuvem := Nuvem())
    antes = linhas(con)
    nuvem.falha = ("PUT", "a:")
    with pytest.raises(ErroApp):
        publicar(con, site, nuvem, agora=DEPOIS, foto=foto())
    assert linhas(con) == antes and "i:" + r["codigo"] not in nuvem.kv and "a:" + r["codigo"] in nuvem.kv


def test_AMO3_foto_da_empresa_sem_ok_nao_sai(pronto):
    con, site, _ = pronto
    segredo, livre = imagens.guardar(con, foto(cor="#aa1122"), "foto_empresa", N), imagens.guardar(con, foto(cor="#11aa22"), "cloudflare", N)
    doc = versoes.ler(con, site)
    por = {s["tipo"]: s for s in doc["secoes"]}
    doc = operacoes.aplicar(doc, [{"op": "imagem", "id": por["capa"]["id"], "sha256": segredo}, {"op": "imagem", "id": por["servicos"]["itens"][0]["id"], "sha256": segredo}, {"op": "fundo", "id": por["chamada"]["id"], "tipo": "imagem", "valor": segredo},
                                  {"op": "imagem", "id": por["sobre"]["id"], "sha256": livre}, {"op": "variante", "id": por["sobre"]["id"], "valor": "lado"}])
    versoes.gravar(con, site, doc, "clique", "", N)
    nuvem = Nuvem()
    r = publicar(con, site, nuvem)
    dentro = lambda sha: base64.b64encode(imagens.ler(sha)) in nuvem.kv["a:" + r["codigo"]]["valor"]      # noqa: E731
    assert r["fotos_tiradas"] == 3 and not dentro(segredo) and dentro(livre) and versoes.ler(con, site) == doc
    con.execute("UPDATE sites SET fotos_autorizadas_em=? WHERE id=?", (N, site))
    r = publicar(con, site, nuvem)
    assert r["fotos_tiradas"] == 0 and dentro(segredo)


def test_AMO4_e_ajustes_que_faltam(pronto):
    con, site, ident = pronto
    nuvem = Nuvem()
    with pytest.raises(ErroApp) as erro:
        amostra.publicar(con, site, N, acesso=ACESSO, worker="", pedir=nuvem, dormir=lambda _s: None)
    assert erro.value.codigo == "falta_ajuste"
    con.execute("UPDATE empresas SET etapa='nao_contatar' WHERE id=?", (ident,))
    with pytest.raises(ErroApp) as erro:
        publicar(con, site, nuvem)
    assert erro.value.codigo == "nao_contatar" and nuvem.pedidos == [] and linhas(con) == []


def test_AMO5_chave_sem_permissao_diz_o_que_corrigir(pronto):
    con, site, _ = pronto
    with pytest.raises(ErroApp) as erro:
        publicar(con, site, Nuvem(falha=("PUT", "a:"), erro="chave_recusada"))
    assert "Workers KV Storage: Edit" in erro.value.mensagem and "token-inventado" not in erro.value.mensagem and linhas(con) == []


def test_AMO7_AMO8_renovar_mantem_o_endereco(pronto):
    con, site, _ = pronto
    nuvem = Nuvem()
    um, dois = publicar(con, site, nuvem), publicar(con, site, nuvem, agora=DEPOIS)
    assert um["codigo"] == dois["codigo"] and dois["renovou"] and len(linhas(con)) == 1 and linhas(con)[0]["renovacoes"] == 1
    assert nuvem.kv["a:" + um["codigo"]]["expira"] == int(datas.ler(DEPOIS).timestamp()) + 86_400
    vencida = publicar(con, site, nuvem, agora="2027-01-10T10:00:00Z")
    assert vencida["codigo"] == um["codigo"]


def test_tirar_do_ar_apaga_tudo_e_muda_o_proximo_endereco(pronto):
    con, site, _ = pronto
    nuvem = Nuvem()
    r = publicar(con, site, nuvem, foto=foto())
    nuvem.kv["c:" + r["codigo"]] = {"valor": b"7"}
    nuvem.falha = ("DELETE", "a:")
    with pytest.raises(ErroApp):
        amostra.tirar(con, r["id"], DEPOIS, acesso=ACESSO, pedir=nuvem)
    assert linhas(con)[0]["retirada_em"] is None
    nuvem.falha = None
    amostra.tirar(con, r["id"], DEPOIS, acesso=ACESSO, pedir=nuvem)
    assert nuvem.kv == {} and linhas(con)[0]["retirada_em"] == DEPOIS and amostra.atual(con, site) is None
    assert publicar(con, site, nuvem)["codigo"] != r["codigo"]


def test_nao_contatar_tira_a_amostra_e_tenta_de_novo(pronto):
    con, site, ident = pronto
    nuvem = Nuvem()
    publicar(con, site, nuvem)
    assert amostra.tirar_bloqueadas(con, DEPOIS, acesso=ACESSO, pedir=nuvem) == 0
    con.execute("UPDATE empresas SET etapa='nao_contatar' WHERE id=?", (ident,))
    nuvem.falha, nuvem.erro = ("DELETE", "a:"), "sem_internet"
    with pytest.raises(ErroApp):
        amostra.tirar_bloqueadas(con, DEPOIS, acesso=ACESSO, pedir=nuvem)
    nuvem.falha = None
    assert amostra.tirar_bloqueadas(con, DEPOIS, acesso=ACESSO, pedir=nuvem) == 1 and nuvem.kv == {}


def test_link_que_nao_abre_sai_do_ar(pronto):
    con, site, _ = pronto
    nuvem = Nuvem(demora=1000)
    with pytest.raises(ErroApp) as erro:
        publicar(con, site, nuvem, foto=foto())
    assert erro.value.codigo == "nao_abriu" and nuvem.kv == {} and linhas(con) == [] and con.execute("SELECT count(*) FROM eventos_empresa WHERE tipo='amostra'").fetchone()[0] == 0
    nuvem.demora = 0
    r = publicar(con, site, nuvem)
    nuvem.demora = 1000
    with pytest.raises(ErroApp):
        publicar(con, site, nuvem, agora=DEPOIS)
    assert nuvem.kv == {} and linhas(con)[0]["expira_em"] == DEPOIS and linhas(con)[0]["conferida_em"] is None
    nuvem.demora = 0
    assert publicar(con, site, nuvem, agora=DEPOIS)["codigo"] == r["codigo"], "o endereco fica (AMO7)"


def test_sem_conferir_nem_tirar_fica_registrada(pronto):
    con, site, _ = pronto
    with pytest.raises(ErroApp) as erro:
        publicar(con, site, Nuvem(demora=1000, falha=("DELETE", "a:"), erro="sem_internet"))
    assert erro.value.codigo == "nao_abriu" and linhas(con)[0]["conferida_em"] is None and linhas(con)[0]["retirada_em"] is None


def test_E6_aberturas(pronto):
    con, site, _ = pronto
    nuvem = Nuvem()
    r = publicar(con, site, nuvem)
    for valor, esperado in ((b"4", 4), (b"2", 4), (b"<b>", 4), (b"100000", 4), (b"9", 9)):
        nuvem.kv["c:" + r["codigo"]] = {"valor": valor}
        amostra.aberturas(con, DEPOIS, acesso=ACESSO, pedir=nuvem)
        assert linhas(con)[0]["aberturas"] == esperado
    antes = len(nuvem.pedidos)
    amostra.aberturas(con, "2027-01-10T10:00:00Z", acesso=ACESSO, pedir=nuvem)
    assert len(nuvem.pedidos) == antes


def test_site_pesado_e_reduzido(pronto):
    con, site, _ = pronto
    doc = versoes.ler(con, site)
    s = next(s for s in doc["secoes"] if s["tipo"] == "servicos")
    doc = operacoes.aplicar(doc, [{"op": "imagem", "id": i["id"], "sha256": imagens.guardar(con, foto(), "arquivo", N)} for i in s["itens"]] + [{"op": "variante", "id": s["id"], "valor": "vitrine"}])
    cheio = pacote.montar(doc)
    menor = pacote.montar(doc, limite=len(cheio.html) - 1)
    assert not cheio.reduziu and menor.reduziu and len(menor.html) < len(cheio.html)
    with pytest.raises(ErroApp) as erro:
        pacote.montar(doc, limite=50_000)
    assert erro.value.codigo == "amostra_grande"
    assert documento.imagens(pacote.sem_fotos(con, operacoes.aplicar(doc, [{"op": "imagem", "id": s["itens"][0]["id"], "sha256": "e" * 64}]), True)[0]) <= documento.imagens(doc)


def test_fluxo4_foto_sem_ok_da_lugar_a_imagem_de_ia_que_ja_existia(pronto):
    con, site, _ = pronto
    da_ia, segredo = imagens.guardar(con, foto(cor="#11aa22"), "cloudflare", N), imagens.guardar(con, foto(cor="#aa1122"), "foto_empresa", N)
    doc = versoes.ler(con, site)
    por = {s["tipo"]: s["id"] for s in doc["secoes"]}
    poe = lambda sha: [{"op": "imagem", "id": por["capa"], "sha256": sha}, {"op": "fundo", "id": por["chamada"], "tipo": "imagem", "valor": sha}]      # noqa: E731
    versoes.gravar(con, site, operacoes.aplicar(doc, poe(da_ia)), "clique", "", N)
    com_foto = operacoes.aplicar(doc, [*poe(segredo), {"op": "imagem", "id": por["sobre"], "sha256": segredo}])
    versoes.gravar(con, site, com_foto, "clique", "", N)
    limpo, tiradas = pacote.sem_fotos(con, com_foto, False, site)
    s = {x["tipo"]: x for x in limpo["secoes"]}
    assert tiradas == 3 and s["capa"]["imagem"] == s["chamada"]["fundo"]["valor"] == da_ia and s["sobre"]["imagem"] is None
    nuvem = Nuvem()
    pagina = nuvem.kv["a:" + publicar(con, site, nuvem)["codigo"]]["valor"]
    assert base64.b64encode(imagens.ler(da_ia)) in pagina and base64.b64encode(imagens.ler(segredo)) not in pagina
    assert pacote.sem_fotos(con, com_foto, True, site) == (com_foto, 0)
