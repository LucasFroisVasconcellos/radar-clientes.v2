"""Le telas/tokens.json. Trocar o visual = trocar esse arquivo e os componentes, nunca as regras."""
import ctypes
import json
import logging
import sqlite3
import sys
from contextlib import closing

from PySide6.QtCore import Property, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPalette

from radar2.config import pasta_dados, recurso
from radar2.dados import ajustes, db


class Tema(QObject):
    mudou = Signal()

    def __init__(self, escuro: bool = False, parent=None, *, banco: bool = True):
        super().__init__(parent)
        self._tokens = json.loads(recurso("telas", "tokens.json").read_text(encoding="utf-8"))
        if set(self._tokens["claro"]) != set(self._tokens["escuro"]):
            raise ValueError("claro e escuro precisam ter os mesmos nomes")
        self._escuro = escuro
        self._movimento = "sistema"
        self._menos_efeitos = False
        self._arquivo = pasta_dados() / "dados.db" if banco else None
        self._animacao_windows = True
        if sys.platform == "win32":
            animacao = ctypes.c_int(1)
            if ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(animacao), 0):
                self._animacao_windows = bool(animacao.value)
        if self._arquivo is not None and self._arquivo.exists():
            try:
                with closing(self._conectar()) as con:
                    self._escuro = ajustes.ler(con, "tema_escuro")
                    self._movimento = ajustes.ler(con, "movimento")
                    self._menos_efeitos = ajustes.ler(con, "menos_efeitos")
            except Exception:
                logging.getLogger("radar2").exception("nao foi possivel ler o tema")

    def _conectar(self):
        # Nao cria banco nem espera segundos por uma escrita de outra tarefa.
        con = sqlite3.connect(self._arquivo.as_uri() + "?mode=rw", uri=True, timeout=0.025, isolation_level=None)
        con.row_factory = sqlite3.Row
        return con

    def _guardar(self, chave: str, valor) -> None:
        if self._arquivo is None or not self._arquivo.exists():
            return
        try:
            with closing(self._conectar()) as con:
                ajustes.gravar(con, chave, valor, db.agora())
        except Exception:
            logging.getLogger("radar2").exception("nao foi possivel guardar o tema")

    def _ler(self) -> bool:
        return self._escuro

    def _gravar(self, valor: bool) -> None:
        if valor != self._escuro:
            self._escuro = valor
            self._guardar("tema_escuro", valor)
            self.mudou.emit()

    escuro = Property(bool, _ler, _gravar, notify=mudou)

    def _ler_movimento(self) -> str:
        return self._movimento

    def _gravar_movimento(self, valor: str) -> None:
        if valor not in {"sistema", "sim", "nao"}:
            return
        if valor != self._movimento:
            self._movimento = valor
            self._guardar("movimento", valor)
            self.mudou.emit()

    movimento = Property(str, _ler_movimento, _gravar_movimento, notify=mudou)

    def _ler_menos_efeitos(self) -> bool:
        return self._menos_efeitos

    def _gravar_menos_efeitos(self, valor: bool) -> None:
        if valor != self._menos_efeitos:
            self._menos_efeitos = valor
            self._guardar("menos_efeitos", valor)
            self.mudou.emit()

    menosEfeitos = Property(bool, _ler_menos_efeitos, _gravar_menos_efeitos, notify=mudou)

    @Property("QVariantMap", notify=mudou)
    def cor(self) -> dict:
        return self._tokens["escuro" if self._escuro else "claro"]

    @Property("QVariantMap", notify=mudou)
    def medida(self) -> dict:
        medidas = dict(self._tokens["medida"])
        if self._movimento == "nao" or (self._movimento == "sistema" and not self._animacao_windows):
            medidas["animacao"] = 0
        return medidas


# O que o Qt desenha sozinho (barra de rolagem, dica, janela sem cor propria) e o token que ele usa no escuro.
PALETA = {"Window": "fundo", "WindowText": "texto", "Base": "quadro", "Text": "texto", "Button": "superficie", "ButtonText": "texto", "Mid": "bordaCampo", "Dark": "texto2",
          "ToolTipBase": "superficie", "ToolTipText": "texto", "PlaceholderText": "texto2", "Highlight": "principal", "HighlightedText": "sobrePrincipal"}


def vestir(app: QGuiApplication, tema: Tema) -> None:
    """Barra de titulo do Windows e pecas do Qt no tema do app, agora e a cada troca."""
    def aplicar():
        app.styleHints().setColorScheme(Qt.ColorScheme.Dark if tema.escuro else Qt.ColorScheme.Light)
        paleta = QPalette()
        if tema.escuro:
            for papel, nome in PALETA.items():
                paleta.setColor(QPalette.ColorRole[papel], QColor(tema.cor[nome]))
        app.setPalette(paleta)
        QTimer.singleShot(0, app, repintar)          # o Qt so avisa o Windows da cor nova depois deste ponto

    def repintar():
        """O Windows 10 so repinta a barra quando a janela perde e ganha a vez. Avisa isso, sem tirar o foco."""
        for janela in app.topLevelWindows() if app.platformName() == "windows" else ():
            if janela.isVisible():
                ativa = janela.isActive()
                for vez in (not ativa, ativa):
                    ctypes.windll.user32.SendMessageW(ctypes.c_void_p(janela.winId()), 0x0086, int(vez), 0)
    tema.mudou.connect(aplicar)
    aplicar()
