"""Janela: uma por vez, tema guardado, erro na abertura, pecas de estado, ir para qualquer tela."""
import os
import subprocess
import sys
import time

import pytest

COMUM = """
import faulthandler, sys, time
faulthandler.dump_traceback_later(25, exit=True)
from PySide6.QtCore import QEvent, QMetaObject, QObject, Qt, QtMsgType, qInstallMessageHandler
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest
avisos = []
qInstallMessageHandler(lambda tipo, _c, texto: avisos.append(texto) if tipo != QtMsgType.QtDebugMsg and "propagateSizeHints" not in texto else None)
from radar2.config import pasta_dados
from radar2.dados import ajustes, db
from radar2.telas import janela
janela.preparar_qt()
app = QGuiApplication([])
def gira(s=0.15):
    fim = time.monotonic() + s
    while time.monotonic() < fim: app.processEvents(); time.sleep(0.005)
def acha(raiz, nome):
    fila, vistos = [raiz], set()
    while fila:
        no = fila.pop()
        if no in vistos: continue
        vistos.add(no)
        if no.objectName() == nome: return no
        fila += no.children() + (no.childItems() if hasattr(no, "childItems") else [])
"""


def rodar(codigo, **amb):
    assert os.environ.get("RADAR2_DADOS"), "sem isto o teste abriria os dados de verdade"
    from radar2.config import recurso
    ambiente = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QPA_FONTDIR": str(recurso("telas", "fontes")), "PYTHONUTF8": "1", **amb}
    saida = subprocess.run([sys.executable, "-c", COMUM + codigo], env=ambiente, capture_output=True, text=True, encoding="utf-8", timeout=40)
    assert saida.stdout.strip().endswith("ok"), saida.stdout[-800:] + saida.stderr[-2500:]


def test_JAN2_segunda_abertura_chama_a_primeira():
    primeira = """
from radar2.telas.janela_unica import JanelaUnica
unica = JanelaUnica()
assert unica.tentar()
chamadas = []
unica.chamada.connect(lambda: chamadas.append(1))
print("pronta", flush=True)
fim = time.monotonic() + 20
while not chamadas and time.monotonic() < fim: app.processEvents(); time.sleep(0.01)
print("ok" if chamadas else "nao veio", flush=True)
"""
    amb = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
    p = subprocess.Popen([sys.executable, "-c", COMUM + primeira], env=amb, stdout=subprocess.PIPE, text=True)
    assert p.stdout.readline().strip() == "pronta"
    rodar("""
from radar2.telas.janela_unica import JanelaUnica
assert not JanelaUnica().tentar()
print("ok")
""")
    assert p.communicate(timeout=25)[0].strip() == "ok"


def test_JAN2_trava_velha_de_queda_e_retomada():
    codigo = "import os\nfrom radar2.telas.janela_unica import JanelaUnica\nu = JanelaUnica()\nassert u.tentar()\nos._exit(9)"
    amb = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
    assert subprocess.run([sys.executable, "-c", COMUM + codigo], env=amb, timeout=30).returncode == 9
    rodar("from radar2.telas.janela_unica import JanelaUnica\nu = JanelaUnica()\nassert u.tentar()\nprint('ok')")


def test_JAN3_tema_troca_e_fica_guardado():
    base = "db.migrar(pasta_dados() / 'dados.db').close()\nmotor, ponte = janela.montar(app)\nraiz = motor.rootObjects()[0]\ntema = raiz.property('tema')\n"
    rodar(base + "assert not tema.escuro\ncor = tema.cor['fundo']\ntema.escuro = True\nassert tema.cor['fundo'] != cor\ngira()\ndel motor\nprint('ok')")
    rodar(base + "assert tema.escuro\ndel motor\nassert not avisos, avisos\nprint('ok')")


def test_JAN4_banco_mais_novo_explica():
    rodar("""
c = db.migrar(pasta_dados() / "dados.db")
c.execute("INSERT INTO schema_migrations VALUES(99,'x','x','x')")
c.close()
antes = (pasta_dados() / "dados.db").read_bytes()
from PySide6.QtCore import QTimer
vistos = []
def olhar():
    j = [w for w in app.topLevelWindows() if w.objectName() == "janelaErro"]
    vistos.append((j[0].property("mensagem"), acha(j[0].contentItem(), "fecharErro") is not None))
    j[0].close()
QTimer.singleShot(600, olhar)
assert janela.executar(app) == 1
assert "mais nova" in vistos[0][0] and vistos[0][1]
assert (pasta_dados() / "dados.db").read_bytes() == antes
print("ok")
""")


ABRE = "db.migrar(pasta_dados() / 'dados.db').close()\nmotor, ponte = janela.montar(app)\nraiz = motor.rootObjects()[0]\ngira()\n"


def test_estados_da_tela_base():
    """Cinco estados, cada um com o proximo passo. Nada de 'fase N' na tela quando ha mensagem."""
    rodar(ABRE + """
from PySide6.QtQml import QQmlComponent
from radar2.config import recurso
from PySide6.QtCore import QUrl
comp = QQmlComponent(motor, QUrl.fromLocalFile(str(recurso("telas", "qml", "componentes", "TelaBase.qml"))))
t = comp.createWithInitialProperties({"tema": raiz.property("tema"), "ponte": ponte, "titulo": "T", "resumo": "R", "mensagem": "M", "acao": "Agir", "width": 900, "height": 600})
assert t, comp.errorString()
feitos = []
t.acionada.connect(lambda: feitos.append("acao")); t.parar.connect(lambda: feitos.append("parar"))
for estado, visiveis, escondidos in (("vazia", ["acaoEstado"], ["pararEstado", "girando"]), ("carregando", ["pararEstado", "girando"], ["acaoEstado"]), ("erro", ["acaoEstado"], ["pararEstado", "girando"]),
                                     ("sem_internet", ["acaoEstado"], ["pararEstado", "girando"]), ("pronta", [], ["acaoEstado", "pararEstado", "girando"])):
    t.setProperty("podeParar", True); t.setProperty("estado", estado); gira(0.05)
    for n in visiveis: assert acha(t, n).property("visible"), (estado, n)
    for n in escondidos: assert not acha(t, n).property("visible"), (estado, n)
t.setProperty("estado", "erro"); acha(t, "acaoEstado").acionado.emit()
t.setProperty("estado", "carregando"); acha(t, "pararEstado").acionado.emit()
assert feitos == ["acao", "parar"]
del t, motor
assert not avisos, avisos
print("ok")
""")


def test_recado_com_desfazer():
    rodar(ABRE + """
feitos = []
ponte.avisar("Etapa mudada.", lambda: feitos.append(1))
gira()
recado = acha(raiz.contentItem(), "recado")
assert recado.property("texto") == "Etapa mudada." and recado.property("duracao") == 10000
b = acha(recado, "desfazer"); assert b.property("visible")
b.acionado.emit(); gira(); assert feitos == [1] and not recado.property("texto")
b.acionado.emit(); gira(); assert feitos == [1]
ponte.avisar("Guardado."); gira()
assert recado.property("duracao") == 4000 and not b.property("visible")
del motor
assert not avisos, avisos
print("ok")
""")


def test_confirmar_diz_o_que_vai_acontecer():
    """Confirmacao com o nome da acao no botao; Esc cancela; clique duplo confirma uma vez so."""
    rodar(ABRE + """
feitos = []
ponte.confirmar("Publicar a amostra?", "Fica no ar por 1 dia.", "Publicar por 1 dia", lambda: feitos.append(1))
gira(0.3)
d = raiz.findChild(QObject, "confirmar")
assert d.property("visible") and acha(d.property("contentItem"), "sim").property("text") == "Publicar por 1 dia"
sim = acha(d.property("contentItem"), "sim")
sim.acionado.emit(); sim.acionado.emit(); gira(0.3)
assert feitos == [1] and not d.property("visible")
ponte.confirmar("Apagar?", "x", "Apagar de vez", lambda: feitos.append(2)); gira(0.3)
QTest.keyClick(raiz, Qt.Key.Key_Escape); gira(0.3)
assert not d.property("visible") and feitos == [1]
del motor
assert not avisos, avisos
print("ok")
""")


def test_QUA8_ctrl_k_vai_a_qualquer_tela():
    rodar(ABRE + """
QTest.keyClick(raiz, Qt.Key.Key_K, Qt.KeyboardModifier.ControlModifier); gira(0.3)
ir = raiz.findChild(QObject, "irPara"); assert ir.property("visible")
for letra in "cobrancas": QTest.keyClick(raiz, letra)      # sem acento tambem acha
gira(0.1)
QTest.keyClick(raiz, Qt.Key.Key_Return); gira(0.3)
assert raiz.property("menu").toVariant()[raiz.property("atual")]["arquivo"] == "Cobrancas" and not ir.property("visible")
del motor
assert not avisos, avisos
print("ok")
""")


def test_movimento_segue_o_ajuste():
    rodar("""
c = db.migrar(pasta_dados() / "dados.db"); ajustes.gravar(c, "movimento", "nao", db.agora()); c.close()
motor, ponte = janela.montar(app); tema = motor.rootObjects()[0].property("tema")
assert tema.medida["animacao"] == 0 and tema.medida["linha"] == 38
tema.movimento = "sim"; assert tema.medida["animacao"] == 140
del motor
print("ok")
""")


def test_QUA5_vigia_anota_quando_a_tela_trava():
    rodar("""
import logging
from radar2.registro import iniciar
from radar2.telas.vigia import Vigia
iniciar(); v = Vigia(app); gira(0.4); limpo = v.travadas
time.sleep(0.3); gira(0.3)
assert v.travadas == limpo + 1 and v.pior >= 150
assert "tela travou" in (pasta_dados() / "registro.log").read_text(encoding="utf-8")
print("ok")
""")


@pytest.mark.pc
def test_QUA1_abre_em_ate_4_s():
    """Janela de verdade, segunda abertura."""
    for _ in range(2):
        inicio = time.monotonic()
        assert subprocess.run([sys.executable, "-c", COMUM + ABRE + "print('ok')"], timeout=60, capture_output=True).returncode == 0
        tempo = time.monotonic() - inicio
    assert tempo <= 4
