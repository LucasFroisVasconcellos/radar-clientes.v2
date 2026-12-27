"""Mede atrasos na thread da tela, sem registrar dados da operacao."""
import logging
import time

from PySide6.QtCore import QObject, Qt, QTimer


class Vigia(QObject):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.travadas = 0
        self.pior = 0
        self._ultimo = time.monotonic()
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(100)
        self._timer.timeout.connect(self._conferir)
        self._timer.start()

    def _conferir(self) -> None:
        agora = time.monotonic()
        atraso = (agora - self._ultimo) * 1000 - self._timer.interval()
        self._ultimo = agora
        if atraso > 50:
            ms = round(atraso)
            self.travadas += 1
            self.pior = max(self.pior, ms)
            logging.getLogger("radar2").warning("tela travou %d ms", ms)

    def parar(self) -> None:
        self._timer.stop()
