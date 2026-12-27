"""Nenhum site rola de lado, do celular pequeno ao monitor grande (SIT6)."""
from tests.test_painel import chromium

LARGURAS = """
import sys, time
from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlComponent, QQmlEngine
from PySide6.QtQuick import QQuickWindow
from radar2.telas.janela import preparar_qt
preparar_qt()
app = QGuiApplication([])
from radar2.config import recurso
from radar2.previa import servidor
from radar2.sites import geracao, operacoes, render
from radar2.telas.site_no_editor import criar_perfil
servidor.CSP = "default-src * 'unsafe-inline' data:"
MEDE = "<script>function m(){document.title='L'+document.documentElement.scrollWidth+'/'+innerWidth}addEventListener('load',m);addEventListener('resize',m)</script>"
motor, janela = QQmlEngine(), QQuickWindow()
janela.resize(1000, 700); janela.show()
peca = QQmlComponent(motor, QUrl.fromLocalFile(str(recurso("telas", "qml", "componentes", "SiteNoEditor.qml"))))
contato = {"whatsapp": "5516900000001", "endereco": "Rua Exemplo do Nome Bem Comprido, 180, Centro", "horarios": [{"dias": "Segunda a sexta", "horas": "8h às 18h"}], "instagram": "exemplo.com.nome.bem.comprido"}
vistos = 0
for visual, nome in (("barbearia", "Barbearia Exemplo"), ("salao", "Salão Inventado"), ("petshop", "Pet Exemplo"), ("lanchonete", "Lanches Modelo"), ("geral", "Superfuncionalidade Inconstitucionalissimamente Comprida")):
    doc = geracao.gerar(geracao.Negocio(nome, geracao.visuais()[visual]["nome"], "Vila Exemplo", "", contato), "sistema", visual, 5)
    capa = next(s for s in doc["secoes"] if s["tipo"] == "capa")
    for desenho in ("dividida", "cheia", "letras", "bloco"):
        d = operacoes.aplicar(doc, [{"op": "variante", "id": capa["id"], "valor": desenho}])
        previa = servidor.Previa(lambda fim, d=d: render.renderizar(d, fim=MEDE))
        perfil = criar_perfil(lambda p=previa: p.endereco, janela)
        tela = peca.createWithInitialProperties({"endereco": previa.endereco + "pronto?foto=1", "profile": perfil, "width": 1920, "height": 700, "parent": janela.contentItem()})
        assert tela, peca.errorString()
        tela.setParentItem(janela.contentItem())
        for largura in (1920, 1366, 768, 390, 320):
            tela.setProperty("width", largura)
            fim = time.monotonic() + 10
            while not tela.property("title").endswith(f"/{largura}") and time.monotonic() < fim: app.processEvents(); time.sleep(0.005)
            assert tela.property("title") == f"L{largura}/{largura}", (visual, desenho, largura, tela.property("title"))
            vistos += 1
        tela.deleteLater(); previa.fechar()
assert vistos == 100
print("ok", flush=True)
import os; os._exit(0)
"""


def test_SIT6_sem_rolagem_lateral():
    chromium(LARGURAS)
