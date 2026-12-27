"""A janela abre todas as telas, nos dois temas. O Chromium so entra na memoria quando o editor abre."""
import os
import subprocess
import sys

import pytest

from radar2.config import recurso

CODIGO = """
import sys
from pathlib import Path
from PySide6.QtCore import QtMsgType, qInstallMessageHandler
from PySide6.QtGui import QGuiApplication
avisos = []
qInstallMessageHandler(lambda tipo, _c, texto: avisos.append(texto) if tipo != QtMsgType.QtDebugMsg and "propagateSizeHints" not in texto else None)
from radar2.dados import db
from radar2.config import pasta_dados
from radar2.telas.janela import montar, preparar_qt
preparar_qt()
app = QGuiApplication([])
from tests.apoio import povoar
con = db.migrar(pasta_dados() / "dados.db"); povoar(con); con.close()
motor, ponte = montar(app)
raiz = motor.rootObjects()[0]
tema = raiz.property("tema")
from PySide6.QtCore import QObject
for escuro in (False, True):
    tema.escuro = escuro
    for i in range(11):
        raiz.setProperty("atual", i)
        for _ in range(5): app.processEvents()
        item = raiz.findChild(QObject, "tela").property("item")
        assert item is not None and item.property("titulo"), i
        if len(sys.argv) > 1 and i in (1, 3, 5): raiz.grabWindow().save(f"{sys.argv[1]}-{i}-{'escuro' if escuro else 'claro'}.png")
assert not [m for m in sys.modules if "WebEngine" in m]
if Path("/proc/self/maps").exists(): assert "WebEngine" not in Path("/proc/self/maps").read_text()
assert not avisos, avisos
print("ok")
"""


EDITOR = """
import sys, time
from PySide6.QtCore import Q_ARG, QEvent, QMetaObject, QObject, QPoint, Qt, QUrl
from PySide6.QtGui import QGuiApplication, QImage
from PySide6.QtTest import QTest
from radar2.dados import db
from radar2.config import pasta_dados
from radar2.telas.janela import montar, preparar_qt
preparar_qt()
app = QGuiApplication([])
from tests.apoio import N, empresa
from radar2.sites import projetos
con = db.migrar(pasta_dados() / "dados.db")
SITE = projetos.criar(con, empresa(con, nome="Barbearia Exemplo", ramo="Barbearia"), "completo", "barbearia", "cloudflare", N)
con.close()
motor, ponte = montar(app)
raiz = motor.rootObjects()[0]
def ate(condicao, segundos=15):
    fim = time.monotonic() + segundos
    while time.monotonic() < fim:
        app.processEvents()
        if condicao(): return True
        time.sleep(0.01)
    raise AssertionError("demorou")
ponte.editor.abrirSite(SITE)
assert raiz.property("atual") == 11
site = lambda: raiz.findChild(QObject, "site").property("item")
ate(lambda: site() and site().property("title") == "Barbearia Exemplo | Vila Exemplo")
ate(lambda: not site().property("loading"))
cliques, avisos = [], []
ponte.editor.escolhido.connect(cliques.append)
ponte.editor.aviso.connect(avisos.append)
canto = site().mapToScene(site().boundingRect().center()).toPoint()
def clicar():
    QTest.mouseClick(raiz, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(canto.x(), 170))
    for _ in range(30): app.processEvents(); time.sleep(0.01)
    return cliques
ate(clicar)
assert ponte.editor.alvo["id"] == cliques[-1], cliques
def titular(texto): assert ponte.editor.dado("seo", "seo_titulo", texto)
def rolagem():
    "Le a pagina pelo titulo: o script do teste so usa o que a propria tela usa."
    QMetaObject.invokeMethod(site(), "runJavaScript", Q_ARG(str, "document.title = 'y' + Math.round(scrollY) + ' ' + performance.getEntriesByType('navigation').length + ' ' + (window.mesma || 0)"))
    ate(lambda: site().property("title").startswith("y")); return site().property("title")
QMetaObject.invokeMethod(site(), "runJavaScript", Q_ARG(str, "window.mesma = 7; scrollTo({top: 900, behavior: 'instant'})"))
antes = rolagem(); assert antes.startswith("y900") and antes.endswith("7"), antes
titular("<b>Nome novo</b>")
inicio = time.monotonic(); ate(lambda: site().property("title") == "<b>Nome novo</b>"); demora = time.monotonic() - inicio
assert demora < 0.4, f"QUA3: {demora:.2f}s"
assert rolagem() == antes, "recarregou ou perdeu a altura"
# escolher no painel mostra a parte no site
rodape = ponte.editor._doc["secoes"][-1]["id"]; ponte.editor.escolher(rodape); 
ate(lambda: int(rolagem().split()[0][1:]) > 900)
endereco = ponte.editor.endereco
site().setProperty("url", QUrl("https://example.com/"))
for _ in range(50): app.processEvents(); time.sleep(0.01)
assert "example.com" not in site().property("title")
guarda = ponte.editor._perfil.guarda
assert guarda.libera(QUrl(endereco + "previa.js")) and not guarda.libera(QUrl("https://example.com/x.js")) and not guarda.libera(QUrl("file:///etc/passwd")) and not guarda.libera(QUrl(endereco.replace("127.0.0.1", "localhost")))
envio = ponte.envio
prontas = []; envio.fotografar.connect(lambda p: prontas.append(p))
for tipo, largura in (("computador", 1280), ("celular", 390)):
    envio.tirarFoto(tipo); envio.tirarFoto(tipo)
    ate(lambda: not envio.ocupado, 25)
    foto = QImage(prontas[-1]["destino"])
    assert foto.width() == largura and foto.height() >= 800, (avisos, foto.size())
    assert foto.pixelColor(10, 60).name() != foto.pixelColor(10, 700).name(), "foto em branco"
assert len(prontas) == 2, "FOT3: dois cliques, uma foto"
passou = []; envio._conversar = passou.append
envio._ocupado = "x"; envio._pedir_foto("conversa"); ate(lambda: passou, 25)
foto = QImage(str(passou[0])); assert (foto.width(), foto.height()) == (780, 1600) and foto.pixelColor(10, 60).name() != foto.pixelColor(10, 1500).name(), ("imagem da conversa", foto.size())
import os, shutil
if os.environ.get("VER_CONVERSA"): shutil.copy(passou[0], os.environ["VER_CONVERSA"])
enviada = []; envio._enviar = enviada.append
envio._comecar(); ate(lambda: enviada, 25)
foto = QImage(enviada[0]); assert (foto.width(), foto.height()) == (1200, 630) and foto.pixelColor(10, 60).name() != foto.pixelColor(10, 600).name(), "imagem do link"
envio._ocupado = ""
# Prova de que a barreira funciona sozinha: sem CSP, uma imagem de fora so chega quando a barreira e aberta de proposito.
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from radar2.previa import servidor
from radar2.telas import ponte_editor
visitas = []
class Fora(BaseHTTPRequestHandler):
    def do_GET(self): visitas.append(self.path); self.send_response(404); self.end_headers()
    def log_message(self, *_): pass
fora = HTTPServer(("127.0.0.1", 0), Fora)
threading.Thread(target=fora.serve_forever, daemon=True).start()
servidor.CSP, original = "default-src * 'unsafe-inline'", ponte_editor.renderizar
ponte_editor.renderizar = lambda doc, amostra, fim="", **k: original(doc, amostra, f'<img src="http://127.0.0.1:{fora.server_port}/{doc["seo"]["titulo"]}">' + fim, **k)
titular("barrado"); QMetaObject.invokeMethod(site(), "reload")      # a pagina so troca de CSP quando recarrega
ate(lambda: site().property("title") == "barrado" and not site().property("loading"))
for _ in range(50): app.processEvents(); time.sleep(0.01)
assert visitas == [], visitas
guarda.endereco = lambda: "http://127.0.0.1:"
titular("aberto")
ate(lambda: visitas)
raiz.setProperty("atual", 0)
ate(lambda: app.sendPostedEvents(None, QEvent.Type.DeferredDelete) or raiz.findChild(QObject, "site") is None)
ponte.editor.fechar()
del motor
print("ok", flush=True)
"""


def chromium(codigo):
    """Chromium de verdade: mostra, clica, atualiza, fica sem internet, fotografa e nao rola de lado. Precisa de tela (no Linux, xvfb-run)."""
    amb = dict(os.environ)
    if sys.platform != "win32":
        if not os.environ.get("DISPLAY"):
            pytest.skip("sem tela")
        if os.geteuid() == 0:
            amb["QTWEBENGINE_DISABLE_SANDBOX"] = "1"       # so no container de teste; no app nunca
    saida = subprocess.run([sys.executable, "-c", codigo], env=amb, capture_output=True, text=True, timeout=90)
    assert saida.stdout.strip() == "ok", saida.stderr[-2500:]


def test_FOT1_QUA3_site_dentro_do_editor():
    chromium(EDITOR)


def test_telas_sem_navegador(tmp_path):
    # Sem janela, o Qt nao enxerga as fontes do Windows: aponta para as do app.
    amb = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QPA_FONTDIR": str(recurso("telas", "fontes"))}
    foto = [os.environ["RADAR2_FOTO"]] if "RADAR2_FOTO" in os.environ else []
    saida = subprocess.run([sys.executable, "-c", CODIGO, *foto], env=amb, capture_output=True, text=True, timeout=60)
    assert saida.stdout.strip() == "ok", saida.stderr[-2000:]
