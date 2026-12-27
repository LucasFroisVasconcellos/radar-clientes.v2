"""Pasta do site vendido, aceite de cookies e renovacoes."""
import io
import re

import pytest
from PIL import Image

from radar2.agenda import renovacoes
from radar2.dados import datas
from radar2.erros import ErroApp
from radar2.sites import documento, entrega, imagens, projetos, versoes
from tests.apoio import N, banco, empresa

FORA = re.compile(r"""(?:src|srcset)\s*=\s*["']?\s*(?:https?:)?//|url\(\s*["']?(?:https?:)?//|@import|<link""", re.I)


@pytest.fixture
def con(tmp_path, monkeypatch):
    monkeypatch.setattr(imagens, "_pasta", lambda: tmp_path / "img")
    (tmp_path / "img").mkdir()
    c = banco(tmp_path)
    yield c
    c.close()


def foto(cor="red"):
    saida = io.BytesIO()
    Image.new("RGB", (400, 300), cor).save(saida, "PNG")
    return saida.getvalue()


def gravar(con, site, doc):
    con.execute("UPDATE site_versoes SET conteudo=? WHERE site_id=? AND numero=(SELECT versao_atual FROM sites WHERE id=?)", (__import__("json").dumps(documento.conferir(doc), ensure_ascii=False), site, site))


def site(con, modelo="completo", aprovado=True, **extras):
    e = empresa(con, nome="Barbearia Exemplo & Cia", ramo="Barbearia")
    s = projetos.criar(con, e, modelo, "barbearia", "cloudflare", N)
    doc = versoes.ler(con, s)
    for secao in doc["secoes"]:
        for i in secao["itens"]:
            i["exemplo"] = False
    doc["extras"].update(extras)
    gravar(con, s, doc)
    if aprovado:
        projetos.aprovar(con, s, N)
    return s


def test_lista_a_conferir_segura_a_entrega(con, tmp_path):
    s = site(con, aprovado=False)
    lista = {x["id"]: x for x in entrega.conferir(con, s)}
    assert list(lista) == ["aprovado", "exemplo", "fotos", "contato"]
    assert lista["aprovado"]["ok"] is False and lista["exemplo"]["ok"] and lista["fotos"]["ok"] and lista["contato"]["ok"] is None and "90000" in lista["contato"]["dica"]
    with pytest.raises(ErroApp) as erro:
        entrega.fazer(con, s, tmp_path / "saida", N)
    assert erro.value.codigo == "falta_conferir" and not (tmp_path / "saida").exists() or not any((tmp_path / "saida").iterdir())
    projetos.aprovar(con, s, N)
    sha = imagens.guardar(con, foto(), "foto_empresa", N)
    doc = versoes.ler(con, s)
    next(x for x in doc["secoes"] if x["tipo"] == "capa")["imagem"] = sha
    gravar(con, s, doc)
    assert {x["id"]: x["ok"] for x in entrega.conferir(con, s)}["fotos"] is False
    projetos.autorizar_fotos(con, s, N, True)
    assert {x["id"]: x["ok"] for x in entrega.conferir(con, s)}["fotos"] is True


@pytest.mark.parametrize("modelo", ["completo", "sistema"])
def test_ENT1_ENT2_pasta_inteira_sem_internet_faixa_ou_demonstracao(con, tmp_path, modelo):
    s = site(con, modelo)
    um, dois = imagens.guardar(con, foto(), "arquivo", N), imagens.guardar(con, foto("blue"), "arquivo", N)
    doc = versoes.ler(con, s)
    capa = next(x for x in doc["secoes"] if x["tipo"] == "capa")
    capa["imagem"] = um
    next(x for x in doc["secoes"] if x["tipo"] == "contato")["fundo"] = {"tipo": "imagem", "valor": dois}
    gravar(con, s, doc)
    antes = versoes.ler(con, s)
    p = entrega.fazer(con, s, tmp_path / "saida", N, assinatura="Pessoa Inventada")
    assert p.name == "barbearia-exemplo-cia" and versoes.ler(con, s) == antes
    nomes = {f.relative_to(p).as_posix() for f in p.rglob("*") if f.is_file()}
    assert {"index.html", "animar.js", "LEIA-ME.txt", f"imagens/{um[:12]}.webp", f"imagens/{dois[:12]}.webp"} <= nomes and "aceite.js" not in nomes
    html = (p / "index.html").read_text(encoding="utf-8")
    for proibido in ("Amostra", "ilustrativo", "noindex", "emonstra", "data-demo=", "Radar", "googletagmanager", "fbevents", "data:font", "127.0.0.1"):
        assert proibido not in html, proibido
    assert not FORA.search(html) and "Pessoa Inventada" in html
    for caminho in re.findall(r"""(?:src=|url\()["']?((?:imagens|fontes)/[^"')]+|\w+\.js)""", html):
        assert caminho in nomes, caminho
    ids = set(re.findall(r'id="([^"]+)"', html))
    assert all(alvo in ids for alvo in re.findall(r'href="#([^"]+)"', html))
    assert "Radar" not in (p / "LEIA-ME.txt").read_text(encoding="utf-8")
    assert con.execute("SELECT situacao FROM sites").fetchone()[0] == "entregue"
    marca = p / "dele.txt"
    marca.write_text("dele")
    outra = entrega.fazer(con, s, tmp_path / "saida", N)
    assert outra.name.endswith("-2") and marca.exists() and con.execute("SELECT count(*) FROM sites_entregues").fetchone()[0] == 1
    assert not list((tmp_path / "saida").glob("*.novo"))


def test_falha_no_meio_nao_deixa_pasta(con, tmp_path, monkeypatch):
    s = site(con)
    monkeypatch.setattr(entrega.render, "renderizar", lambda *a, **k: (_ for _ in ()).throw(OSError("disco cheio")))
    with pytest.raises(ErroApp) as erro:
        entrega.fazer(con, s, tmp_path / "saida", N)
    assert erro.value.codigo == "entrega_falhou" and not list((tmp_path / "saida").glob("*"))
    assert con.execute("SELECT situacao FROM sites").fetchone()[0] == "aprovado"


def test_ENT3_medicao_so_com_aceite(con, tmp_path):
    s = site(con, pixel="123456789012", ga4="G-ABC1234")
    p = entrega.fazer(con, s, tmp_path / "saida", N)
    html, js = (p / "index.html").read_text(encoding="utf-8"), (p / "aceite.js").read_text(encoding="utf-8")
    assert 'data-pixel="123456789012"' in html and 'data-ga4="G-ABC1234"' in html and "googletagmanager" not in html and "facebook" not in html and not FORA.search(html)
    assert "Recusar" in js and "Aceitar" in js and "innerHTML" not in js and "localStorage" in js


def test_renovacoes_avisam_30_e_7_dias_antes(con, tmp_path):
    s = site(con)
    dados = {"dominio": "exemplo-inventado.com.br", "hospedagem": "Hospedagem X", "renova_hospedagem": None}
    longe, perto = (datas.dia(datas.mais_dias(N, n)).isoformat() for n in (100, 20))
    with pytest.raises(ErroApp):
        renovacoes.gravar(con, s, N, renova_dominio=longe, **dados)
    entrega.fazer(con, s, tmp_path / "saida", N)
    for _ in range(2):
        renovacoes.gravar(con, s, N, renova_dominio=longe, **dados)
    abertos = "SELECT * FROM compromissos WHERE tipo='renovacao' AND situacao='aberto' ORDER BY inicio"
    linhas = con.execute(abertos).fetchall()
    assert [(datas.dia(x["inicio"]) - datas.dia(N)).days for x in linhas] == [70, 93] and all(x["inicio"].endswith("T12:00:00Z") for x in linhas) and "domínio" in linhas[0]["titulo"]
    renovacoes.gravar(con, s, N, renova_dominio=perto, **dados)
    assert len(con.execute(abertos).fetchall()) == 1
    renovacoes.gravar(con, s, N, renova_dominio=longe, **dados)
    assert len(con.execute(abertos).fetchall()) == 2 and renovacoes.ler(con, s)["renova_dominio"] == longe
    for errado in ({"dominio": "https://x.com"}, {"dominio": "a b.com"}, {"hospedagem": "x" * 81}):
        with pytest.raises(ErroApp):
            renovacoes.gravar(con, s, N, renova_dominio=longe, **{**dados, **errado})
    with pytest.raises(ErroApp):
        renovacoes.gravar(con, s, N, renova_dominio="31/02/2027", **dados)


NAVEGADOR = """
import sys, time
from pathlib import Path
from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineUrlRequestInterceptor
app = QGuiApplication([])
pedidos = []
class Barra(QWebEngineUrlRequestInterceptor):
    def interceptRequest(self, info):
        u = info.requestUrl()
        if u.scheme() != "file" and u.host() != "127.0.0.1": pedidos.append(u.toString()); info.block(True)
perfil = QWebEngineProfile(); barra = Barra(); perfil.setUrlRequestInterceptor(barra)
pagina = QWebEnginePage(perfil)
def ate(como, s=15):
    fim = time.monotonic() + s
    while time.monotonic() < fim:
        app.processEvents()
        if como(): return
        time.sleep(0.01)
    raise AssertionError("demorou")
def gira(s):
    fim = time.monotonic() + s
    while time.monotonic() < fim: app.processEvents(); time.sleep(0.01)
def js(texto):
    volta = []; pagina.runJavaScript(texto, 0, volta.append); ate(lambda: volta); return volta[0]
prontas = []; pagina.loadFinished.connect(prontas.append)
pagina.load(QUrl.fromLocalFile(sys.argv[1])); ate(lambda: prontas); assert prontas[0]; gira(0.5)
js("Array.from(document.images).forEach(i => { i.loading = 'eager' })")
ate(lambda: js("Array.from(document.images).every(i => i.complete)"))
fotos = js("Array.from(document.images).map(i => i.getAttribute('src') + ' ' + i.naturalWidth).join('|')")
assert fotos and all(int(f.split()[1]) > 0 for f in fotos.split("|")), fotos
js("window.letras = 0; document.fonts.ready.then(() => { window.letras = Array.from(document.fonts).filter(f => f.status === 'loaded').length })"); gira(0.5)
assert js("window.letras") >= 1, "fonte nao carregou"
botao = lambda nome: js(f"(() => {{ const b = Array.from(document.querySelectorAll('button')).find(b => b.textContent === '{nome}'); if (!b) return false; b.click(); return true }})()")
assert pedidos == [], pedidos
if len(sys.argv) > 2:
    import functools, http.server, threading
    class Quieto(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    casa = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quieto, directory=str(Path(sys.argv[1]).parent)))
    threading.Thread(target=casa.serve_forever, daemon=True).start()
    prontas.clear(); pagina.load(QUrl(f"http://127.0.0.1:{casa.server_port}/")); ate(lambda: prontas); gira(0.5); assert pedidos == [], pedidos
    assert js("!!document.querySelector('[role=region][aria-label=\\"Aviso de cookies\\"]')")
    tamanhos = js("Array.from(document.querySelectorAll('[role=region] button')).map(b => [b.offsetWidth, b.offsetHeight, getComputedStyle(b).backgroundColor].join()).join('|')").split('|')
    assert len(tamanhos) == 2 and tamanhos[0] == tamanhos[1], tamanhos
    assert botao("Recusar"); gira(0.5); assert pedidos == [] and not js("!!document.querySelector('[role=region][aria-label=\\"Aviso de cookies\\"]')")
    assert botao("Cookies"); assert botao("Aceitar"); ate(lambda: len(pedidos) >= 2)
    assert {QUrl(p).host() for p in pedidos} == {"www.googletagmanager.com", "connect.facebook.net"}, pedidos
    assert botao("Cookies"); prontas.clear(); assert botao("Recusar"); ate(lambda: prontas); pedidos.clear(); gira(0.7); assert pedidos == []
else:
    assert not js("!!document.querySelector('[role=region][aria-label=\\"Aviso de cookies\\"]')")
print("ok", flush=True)
import os; os._exit(0)
"""


@pytest.mark.pc
@pytest.mark.parametrize("medir", [False, True])
def test_ENT1_ENT3_no_chromium_de_verdade(con, tmp_path, medir):
    import os
    import subprocess
    import sys
    s = site(con, **({"pixel": "123456789012", "ga4": "G-ABC1234"} if medir else {}))
    doc = versoes.ler(con, s)
    next(x for x in doc["secoes"] if x["tipo"] == "capa")["imagem"] = imagens.guardar(con, foto(), "arquivo", N)
    gravar(con, s, doc)
    p = entrega.fazer(con, s, tmp_path / "saida", N)
    r = subprocess.run([sys.executable, "-c", NAVEGADOR, str(p / "index.html"), *(["medir"] if medir else [])], env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "PYTHONUTF8": "1"}, capture_output=True, text=True, encoding="utf-8", timeout=90)
    assert r.stdout.strip().endswith("ok"), r.stdout[-500:] + r.stderr[-1500:]
