"""O que toda ponte tem: a conexao da tela, aviso, erro com mensagem e o jeito de abrir algo fora."""
from functools import wraps
from urllib.parse import urlsplit

from PySide6.QtCore import Property, QObject, QUrl, Signal
from PySide6.QtGui import QDesktopServices

from radar2.config import pasta_dados
from radar2.dados import db
from radar2.erros import ErroApp

FORA = {"wa.me", "calendar.google.com", "www.google.com", "accounts.google.com"}       # accounts: so o login da agenda (P6, "entrar no Google Agenda")


class Banco:
    """Uma conexao para a thread da tela, aberta no primeiro uso."""
    def __init__(self):
        self._con = None

    @property
    def con(self):
        if self._con is None:
            self._con = db.abrir(pasta_dados() / "dados.db")
        return self._con

    def fechar(self):
        if self._con is not None:
            self._con.close()
            self._con = None


def protegido(funcao):
    """Erro conhecido vira mensagem na tela e devolve False. O desconhecido sobe e vai para o registro."""
    @wraps(funcao)
    def dentro(self, *args, **extra):
        try:
            r = funcao(self, *args, **extra)
        except ErroApp as erro:
            self.falhou.emit(erro.codigo, erro.mensagem)
            return False
        return True if r is None else r
    return dentro


class Ponte(QObject):
    aviso = Signal(str)
    falhou = Signal(str, str)
    ocupadoMudou = Signal()
    ocupado = Property(bool, lambda s: s.trabalhando(), notify=ocupadoMudou)     # um so para todas: o QML nao enxerga a troca numa filha

    def __init__(self, pai=None):
        super().__init__(pai)
        if hasattr(self, "mudou"):
            self.mudou.connect(self.ocupadoMudou)
        self._app = pai if hasattr(pai, "confirmar") else None
        self._banco = pai.banco if self._app else Banco()

    def trabalhando(self) -> bool:
        """Quem faz algo fora da tela diz aqui quando."""
        return False

    @property
    def con(self):
        return self._banco.con

    def avisar(self, texto, desfazer=None):
        self.aviso.emit(texto)
        if self._app:
            self._app.avisar(texto, desfazer)

    def confirmar(self, titulo, texto, botao, acao):
        if self._app:
            self._app.confirmar(titulo, texto, botao, acao)
        else:
            acao()

    def abrir_fora(self, url: str, da_empresa: str | None = None) -> None:
        """So com um clique dele. `da_empresa` e o endereco ja guardado na ficha."""
        p = urlsplit(url)
        if not ((p.scheme == "https" and p.netloc in FORA) or (da_empresa and url == da_empresa and p.scheme in ("http", "https"))):
            raise ErroApp("endereco_proibido", "O app não abre esse endereço. Confira o site ou a rede social na ficha.")
        if not QDesktopServices.openUrl(QUrl(url)):
            raise ErroApp("sem_navegador", "O Windows não abriu o navegador. Confira qual é o navegador padrão e tente de novo.")

    def abrir_pasta(self, pasta) -> None:
        """Abre o Explorador do Windows, so em pasta que o proprio app fez."""
        if not pasta.is_dir() or pasta_dados() not in pasta.parents or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(pasta))):
            raise ErroApp("nao_achei", "Não consegui abrir a pasta. Ela pode ter sido apagada ou mudada de lugar.")


def arquivo_local(url: QUrl, extensao):
    """Da janela do Windows so entra arquivo deste PC, com a extensao esperada."""
    from pathlib import Path
    url = QUrl(url)
    if not url.isLocalFile() or not url.toLocalFile().lower().endswith(extensao):
        raise ErroApp("arquivo_invalido", f"Escolha um arquivo {extensao if isinstance(extensao, str) else ' ou '.join(extensao)} deste computador.")
    return Path(url.toLocalFile())
