"""Tela de Ajustes: abas, guardar chave, limites e aparencia. Tudo pelo QML de verdade, sem janela."""
import sys

import pytest

from tests.test_janela import ABRE, rodar

ACHA = ABRE + """
raiz.setProperty("atual", 10); gira(0.3)
tela = raiz.findChild(QObject, "tela").property("item")
"""


def test_abas_da_tela():
    rodar(ACHA + """
abas = acha(tela, "abasAjustes")
assert list(abas.property("nomes").toVariant() if hasattr(abas.property("nomes"), "toVariant") else abas.property("nomes")) == ["Chaves", "Limites e serviços", "Dados", "Aparência", "Sobre"]
for i in range(5): abas.setProperty("atual", i); gira(0.1)
del motor
assert not avisos, avisos
print("ok")
""")


@pytest.mark.skipif(sys.platform != "win32", reason="a cifra das chaves so existe no Windows")
def test_JAN7_campo_fica_vazio_depois_de_guardar():
    rodar(ACHA + """
campo = acha(tela, "campo-serper-chave")
campo.setProperty("text", "serper-inventada-123456"); visto = campo.property("displayText")
assert len(visto) == 23 and len(set(visto)) == 1, "a chave aparece na tela"
acha(tela, "guardar-serper").acionado.emit(); gira(0.2)
assert campo.property("text") == "" and acha(tela, "situacao-serper").property("text") == "Configurada"
from radar2 import segredos
assert segredos.ler() == {"serper": "serper-inventada-123456"}
acha(tela, "apagar-serper").acionado.emit(); gira(0.3)
d = raiz.findChild(QObject, "confirmar"); assert d.property("visible")
acha(d.property("contentItem"), "sim").acionado.emit(); gira(0.3)
assert segredos.ler() == {} and acha(tela, "situacao-serper").property("text") == "Falta configurar"
del motor
assert not avisos, avisos
print("ok")
""")


def test_I3_teto_comeca_em_zero_e_recusa_valor_errado():
    rodar(ACHA + """
acha(tela, "abasAjustes").setProperty("atual", 1); gira(0.1)
teto = acha(tela, "campo-teto"); assert teto.property("text") == "0,00"
def ler():
    c = db.abrir(pasta_dados() / "dados.db"); v = ajustes.ler(c, "teto_microdolar"); c.close(); return v
teto.setProperty("text", "1,50"); teto.editingFinished.emit(); gira(0.1); assert ler() == 1500000
teto.setProperty("text", "abc"); teto.editingFinished.emit(); gira(0.1); assert ler() == 1500000 and teto.property("text") == "1,50"
del motor
assert not avisos, avisos
print("ok")
""")


def test_sobre_lista_as_licencas():
    rodar(ACHA + """
nomes = {l["nome"] for l in ponte.ajustes.licencas}
assert {"Qt e PySide6", "Chromium (Qt WebEngine)", "Python", "Mona Sans", "Pillow", "qrcode", "google-auth"} <= nomes and all(l["licenca"] for l in ponte.ajustes.licencas)
del motor
print("ok")
""")
