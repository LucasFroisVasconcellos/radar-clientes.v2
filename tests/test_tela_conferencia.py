"""Comportamento das telas, pelo QML de verdade."""
from tests.test_janela import rodar
from tests.test_tela_buscar import FIM, TELA
from tests.test_tela_editor import COM
from tests.test_tela_editor import FIM as FIM_EDITOR

ALVOS = """
def baixos(raizes):
    fila, vistos, ruins = list(raizes), set(), []
    while fila:
        no = fila.pop()
        if no in vistos: continue
        vistos.add(no)
        if no.inherits("QQuickAbstractButton") and no.property("visible") and 0 < no.property("height") < 32:
            ruins.append((no.objectName() or no.property("text"), no.property("height")))
        fila += no.children() + (no.childItems() if hasattr(no, "childItems") else [])
    return ruins
"""


def test_todo_alvo_de_clique_tem_32_px():
    rodar(TELA + ALVOS + """
povoar(ponte.banco.con)
for i in range(11):
    abre(i); assert not baixos([raiz.contentItem()]), (i, baixos([raiz.contentItem()]))
abre(1); ponte.empresas.escolher(1); ponte.empresas.criarNota("Uma nota"); gira(0.1)
ficha = next(x for x in tela().childItems() if x.property("extra") is not None)
ficha.setProperty("extra", "Notas"); raiz.findChildren(QObject)
for a in range(5):
    acha(ficha, "proximoPasso"); [x.setProperty("atual", a) for x in ficha.childItems() if x.property("nomes") is not None]; gira(0.15)
    assert not baixos([ficha]), (a, baixos([ficha]))
""" + FIM)


def test_todo_alvo_do_editor_tem_32_px():
    rodar(COM + ALVOS + """
cria(); capa, servicos = parte("capa"), parte("servicos")
for ident in (capa["id"], servicos["id"], servicos["itens"][0]["id"]):
    ed.escolher(ident); gira(0.2); assert not baixos([raiz.contentItem()]), baixos([raiz.contentItem()])
acha(raiz.contentItem(), "aparencia-nome").acionado.emit(); gira(0.2); assert not baixos([raiz.contentItem()]), baixos([raiz.contentItem()])
for n in (1, 2, 3): aba(n); assert not baixos([raiz.contentItem()]), (n, baixos([raiz.contentItem()]))
""" + FIM_EDITOR)


def test_ctrl_f_procura_e_ctrl_z_desfaz_fora_do_editor():
    rodar(TELA + """
from PySide6.QtCore import QCoreApplication, QEvent
povoar(ponte.banco.con); raiz.requestActivate()
def tecla(t): QTest.keyClick(raiz, t, Qt.KeyboardModifier.ControlModifier); gira(0.2)
for i in (1, 3):
    abre(i); QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete); tecla(Qt.Key.Key_F); assert acha(tela(), "procurar").property("activeFocus"), i
etapa = lambda: ponte.banco.con.execute("SELECT etapa FROM empresas WHERE id=1").fetchone()[0]
# tela nova: com o cursor num campo, Ctrl+Z e do texto
abre(0); abre(3); QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete); antes = etapa(); nova = "abordado" if antes == "follow_up" else "follow_up"
ponte.empresas.mudarEtapa(1, nova); gira(0.2); assert etapa() == nova, (antes, etapa())
tecla(Qt.Key.Key_Z); assert etapa() == antes
tecla(Qt.Key.Key_Z); assert etapa() == antes, "desfez duas vezes"
""" + FIM)


def test_funil_e_lista_filtram_por_situacao_e_nota():
    rodar(TELA + """
povoar(ponte.banco.con)
def filtros():
    fila, achados = [tela()], {}
    while fila:
        no = fila.pop()
        if no.property("campo") and no.inherits("QQuickComboBox"): achados[no.property("campo")] = no
        fila += no.childItems()
    return achados
for i in (1, 3):
    abre(i); f = filtros(); assert {"situacao", "nota_minima"} <= set(f), (i, list(f))
    m = f["situacao"].property("model"); m = m.toVariant() if hasattr(m, "toVariant") else m
    assert set(analise.SITUACOES) <= {x["id"] for x in m}, i
raiz.setProperty("width", 1100); raiz.setProperty("height", 680); gira(0.3)
fim = max(x.property("x") + x.property("width") for x in filtros().values()) + 16
assert fim <= tela().property("width"), (fim, tela().property("width"))
ponte.empresas.filtrar("nota_minima", 75); gira(0.1)
assert ponte.empresas.total == ponte.banco.con.execute("SELECT count(*) FROM empresas WHERE no_funil=1 AND pontuacao>=75").fetchone()[0]
""" + FIM)


def test_inicio_mostra_a_cota_das_imagens():
    rodar(TELA + """
from radar2.ia import uso
from radar2.dados import db as banco
povoar(ponte.banco.con); abre(0)
assert "imagens" in texto("cotaImagens"), texto("cotaImagens")
uso.somar(ponte.banco.con, "cloudflare", banco.agora(), unidades=10000); ponte.inicio.atualizar(); gira(0.1)
assert "Volta às 21h" in texto("cotaImagens")
""" + FIM)


def test_versoes_mostram_miniatura_so_quando_ha_foto():
    rodar(COM + """
import io
from PIL import Image
env = ponte.envio; pedidos = []; env.fotografar.connect(lambda p: pedidos.append(p))
cria(); aba(3); assert all(not v["miniatura"] for v in ed.versoes)
primeira = ed.versoes[0]["numero"]
env.tirarFoto("computador"); Image.new("RGB", (1280, 5000), "#224466").save(pedidos[-1]["destino"]); env.fotografada(True, False)
fim = time.monotonic() + 8
while not any(v["miniatura"] for v in ed.versoes) and time.monotonic() < fim: gira(0.05)
ed.fazer({"op": "tema", "campo": "raio", "valor": 4}); gira(0.3)
com = {v["numero"]: v["miniatura"] for v in ed.versoes}
assert com[primeira].startswith("file:") and not com[max(com)], com
fila, imagens_vistas = [acha(raiz.contentItem(), "versoes")], []
while fila:
    no = fila.pop()
    if no.objectName() == "miniatura" and no.property("visible"): imagens_vistas.append(no)
    fila += no.childItems()
assert len(imagens_vistas) == 1
from radar2.empresas import exclusao
assert len(list((pasta_dados() / "fotos").glob(f"site-{ed._id}-v*"))) == 1
""" + FIM_EDITOR)


def test_lista_estreita_esconde_cidade_e_depois_ramo():
    rodar(TELA + """
povoar(ponte.banco.con); abre(1); largura = tela().property("width")
vistas = []
for w in range(1500, 300, -20):
    tela().setProperty("width", w)
    vistas.append((tela().property("temCidade"), tela().property("temRamo")))
    if acha(raiz.contentItem(), "listaEmpresas").property("width") >= 508: assert tela().property("larguraNome") >= 130, (w, tela().property("larguraNome"))
assert [v for i, v in enumerate(vistas) if not i or v != vistas[i - 1]] == [(True, True), (False, True), (False, False)], vistas
""" + FIM)


def test_ficha_mostra_de_onde_veio_cada_dado():
    rodar(TELA + """
povoar(ponte.banco.con); abre(1); ponte.empresas.escolher(1); gira(0.3)
assert texto("origens") and ":" in texto("origens"), texto("origens")
ponte.empresas.editar(ponte.empresas.escolhida["versao"], {"endereco": "Rua Nova, 1"}); gira(0.2)
assert "nota no Google" in texto("origens"), texto("origens")
assert "digitado por você, hoje" in texto("origens").lower() and "endereço" in texto("origens").lower(), texto("origens")
""" + FIM)


def test_continuar_aparece_em_todo_trabalho_longo():
    rodar(COM + """
from radar2.dados import ajustes, trabalhos
from radar2.telas import ponte_editor
cria(); a = db.agora(); capa = parte("capa")["id"]; serv = parte("servicos")["itens"][0]["id"]
def parou(tipo, progresso):
    t = trabalhos.comecar(con, tipo, a); trabalhos.anotar(con, t, progresso, a); trabalhos.ao_abrir(con, a)
parou("imagens", {"site": ed._id + 1, "provedor": "cloudflare", "lugares": [capa], "feitas": 0, "total": 1, "prontas": []}); ed.mudou.emit(); assert not ed.imagensParadas, "e de outro site"
parou("imagens", {"site": ed._id, "provedor": "cloudflare", "lugares": [capa, serv], "feitas": 1, "total": 2, "prontas": []}); ed.mudou.emit(); gira(0.1)
assert acha(raiz.contentItem(), "continuarImagens").isVisible() and "1 de 2" in ed.imagensParadas
import io; from PIL import Image
b = io.BytesIO(); Image.effect_noise((400, 300), 30).convert("RGB").save(b, "JPEG"); IMG = b.getvalue(); usos = []
ponte_editor.chaves.segredo = lambda nome: "inventada"; ponte_editor.ia_imagens.da_cloudflare = lambda con, d, u, agora, **k: usos.append(u) or IMG
acha(raiz.contentItem(), "continuarImagens").acionado.emit(); fim = time.monotonic() + 8
while (ed.ocupado or len(usos) < 2) and time.monotonic() < fim: gira(0.05)
assert len(usos) == 2 and parte("capa")["imagem"] and not ed.imagensParadas, (usos, falhas)
env = ponte.envio; assert not env.publicacaoParada; parou("amostra", {"site": ed._id}); env.mudou.emit()
jan = raiz.findChild(QObject, "enviarSite"); jan.setProperty("visible", True); gira(0.3); assert env.publicacaoParada and acha(jan.property("contentItem"), "continuarPublicar").isVisible(); jan.setProperty("visible", False)
gd = ponte.dados; destino = pasta_dados().parent / "Cópias"; destino.mkdir(); ajustes.gravar(con, "pasta_copia", str(destino), a); parou("copia", {"feitos": 1, "total": 9}); gd.mudou.emit()
raiz.setProperty("atual", next(i for i, t in enumerate(raiz.property("menu").toVariant() if hasattr(raiz.property("menu"), "toVariant") else raiz.property("menu")) if t["arquivo"] == "Ajustes")); gira(0.3)
acha(raiz.contentItem(), "abasAjustes").setProperty("atual", 2); gira(0.3); assert gd.copiaParada and acha(raiz.contentItem(), "continuarCopia").isVisible()
acha(raiz.contentItem(), "continuarCopia").acionado.emit(); fim = time.monotonic() + 8
while gd.ocupado and time.monotonic() < fim: gira(0.05)
assert len(list(destino.iterdir())) == 1 and not gd.copiaParada
""" + FIM_EDITOR)


NASCER = """
import io; from PIL import Image
from radar2.sites import documento
from radar2.telas import ponte_editor as pe
b = io.BytesIO(); Image.effect_noise((400, 300), 30).convert("RGB").save(b, "JPEG"); IMG = b.getvalue()
usos, escritos, avisos_ = [], [], []; ed.aviso.connect(lambda t: avisos_.append(t))
def ligar(*servicos):
    pe.chaves.situacao = lambda: set(servicos); pe.chaves.segredo = lambda nome: "inventada"
pedidas = []
def pinta(con, d, u, agora, **k): usos.append(u); pedidas.append(d.split(",")[0]); return IMG
def escreve(doc, pedido, **k): escritos.append(1); return [{"op": "definir", "id": next(s for s in doc["secoes"] if s["tipo"] == "capa")["campos"]["titulo"]["id"], "valor": "Titulo da IA"}]
ditas = []; pe.cenas.escrever = lambda pedidos, ramo, **k: ditas.append(len(pedidos)) or {p[0]: f"cena {n}" for n, p in enumerate(pedidos)}
pe.ia_imagens.da_cloudflare = pinta; pe.textos.escrever_site = escreve
def acaba():
    fim = time.monotonic() + 15; gira(0.2)
    while ed.ocupado and time.monotonic() < fim: gira(0.05)
"""


def test_site_novo_ja_nasce_com_textos_e_todas_as_imagens():
    """Criar o site chama a IA de texto e depois gera as imagens no servico escolhido."""
    rodar(COM + NASCER + """
ligar("gemini", "cloudflare"); cria(); acaba()
assert escritos == [1] and parte("capa")["campos"]["titulo"]["texto"] == "Titulo da IA", (escritos, falhas)
servicos = documento.itens_visiveis(parte("servicos"))
assert parte("capa")["imagem"] and len(servicos) >= 4 and all(i["imagem"] for i in servicos), usos
assert not ed._pedidos_de_imagem("") and len(usos) >= 5
assert ditas == [len(usos)] and len(set(pedidas)) == len(usos) and all(d.startswith("cena") for d in pedidas), "I7: uma cena do Gemini para cada imagem"
assert "parecidas" not in avisos_[-1], avisos_
ligar("cloudflare"); cria(); acaba(); assert len(ditas) == 1 and "parecidas" in avisos_[-1] and "Gemini" in avisos_[-1], "sem o Gemini, avisa"
""" + FIM_EDITOR)


def test_site_novo_sem_chave_nasce_pronto_e_diz_o_que_falta():
    rodar(COM + NASCER + """
pe.chaves.situacao = lambda: set(); cria(); acaba()
assert not usos and not escritos and not falhas and "Ajustes" in avisos_[-1], (falhas, avisos_)
""" + FIM_EDITOR)


def test_cota_no_meio_oferece_o_outro_servico():
    rodar(COM + NASCER + """
from radar2.erros import ErroApp
def acabou(*a, **k):
    if usos: raise ErroApp("cota", "A cota acabou.")
    return pinta(*a, **k)
ligar("cloudflare"); pe.ia_imagens.da_cloudflare = acabou; cria(); acaba()
assert len(usos) == 1 and "A cota acabou." in avisos_[-1] and "Gemini" in avisos_[-1], avisos_
""" + FIM_EDITOR)


def test_servicos_em_lista_tambem_ganham_imagem_e_o_botao_de_todas_fica_a_vista():
    rodar(COM + NASCER + """
pe.chaves.situacao = lambda: set(); cria(); acaba(); s = parte("servicos"); ed.fazer({"op": "variante", "id": s["id"], "valor": "lista"})
assert {i["id"] for i in documento.itens_visiveis(parte("servicos"))} <= {p[0] for p in ed._pedidos_de_imagem("")}
ligar("cloudflare"); ed.escolher(parte("capa")["id"]); gira(0.3); no = acha(raiz.contentItem(), "gerarTodas"); assert no and no.isVisible() and no.property("enabled")
no.acionado.emit(); acaba(); assert not ed._pedidos_de_imagem("") and len(usos) >= 5
gira(0.2); no = acha(raiz.contentItem(), "gerarTodas"); assert not no.isVisible(), "nao falta mais nenhuma"
""" + FIM_EDITOR)


def test_fluxo3_pergunta_de_volta_e_disco_cheio_na_tela():
    rodar(COM + NASCER + """
from radar2.erros import ErroApp
ligar("cloudflare"); cria(); acaba(); antes = quantas(); titulo = parte("capa")["campos"]["titulo"]["id"]
pe.textos.conversar = lambda d, p, alvo, **k: {"operacoes": [], "resumo": "", "pergunta": "Qual cor voce quer?"}
ed.conversar("deixe daquele jeito"); acaba()
assert quantas() == antes and not falhas and ed.conversa[-1] == {"minha": False, "texto": "Qual cor voce quer?"}, (falhas, ed.conversa)
certo = pe.versoes.gravar
def cheio(*a, **k): raise ErroApp("sem_espaco", "O disco está cheio.")
pe.versoes.gravar = cheio; ed.definirTexto(titulo, "Digitado"); ed._relogio.timeout.emit()
assert "cheio" in falhas[-1][1] and quantas() == antes
pe.versoes.gravar = certo; ed.guardar_ja(); assert quantas() == antes + 1 and parte("capa")["campos"]["titulo"]["texto"] == "Digitado"
falhas.clear()
""" + FIM_EDITOR)


def test_S11_varias_fotos_da_empresa_de_uma_vez():
    rodar(COM + NASCER + """
from pathlib import Path
from PySide6.QtCore import QUrl
from radar2.sites import pacote
ligar("cloudflare"); cria(); acaba(); antes = quantas(); da_ia = parte("capa")["imagem"]; serv = [i["imagem"] for i in parte("servicos")["itens"]]
pasta = Path(pasta_dados()); urls = []
for n in range(5):
    a = pasta / f"foto{n}.jpg"; Image.new("RGB", (300, 200), (40 * n, 90, 10)).save(a); urls.append(QUrl.fromLocalFile(str(a)))
ruim = pasta / "ruim.jpg"; ruim.write_bytes(b"nao e foto"); urls.append(QUrl.fromLocalFile(str(ruim)))
ed.porFotos(urls); acaba(); com = [i for i in parte("galeria")["itens"] if i["imagem"]]
nas_secoes = 1 + (parte("sobre")["variante"] == "lado")
assert quantas() == antes + 1 and len(com) == 5 - nas_secoes and not any(i["exemplo"] for i in com), "uma versao so"
assert ed._da_imagem(parte("capa")["imagem"])["origem"] == "Foto da empresa" and [i["imagem"] for i in parte("servicos")["itens"]] == serv, "servico nao muda"
assert "5 fotos" in avisos_[-1] and "De fora: 1" in avisos_[-1] and "ok do dono" in avisos_[-1], avisos_
limpo, tiradas = pacote.sem_fotos(con, ed._doc, False, ed._id)
assert tiradas == 5 and next(s for s in limpo["secoes"] if s["tipo"] == "capa")["imagem"] == da_ia, "sem o ok, volta a da IA (E5)"
capa = parte("capa")["imagem"]; ed.porFotos(urls[:2]); acaba(); assert quantas() == antes + 1 and parte("capa")["imagem"] == capa and "Nenhuma foto nova" in avisos_[-1]
aba(1); assert acha(raiz.contentItem(), "variasFotos") and not falhas, falhas
""" + FIM_EDITOR)


def test_B9_foto_do_google_entra_na_capa_ao_criar_o_site():
    rodar(COM + NASCER + """
from radar2.erros import ErroApp
from radar2.rede import Resposta
from radar2.sites import fotos, imagens, pacote
pedidos = []; b2 = io.BytesIO(); Image.new("RGB", (640, 480), "#884422").save(b2, "JPEG")
certa = fotos.do_google
fotos.do_google = lambda con, url, agora: certa(con, url, agora, pedir=lambda m, u, **k: pedidos.append((m, u)) or Resposta(200, {}, b2.getvalue()))
con.execute("UPDATE empresas SET foto_google='https://lh3.googleusercontent.com/p/abc=w400-h300-k-no' WHERE id=7")
ligar("cloudflare"); cria(); acaba(); acaba()
assert pedidos == [("GET", "https://lh3.googleusercontent.com/p/abc=w1600")] and imagens.origem(con, parte("capa")["imagem"]) == "foto_empresa", (pedidos, falhas)
limpo, _ = pacote.sem_fotos(con, ed._doc, False, ed._id); na_capa = next(s for s in limpo["secoes"] if s["tipo"] == "capa")["imagem"]
assert na_capa and imagens.origem(con, na_capa) == "cloudflare", "sem o ok do dono vai a de IA"
pe.chaves.situacao = lambda: set(); cria(); acaba(); assert len(pedidos) == 2 and parte("capa")["imagem"], "sem chave de IA a foto entra do mesmo jeito"
aba(1); assert acha(raiz.contentItem(), "fotoGoogle").isVisible()
def cai(*a): raise ErroApp("sem_internet", "Sem internet.")
fotos.do_google = cai; cria(); acaba(); assert falhas == [("sem_internet", "Sem internet.")] and ed._doc and not ed.ocupado
falhas.clear(); con.execute("UPDATE empresas SET foto_google=NULL WHERE id=7"); cria(); acaba(); assert not ed.temFotoGoogle and not falhas
""" + FIM_EDITOR)
