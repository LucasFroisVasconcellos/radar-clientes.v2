"""Unico arquivo que conhece o Chromium (QtWebEngine). So e importado quando a tela do editor abre."""
from PySide6.QtCore import QObject, QUrl
from PySide6.QtWebEngineCore import QWebEngineUrlRequestInterceptor
from PySide6.QtWebEngineQuick import QQuickWebEngineProfile


class SoOSite(QWebEngineUrlRequestInterceptor):
    """Barra todo pedido que nao seja da pagina local deste site. O motor do editor nao tem internet."""
    def __init__(self, endereco, pai: QObject):
        super().__init__(pai)
        self.endereco = endereco

    def libera(self, url: QUrl) -> bool:
        texto = url.toString(QUrl.ComponentFormattingOption.FullyEncoded)
        return texto.startswith(self.endereco()) or texto.startswith("data:image/")

    def interceptRequest(self, info):
        if not self.libera(info.requestUrl()):
            info.block(True)


def criar_perfil(endereco, pai: QObject) -> QQuickWebEngineProfile:
    """Perfil so na memoria: sem historico, cookie, cache em disco nem download."""
    perfil = QQuickWebEngineProfile(pai)
    perfil.setOffTheRecord(True)
    perfil.setHttpCacheType(QQuickWebEngineProfile.HttpCacheType.NoCache)
    perfil.setPersistentCookiesPolicy(QQuickWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies)
    perfil.setSpellCheckEnabled(False)
    perfil.downloadRequested.connect(lambda pedido: pedido.cancel())
    perfil.guarda = SoOSite(endereco, perfil)      # a referencia mantem a barreira viva
    perfil.setUrlRequestInterceptor(perfil.guarda)
    return perfil
