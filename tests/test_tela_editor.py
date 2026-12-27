"""Editor, lista de sites, janela de criar e modelos, pelo QML de verdade. O Chromium fica de fora aqui: quem prova e test_painel.py."""
from tests.test_janela import ABRE, rodar

# No lugar do Chromium entra um quadro vazio, numa copia das telas. O app nao muda.
COM = """
import shutil, types
copia = pasta_dados() / "telas"
shutil.copytree(janela.recurso("telas", "qml"), copia / "qml")
(copia / "qml" / "componentes" / "SiteNoEditor.qml").write_text("import QtQuick\\nItem { property string endereco; property var profile; property real zoomFactor: 1; signal caiu(); signal carregou(); function runJavaScript(texto, volta) {} }", encoding="utf-8")
original = janela.recurso
janela.recurso = lambda *p: copia.joinpath(*p[1:]) if p[:2] == ("telas", "qml") else original(*p)
sys.modules["radar2.telas.site_no_editor"] = types.SimpleNamespace(criar_perfil=lambda *a: None)
""" + ABRE + """
from tests.apoio import povoar
from radar2.sites import versoes, projetos, documento, operacoes
con = db.abrir(pasta_dados() / "dados.db"); povoar(con)
ed = ponte.editor
falhas = []; ed.falhou.connect(lambda c, m: falhas.append((c, m)))
def cria(empresa=7, modelo="completo", visual="barbearia"):
    assert ed.criar({"empresa": empresa, "modelo": modelo, "visual": visual, "provedor": "cloudflare", "descricao": "", "proprio": 0}); gira(0.2)
def aba(n):
    acha(raiz.contentItem(), "abasEditor").setProperty("atual", n); app.sendPostedEvents(None, QEvent.Type.DeferredDelete); gira(0.2)
def doc(): return versoes.ler(con, ed._id)
def quantas(): return len(versoes.listar(con, ed._id))
def parte(tipo): return next(s for s in ed._doc["secoes"] if s["tipo"] == tipo)
"""
FIM = """
ponte.editor.fechar(); con.close(); del motor
assert not avisos, avisos
print("ok")
"""


def test_criar_pela_janela_e_abrir_da_lista():
    rodar(COM + """
raiz.setProperty("atual", 5); gira(0.2)
ed.comecar(0); gira(0.3)
nova = raiz.findChild(QObject, "novoSite"); assert nova.property("visible")
dentro = nova.property("contentItem")
procura = acha(dentro, "novo-procura"); procura.setProperty("texto", "barbearia"); procura.mexido.emit(); gira(0.1)
acha(dentro, "achada-0").clicked.emit(); gira(0.2)
assert nova.property("title") == "Novo site para Barbearia Exemplo"
acha(dentro, "novo-descricao").setProperty("text", "Corte sem pressa.")
acha(dentro, "novo-criar").acionado.emit(); gira(0.5)
assert not nova.property("visible") and raiz.property("atual") == 11, falhas
assert ed._doc["modelo"] == "completo" and ed._doc["visual"] == "barbearia" and ed.nome == "Barbearia Exemplo" and "Corte sem pressa." in str(ed._doc)
raiz.setProperty("atual", 5); gira(0.3)
assert len(ed.sites) == 1 and ed.sites[0]["situacaoNome"] == "Rascunho"
ed.abrirSite(ed.sites[0]["id"]); gira(0.3); assert raiz.property("atual") == 11
ponte.empresas.escolher(7); assert ponte.empresas.escolhida["temAmostra"] and any(r["texto"] == "Site criado" for r in ponte.empresas.escolhida["registros"])
raiz.setProperty("atual", 0); gira(0.2); ponte.empresas.amostra(7); gira(0.3); assert raiz.property("atual") == 11
ponte.empresas.amostra(1); gira(0.3); assert nova.property("visible") and nova.property("title") == "Novo site para Odonto Exemplo"
""" + FIM)


def test_SIT11_digitar_junta_e_guarda_antes_de_sair():
    rodar(COM + """
cria(); antes = quantas()
raiz.requestActivate(); gira(0.2)
titulo = acha(raiz.contentItem(), "texto-titulo"); titulo.forceActiveFocus(); gira(0.1)
for n in range(1, 6): titulo.setProperty("text", "Novo"[:n] + str(n)); gira(0.05)
assert ed._doc and parte("capa")["campos"]["titulo"]["texto"] == "Novo5" and quantas() == antes, "guardou letra por letra"
assert titulo.property("activeFocus"), "perdeu o cursor"
gira(3.2); assert quantas() == antes + 1 and doc() == ed._doc
titulo.setProperty("text", "Mais um"); gira(0.05); raiz.setProperty("atual", 0); gira(0.2)
assert quantas() == antes + 2 and doc()["secoes"][1]["campos"]["titulo"]["texto"] == "Mais um"
ed.desfazer(); assert doc()["secoes"][1]["campos"]["titulo"]["texto"] == "Novo5"
ed.refazer(); assert doc()["secoes"][1]["campos"]["titulo"]["texto"] == "Mais um"
""" + FIM)


def test_SIT1_SIT2_tudo_pelo_painel():
    rodar(COM + """
from PySide6.QtCore import QPoint
from PySide6.QtQuick import QQuickItem
cria()
raiz.requestActivate(); gira(0.2)
base = raiz.contentItem()
ordem = lambda: [s["tipo"] for s in ed._doc["secoes"]]
serv = parte("servicos")["id"]
ed.escolher(serv); gira(0.2)
assert acha(base, "nomeDoAlvo").property("text") == "Serviços"
antes = ordem(); acha(base, "descer").acionado.emit(); gira(0.1)
assert ordem().index("servicos") == antes.index("servicos") + 1 and ed._alvo == serv
acha(base, "subir").acionado.emit(); gira(0.1); assert ordem() == antes
lista = acha(base, "secoes"); linha = acha(lista, f"secao-{antes.index('servicos')}"); linha.forceActiveFocus(); gira(0.1)
QTest.keyClick(raiz, Qt.Key.Key_Down, Qt.KeyboardModifier.ControlModifier); gira(0.1)
assert ordem().index("servicos") == antes.index("servicos") + 1, "Ctrl+baixo"
QTest.keyClick(raiz, Qt.Key.Key_Up, Qt.KeyboardModifier.ControlModifier); gira(0.1); assert ordem() == antes, "Ctrl+cima"
# arrastar com o mouse, duas casas para baixo
linha = acha(lista, f"secao-{antes.index('servicos')}"); p = linha.mapToScene(linha.boundingRect().center()).toPoint()
E = Qt.MouseButton.LeftButton; nada = Qt.KeyboardModifier.NoModifier
QTest.mousePress(raiz, E, nada, p)
for y in range(0, 61, 6): QTest.mouseMove(raiz, QPoint(p.x(), p.y() + y)); gira(0.02)
QTest.mouseRelease(raiz, E, nada, QPoint(p.x(), p.y() + 60)); gira(0.2)
assert ordem().index("servicos") == antes.index("servicos") + 2, (antes, ordem())
ed.desfazer(); gira(0.1); assert ordem() == antes
for nome in ("esconder", "duplicar"): acha(base, nome).acionado.emit(); gira(0.1)
assert ordem().count("servicos") == 2 and not parte("servicos")["visivel"]
acha(base, "remover").acionado.emit(); gira(0.1); assert ordem().count("servicos") == 1
raiz.findChild(QObject, "tela"); ponte.desfazerAviso(); gira(0.1); assert ordem().count("servicos") == 2
s = parte("servicos"); ed.escolher(s["itens"][0]["id"]); gira(0.2)
acha(base, "conferido").acionado.emit(); gira(0.1); assert parte("servicos")["itens"][0]["exemplo"] is False
assert ed.alvo["item"] in projetos.pendentes(ed._doc), "Conferido abre o proximo exemplo que aparece no site"; ed.escolher(s["itens"][0]["id"]); gira(0.2)
acha(base, "aparencia-nome").acionado.emit(); gira(0.2)
tam = acha(base, "tamanho"); tam.escolhida.emit(28); gira(0.1)
assert parte("servicos")["itens"][0]["nome"]["estilo"] == {"tamanho": 28}
tam.escolhida.emit(0); gira(0.1); assert parte("servicos")["itens"][0]["nome"]["estilo"] == {}
ed.escolher(s["id"]); gira(0.1); n = len(parte("servicos")["itens"])
acha(base, "novoItem").acionado.emit(); gira(0.1); assert len(parte("servicos")["itens"]) == n + 1 and ed.alvo["item"]
ed.porSecao("depoimentos"); gira(0.1); assert ed.alvo["tipo"] == "depoimentos" and ed.alvo["soDigitado"]
capa = parte("capa"); ed.escolher(capa["id"]); gira(0.1)
acha(base, "variante").escolhida.emit("letras"); acha(base, "fundo").escolhida.emit("degrade destaque"); gira(0.1)
assert parte("capa")["variante"] == "letras" and parte("capa")["fundo"] == {"tipo": "degrade", "valor": "destaque"}
b = capa["campos"]["botao"]["id"]
assert ed.fazer({"op": "ligacao", "id": b, "tipo": "https", "valor": "https://exemplo.com.br"}) and not ed.fazer({"op": "ligacao", "id": b, "tipo": "https", "valor": "javascript:1"})
for n in range(4): aba(n)
aba(1); acha(base, "fonteTitulo").escolhida.emit("oswald"); assert ed.tema["fonte_titulo"] == "oswald"
aba(2)
assert acha(base, "dado-whatsapp").property("texto").startswith("(16) 9")
assert ed.dado("contato", "whatsapp", "(16) 90000-0077") and ed._doc["contato"]["whatsapp"] == "5516900000077" and not ed.dado("contato", "whatsapp", "123")
assert ed.dado("contato", "instagram", "@exemplo.oficial") and ed.horarios("Segunda a sexta: 8h às 18h\\nSábado: 8h às 12h") and len(ed._doc["contato"]["horarios"]) == 2 and not ed.horarios("de manhã")
assert ed.dado("seo", "seo_titulo", "Título") and ed.dado("extra", "ga4", "g-abc1234") and not ed.dado("extra", "pixel", "<x>")
ed.escolher("e_naoexiste"); ed.escolher("'); alert(1)//"); assert ed.alvo["id"] == capa["id"]
assert doc() == ed._doc
""" + FIM)


def test_SIT8_aprovar_e_modelo_proprio():
    rodar(COM + """
cria(); html = ed._html(""); assert "Amostra de site" in html
ed.aprovar(True); assert ed.dados["situacao"] == "rascunho" and "exemplo" in falhas[-1][1]
aba(1); faltam = projetos.pendentes(ed._doc); ed.escolher(parte("capa")["id"]); ed.aprovar(True); gira(0.2)
assert ed.alvo["item"] == faltam[0] and ed.alvo["exemplo"] and ed.alvo["nome"] in falhas[-1][1] and acha(raiz.contentItem(), "abasEditor").property("atual") == 0, "Aprovar leva ao primeiro exemplo"
assert sum(s["exemplos"] for s in ed.secoes) == len(faltam)
ed.remover(faltam[0]); assert ed.alvo["item"] == faltam[1], "Remover tambem abre o proximo"
for n in faltam[1:]: assert ed.alvo["item"] == n; ed.conferir(n)
assert not projetos.pendentes(ed._doc)
ed.mudar([{"op": "conferido", "id": i["id"]} for s in ed._doc["secoes"] for i in s["itens"]])
ed.aprovar(True); assert ed.dados["situacao"] == "aprovado" and "Amostra de site" not in ed._html("")
item = parte("servicos"); ed.porItem(item["id"]); ed.digitar({"op": "definir", "id": parte("servicos")["itens"][-1]["nome"]["id"], "valor": "Serviço novo"}); assert "Amostra de site" in ed._html(""), "exemplo novo sem faixa"
assert ed.salvarModelo("Meu") and not ed.salvarModelo("Meu") and not ed.salvarModelo(" ")
raiz.setProperty("atual", 9); gira(0.3)
acha(raiz.contentItem(), f"apagarModelo-{ed.modelosProprios[0]['id']}").acionado.emit(); gira(0.3)
d = raiz.findChild(QObject, "confirmar"); acha(d.property("contentItem"), "sim").acionado.emit(); gira(0.3)
assert ed.modelosProprios == []
""" + FIM)


def test_IA2_IA6_sem_chave_diz_o_que_falta_e_pago_pede_confirmacao():
    rodar(COM + """
from radar2.telas import ponte_editor
cria(); antes = quantas()
ed.gerarImagens("", ""); assert "Cloudflare" in falhas[-1][1], falhas
assert not ed.conversar("deixe o site mais claro") and "Gemini" in falhas[-1][1]
ed.escreverTextos(); assert "Gemini" in falhas[-1][1] and quantas() == antes and not ed.ocupado
ponte_editor.chaves.segredo = lambda nome: "inventada"
pedidos = []
ponte_editor.ia_imagens.do_gemini = lambda con, d, u, agora, *, autorizacao, **k: autorizacao.usar() or pedidos.append(u) or IMG
ponte_editor.ia_imagens.da_cloudflare = lambda con, d, u, agora, **k: pedidos.append("nuvem") or IMG
import io; from PIL import Image
b = io.BytesIO(); Image.effect_noise((400, 300), 30).convert("RGB").save(b, "JPEG"); IMG = b.getvalue()
capa = parte("capa")["id"]
assert ed._pedidos_de_imagem("fundo:" + capa) == [("fundo:" + capa, "fundo", "")], "imagem por IA no fundo da secao"
ed.gerarImagens(capa, "gemini"); assert "teto" in falhas[-1][1] and not pedidos
ajustes.gravar(con, "teto_microdolar", 1_000_000, db.agora())
ed.gerarImagens(capa, "gemini"); gira(0.3); assert not pedidos, "pediu sem confirmar"
d = raiz.findChild(QObject, "confirmar"); assert d.property("visible")
sim = acha(d.property("contentItem"), "sim"); sim.acionado.emit(); sim.acionado.emit(); gira(1.2)
assert pedidos == ["capa"], pedidos
assert parte("capa")["imagem"] and ed._da_imagem(parte("capa")["imagem"])["origem"] == "Imagem ilustrativa"
serv = parte("servicos"); ed.gerarImagens(serv["itens"][0]["id"], "cloudflare"); gira(1.2)
assert pedidos[-1] == "nuvem" and parte("servicos")["itens"][0]["imagem"], "IA3: dois provedores no mesmo site"
itens = parte("servicos")["itens"]; ed.fazer({"op": "conferido", "id": itens[0]["id"]})
ponte_editor.textos.escrever_site = lambda d, p, **k: [{"op": "definir", "id": i["nome"]["id"], "valor": "Da IA"} for i in itens[:2]]
ed.escreverTextos(); gira(0.5)
assert [i["nome"]["texto"] == "Da IA" for i in parte("servicos")["itens"][:2]] == [False, True], "mexeu no que ele conferiu"
assert doc() == ed._doc and not ed.ocupado
# o site mudou enquanto a IA respondia, a resposta e descartada
ponte_editor.textos.conversar = lambda d, p, alvo, **k: time.sleep(0.3) or {"operacoes": [{"op": "seo", "campo": "titulo", "valor": "Da IA"}], "resumo": "Troquei"}
ed.conversar("mude o nome"); ed.dado("seo", "seo_titulo", "Dele"); gira(0.8)
assert doc()["seo"]["titulo"] == "Dele" and "mudou enquanto" in falhas[-1][1] and not ed.ocupado
ed.conversar("mude o nome"); gira(0.8); assert doc()["seo"]["titulo"] == "Da IA"
""" + FIM)
