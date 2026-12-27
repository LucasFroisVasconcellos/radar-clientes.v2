import QtQuick
import QtQuick.Controls.Basic

// Janela pequena por cima da tela. Esc fecha; o foco volta para onde estava.
Dialog {
    id: janelinha
    required property var tema
    default property alias itens: coluna.data
    property alias botoes: linha.data
    property Item primeiro
    property Item antes
    parent: Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(520, parent ? parent.width - 48 : 520)
    padding: 20
    modal: true; focus: true
    closePolicy: Popup.CloseOnEscape
    header: Item { implicitHeight: 0 }
    background: Rectangle { color: janelinha.tema.cor.superficie; radius: janelinha.tema.medida.raio; border.color: janelinha.tema.cor.borda }
    onAboutToShow: antes = parent.Window.activeFocusItem
    onOpened: if (primeiro) primeiro.forceActiveFocus()
    onClosed: if (antes) antes.forceActiveFocus()
    contentItem: Column {
        spacing: 14
        Accessible.name: janelinha.title
        Accessible.role: Accessible.Dialog
        Texto { tema: janelinha.tema; width: parent.width; text: janelinha.title; forte: true; font.pixelSize: janelinha.tema.medida.titulo; wrapMode: Text.Wrap }
        Column { id: coluna; width: parent.width; spacing: 12 }
        Row { id: linha; spacing: 8 }
    }
}
