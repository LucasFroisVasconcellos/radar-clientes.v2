"""Uma instancia por pasta de dados; a segunda apenas pede foco a primeira."""
import ctypes
import hashlib
import os
import sys
import time

from PySide6.QtCore import QLockFile, QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from radar2.config import pasta_dados
from radar2.erros import ErroApp


class JanelaUnica(QObject):
    chamada = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        pasta = pasta_dados().resolve()
        self._nome = "radar2-" + hashlib.sha256(os.path.normcase(str(pasta)).encode("utf-8")).hexdigest()
        self._trava = QLockFile(str(pasta / "radar2.lock"))
        # O tempo de vida nao torna uma instancia ativa obsoleta; o Qt verifica o PID.
        self._trava.setStaleLockTime(0)
        self._servidor = QLocalServer(self)
        self._servidor.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self._servidor.newConnection.connect(self._receber)

    def tentar(self) -> bool:
        if self._trava.isLocked():
            return True
        if not self._trava.tryLock(0):
            if sys.platform == "win32":
                ctypes.windll.user32.AllowSetForegroundWindow(-1)
            fim = time.monotonic() + 2
            cliente = QLocalSocket()
            while time.monotonic() < fim:
                cliente.connectToServer(self._nome)
                restante = max(1, int((fim - time.monotonic()) * 1000))
                if cliente.waitForConnected(min(50, restante)):
                    cliente.disconnectFromServer()
                    return False
                cliente.abort()
                time.sleep(min(0.01, max(0, fim - time.monotonic())))
            return False
        QLocalServer.removeServer(self._nome)
        if not self._servidor.listen(self._nome):
            self._trava.unlock()
            raise ErroApp("janela_unica", "Não foi possível preparar a janela. Feche o Radar e tente abrir de novo.")
        return True

    def _receber(self) -> None:
        while self._servidor.hasPendingConnections():
            cliente = self._servidor.nextPendingConnection()
            cliente.abort()
            cliente.deleteLater()
            self.chamada.emit()

    def fechar(self) -> None:
        self._servidor.close()
        self._trava.unlock()
