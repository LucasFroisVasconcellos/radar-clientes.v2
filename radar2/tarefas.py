"""Trabalho fora da tela. A tela nunca espera rede, disco grande ou IA."""
import logging
import threading
from copy import deepcopy

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, QTimer, Signal, Slot

from radar2.config import pasta_dados
from radar2.dados import db, trabalhos
from radar2.erros import ErroApp


class _Sinais(QObject):
    pronto = Signal(object)
    falhou = Signal(str, str)


class Tarefa(QRunnable):
    def __init__(self, funcao, *args):
        super().__init__()
        self.funcao, self.args, self.sinais = funcao, args, _Sinais()
        self.setAutoDelete(False)

    @Slot()
    def run(self):
        try:
            resultado = self.funcao(*self.args)
        except ErroApp as erro:
            self.sinais.falhou.emit(erro.codigo, erro.mensagem)
        except Exception:
            logging.getLogger("radar2").exception("tarefa falhou")
            self.sinais.falhou.emit("interno", "Algo deu errado. Tente de novo. O detalhe está no arquivo registro.log, em Ajustes, Sobre, Pasta dos dados.")
        else:
            self.sinais.pronto.emit(resultado)


_vivas: set[Tarefa] = set()


def rodar(funcao, *args, pronto=None, falhou=None) -> Tarefa:
    """Os retornos chegam na thread da tela. `_vivas` impede o coletor de apagar os sinais antes da entrega."""
    tarefa = Tarefa(funcao, *args)
    _vivas.add(tarefa)
    if pronto:
        tarefa.sinais.pronto.connect(pronto)
    if falhou:
        tarefa.sinais.falhou.connect(falhou)
    tarefa.sinais.pronto.connect(lambda *_: _vivas.discard(tarefa))
    tarefa.sinais.falhou.connect(lambda *_: _vivas.discard(tarefa))
    QThreadPool.globalInstance().start(tarefa)
    return tarefa


class _Parada(Exception):
    """Pedido de parada atendido depois de guardar o último passo."""


class _Controle:
    def __init__(self, con, ident, vivo):
        self.con, self.ident, self.vivo = con, ident, vivo
        self.ultimo = {}

    def passo(self, progresso):
        copia = deepcopy(progresso)
        trabalhos.anotar(self.con, self.ident, copia, db.agora())
        self.ultimo = copia
        self.vivo._evento.emit("progresso", deepcopy(copia))
        if self.vivo._parada.is_set():
            raise _Parada() from None


def _erro_do_trabalho(erro):
    if isinstance(erro, ErroApp):
        return erro
    logging.getLogger("radar2").exception("trabalho falhou")
    return ErroApp("interno")


class _TrabalhoLongo(QRunnable):
    def __init__(self, vivo, tipo, funcao, args):
        super().__init__()
        self.setAutoDelete(False)
        self.vivo, self.tipo, self.funcao, self.args = vivo, tipo, funcao, args

    @Slot()
    def run(self):
        con = None
        ident = None
        try:
            con = db.abrir(pasta_dados() / "dados.db")
            ident = trabalhos.comecar(con, self.tipo, db.agora())
            controle = _Controle(con, ident, self.vivo)
            try:
                resultado = self.funcao(controle, *self.args)
            except _Parada:
                estado, evento, resultado, mensagem = "parado", "parou", controle.ultimo, ""
            except Exception as erro:
                falha = _erro_do_trabalho(erro)
                estado, evento = "falhou", "falhou"
                resultado, mensagem = (falha.codigo, falha.mensagem), falha.mensagem
            else:
                estado, evento, mensagem = "feito", "pronto", ""
            trabalhos.terminar(con, ident, estado, mensagem, db.agora())
        except Exception as erro:
            falha = _erro_do_trabalho(erro)
            evento, resultado = "falhou", (falha.codigo, falha.mensagem)
            if con is not None and ident is not None:
                try:
                    trabalhos.terminar(con, ident, "falhou", falha.mensagem, db.agora())
                except Exception:
                    logging.getLogger("radar2").exception("não foi possível guardar a falha do trabalho")
        finally:
            if con is not None:
                con.close()
        self.vivo._evento.emit(evento, resultado)


_longos: set["TrabalhoVivo"] = set()


class TrabalhoVivo(QObject):
    _evento = Signal(str, object)

    def __init__(self, *, progresso=None, pronto=None, falhou=None, parou=None):
        super().__init__()
        self._retornos = {"progresso": progresso, "pronto": pronto, "falhou": falhou, "parou": parou}
        self._parada = threading.Event()
        self._tarefa = None
        # Um único receptor na tela mantém a ordem entre progresso e término.
        self._evento.connect(self._entregar, Qt.ConnectionType.QueuedConnection)

    def parar(self):
        self._parada.set()

    @Slot(str, object)
    def _entregar(self, evento, resultado):
        try:
            retorno = self._retornos[evento]
            if retorno is not None:
                if evento == "falhou":
                    retorno(*resultado)
                else:
                    retorno(resultado)
        finally:
            if evento != "progresso":
                _longos.discard(self)


def rodar_longo(tipo, funcao, *args, progresso=None, pronto=None, falhou=None, parou=None) -> TrabalhoVivo:
    vivo = TrabalhoVivo(progresso=progresso, pronto=pronto, falhou=falhou, parou=parou)
    vivo._tarefa = _TrabalhoLongo(vivo, tipo, funcao, args)
    _longos.add(vivo)
    QThreadPool.globalInstance().start(vivo._tarefa)
    return vivo


class Relogio(QObject):
    passou = Signal()
    intervalo = 60_000

    def __init__(self, itens, pai=None):
        super().__init__(pai)
        self.itens = tuple(itens)
        self.ocupado = False
        self._timer = QTimer(self)
        self._timer.setInterval(self.intervalo)
        self._timer.timeout.connect(self.passar)

    @Slot()
    def comecar(self):
        self.passar()
        self._timer.start()

    @Slot()
    def passar(self):
        if self.ocupado:
            return
        self.ocupado = True
        rodar(self._executar, pronto=self._terminou, falhou=self._falhou)

    def _executar(self):
        con = db.abrir(pasta_dados() / "dados.db")
        try:
            agora = db.agora()
            for item in self.itens:
                try:
                    item(con, agora)
                except Exception:
                    logging.getLogger("radar2").exception("item do relógio falhou")
        finally:
            con.close()

    @Slot(object)
    def _terminou(self, _resultado):
        self.ocupado = False
        self.passou.emit()

    @Slot(str, str)
    def _falhou(self, _codigo, _mensagem):
        self.ocupado = False

    @Slot()
    def parar(self):
        self._timer.stop()
