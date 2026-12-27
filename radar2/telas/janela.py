"""Janela do programa, nativa em Qt. O Chromium so entra na tela do editor, em `site_no_editor.py`."""
import sys

from PySide6.QtCore import Property, QCoreApplication, QObject, Qt, Signal, Slot
from PySide6.QtGui import QFont, QFontDatabase, QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

from radar2 import __version__, tarefas
from radar2.busca import servico
from radar2.config import NOME, pasta_dados, recurso
from radar2.dados import copia, db, trabalhos
from radar2.empresas import funil
from radar2.empresas.exclusao import esvaziar_vencidas
from radar2.erros import ErroApp
from radar2.receita.importar import conferir_mes
from radar2.registro import iniciar
from radar2.telas.janela_unica import JanelaUnica
from radar2.telas.ponte import Banco
from radar2.telas.ponte_agenda import PonteAgenda
from radar2.telas.ponte_ajustes import PonteAjustes
from radar2.telas.ponte_buscar import PonteBuscar
from radar2.telas.ponte_conversa import PonteConversa
from radar2.telas.ponte_dados import PonteDados
from radar2.telas.ponte_dinheiro import PonteDinheiro, completar
from radar2.telas.ponte_editor import PonteEditor
from radar2.telas.ponte_empresas import PonteEmpresas
from radar2.telas.ponte_entrega import PonteEntrega
from radar2.telas.ponte_envio import PonteEnvio, cuidar
from radar2.telas.ponte_inicio import PonteInicio
from radar2.telas.ponte_receita import PonteReceita
from radar2.telas.tema import Tema, vestir
from radar2.telas.vigia import Vigia


class App(QObject):
    """O que o QML enxerga. Cada area ganha a sua ponte, como `editor`."""
    aviso = Signal(str, bool)
    confirmacao = Signal(str, str, str, int)

    def __init__(self, pai=None):
        super().__init__(pai)
        self.banco = Banco()
        self._editor, self._empresas, self._ajustes = PonteEditor(self), PonteEmpresas(self), PonteAjustes(self)
        self._buscar, self._inicio = PonteBuscar(self), PonteInicio(self)
        self._envio, self._relogio = PonteEnvio(self), None
        self._agenda, self._conversa = PonteAgenda(self), PonteConversa(self)
        self._dinheiro, self._entrega = PonteDinheiro(self), PonteEntrega(self)
        self._receita, self._dados = PonteReceita(self), PonteDados(self)
        self._desfazer = None
        self._ao_confirmar = None
        self._confirmacao = 0
        self._ajustes.aviso.connect(self.avisar)
        for ponte in (self._ajustes, self._empresas, self._buscar, self._inicio, self._editor, self._envio, self._agenda, self._conversa, self._dinheiro, self._entrega, self._receita, self._dados):
            ponte.falhou.connect(lambda _codigo, mensagem: self.avisar(mensagem))
        self._empresas.mudou.connect(self._inicio.atualizar)
        self._empresas.mudou.connect(self._agenda.mudou)
        self._empresas.mudou.connect(self._dinheiro.mudou)
        self._empresas.mudou.connect(self._dados.mudou)
        self._dados.apagou.connect(self._empresas.atualizar)

    def avisar(self, texto, desfazer=None):
        self._desfazer = desfazer
        self.aviso.emit(texto, desfazer is not None)

    @Slot()
    def desfazerAviso(self):
        acao, self._desfazer = self._desfazer, None
        self.aviso.emit("", False)
        if acao is not None:
            acao()

    @Slot()
    def dispensarAviso(self):
        self._desfazer = None

    def confirmar(self, titulo, texto, botao, ao_confirmar):
        self._confirmacao += 1
        self._ao_confirmar = ao_confirmar
        self.confirmacao.emit(titulo, texto, botao, self._confirmacao)

    @Slot(int, bool)
    def responderConfirmacao(self, numero, aceita):
        if numero != self._confirmacao:
            return
        acao, self._ao_confirmar = self._ao_confirmar, None
        if aceita and acao is not None:
            acao()

    @Property(str, constant=True)
    def versao(self) -> str:
        return __version__

    @Property(QObject, constant=True)
    def ajustes(self) -> QObject:
        return self._ajustes

    @Property(QObject, constant=True)
    def editor(self) -> QObject:
        return self._editor

    @Property(QObject, constant=True)
    def empresas(self) -> QObject:
        return self._empresas

    @Property(QObject, constant=True)
    def buscar(self) -> QObject:
        return self._buscar

    @Property(QObject, constant=True)
    def inicio(self) -> QObject:
        return self._inicio

    @Property(QObject, constant=True)
    def envio(self) -> QObject:
        return self._envio

    @Property(QObject, constant=True)
    def agenda(self) -> QObject:
        return self._agenda

    @Property(QObject, constant=True)
    def conversa(self) -> QObject:
        return self._conversa

    @Property(QObject, constant=True)
    def dinheiro(self) -> QObject:
        return self._dinheiro

    @Property(QObject, constant=True)
    def entrega(self) -> QObject:
        return self._entrega

    @Property(QObject, constant=True)
    def receita(self) -> QObject:
        return self._receita

    @Property(QObject, constant=True)
    def dados(self) -> QObject:
        return self._dados

    def cutucar(self) -> None:
        """Mudou algo que o relogio leva para fora: nao espera o proximo minuto."""
        if self._relogio:
            self._relogio.passar()

    def ligar_relogio(self) -> None:
        """O que o app cuida sozinho enquanto esta aberto, uma vez por minuto."""
        self._relogio = tarefas.Relogio([cuidar, completar, self._agenda.sincronia, conferir_mes, esvaziar_vencidas, self._dados.diaria], self)
        self._relogio.passou.connect(self._envio.atualizar)
        self._relogio.passou.connect(self._agenda.atualizar)
        self._relogio.passou.connect(self._dinheiro.atualizar)
        self._relogio.passou.connect(self._dados.mudou)
        self._relogio.comecar()

    def fechar(self) -> None:
        self._agenda.cancelarLogin()
        if self._relogio:
            self._relogio.parar()
        self._editor.fechar()
        self.banco.fechar()


def preparar_qt() -> None:
    """Antes de criar o app. Deixa o editor carregar o Chromium depois, so se for aberto."""
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)


def _preparar_visual(app: QGuiApplication) -> None:
    app.setWindowIcon(QIcon(str(recurso("telas", "icone.ico"))))
    if QQuickStyle.name() != "Basic":
        QQuickStyle.setStyle("Basic")
    familias = [f for peso in ("Regular", "SemiBold") for f in QFontDatabase.applicationFontFamilies(QFontDatabase.addApplicationFont(str(recurso("telas", "fontes", f"MonaSans-{peso}.ttf"))))]
    if familias:
        fonte = QFont(familias[0])
        fonte.setPixelSize(13)
        app.setFont(fonte)


def montar(app: QGuiApplication) -> tuple[QQmlApplicationEngine, App]:
    _preparar_visual(app)
    motor, ponte, tema = QQmlApplicationEngine(), App(app), Tema(parent=app)
    vestir(app, tema)
    motor.setInitialProperties({"ponte": ponte, "tema": tema})
    motor.load(recurso("telas", "qml", "Principal.qml"))
    return motor, ponte


def executar(app: QGuiApplication) -> int:
    log = iniciar()
    unica = None
    motor = ponte = vigia = None
    try:
        try:
            unica = JanelaUnica()
            if not unica.tentar():
                return 0
            copia.terminar_volta()                    # so aqui o banco troca: ninguem o abriu ainda
            con = db.migrar(pasta_dados() / "dados.db")
            try:
                servico.ao_abrir(con)
                funil.herdar_da_volta(con, db.agora())
                trabalhos.ao_abrir(con, db.agora())     # o que ficou pela metade volta como "parado", para continuar
            finally:
                con.close()
            motor, ponte = montar(app)
            if not motor.rootObjects():
                raise RuntimeError("a tela principal nao carregou")
            raiz = motor.rootObjects()[0]

            def trazer():
                if raiz.visibility() == raiz.Visibility.Minimized:
                    raiz.showNormal()
                raiz.show()
                raiz.raise_()
                raiz.requestActivate()

            unica.chamada.connect(trazer)
            vigia = Vigia(app)
            ponte.ligar_relogio()
        except Exception as erro:
            if isinstance(erro, ErroApp):
                mensagem = erro.mensagem
            else:
                log.exception("erro ao abrir a janela")
                mensagem = "Algo deu errado ao abrir. Feche o Radar e abra de novo. O detalhe está no arquivo registro.log, na pasta dos dados."
            if motor is not None:
                for raiz in motor.rootObjects():
                    raiz.close()
            _preparar_visual(app)
            motor = QQmlApplicationEngine()
            tema = Tema(parent=app, banco=False)
            vestir(app, tema)
            motor.setInitialProperties({"tema": tema, "mensagem": mensagem})
            motor.load(recurso("telas", "qml", "Erro.qml"))
            if motor.rootObjects():
                app.exec()
            return 1
        return app.exec()
    finally:
        if vigia is not None:
            vigia.parar()
        if ponte is not None:
            ponte.fechar()
        del motor
        if unica is not None:
            unica.fechar()


def abrir_painel() -> int:
    preparar_qt()
    app = QGuiApplication(sys.argv[:1])
    app.setApplicationName(NOME)
    return executar(app)
