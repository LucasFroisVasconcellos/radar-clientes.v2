import QtQuick
import QtWebEngine

// Unico QML com navegador. Mostra so a pagina local do site, sem internet e com o minimo ligado.
WebEngineView {
    id: site
    required property string endereco
    signal carregou()
    signal caiu()
    url: endereco
    settings.localStorageEnabled: true          // so na memoria: guarda a altura da rolagem
    settings.javascriptCanOpenWindows: false
    settings.javascriptCanAccessClipboard: false
    settings.pluginsEnabled: false
    settings.pdfViewerEnabled: false
    settings.webGLEnabled: false
    settings.fullScreenSupportEnabled: false
    settings.screenCaptureEnabled: false
    settings.dnsPrefetchEnabled: false
    settings.navigateOnDropEnabled: false
    settings.focusOnNavigationEnabled: false
    settings.playbackRequiresUserGesture: true
    onNavigationRequested: pedido => { if (!String(pedido.url).startsWith(site.endereco.split("?")[0])) pedido.reject() }
    onNewWindowRequested: pedido => {}
    onPermissionRequested: pedido => pedido.deny()
    onContextMenuRequested: pedido => pedido.accepted = true
    onFileDialogRequested: pedido => { pedido.accepted = true; pedido.dialogReject() }
    onJavaScriptDialogRequested: pedido => { pedido.accepted = true; pedido.dialogReject() }
    onLoadingChanged: info => { if (info.status === WebEngineView.LoadSucceededStatus) site.carregou(); else if (info.status === WebEngineView.LoadFailedStatus) site.caiu() }
    onRenderProcessTerminated: site.caiu()
}
