import QtQuick
import QtQuick.Controls.Basic

Dialog {
    id: dialogo
    objectName: "confirmar"
    required property var tema
    required property var ponte
    property string texto: ""
    property string botao: ""
    property int numero: 0
    property bool respondida: true
    anchors.centerIn: parent
    width: Math.min(480, parent.width - 48)
    padding: 20
    modal: true
    focus: true
    closePolicy: Popup.CloseOnEscape
    header: Item { implicitHeight: 0 }
    background: Rectangle { color: dialogo.tema.cor.superficie; radius: dialogo.tema.medida.raio; border.color: dialogo.tema.cor.borda }

    function responder(aceita) {
        if (respondida) return
        respondida = true
        const pedido = numero
        close()
        ponte.responderConfirmacao(pedido, aceita)
    }
    onOpened: cancelar.forceActiveFocus()
    onAboutToHide: {
        if (!respondida) {
            respondida = true
            ponte.responderConfirmacao(numero, false)
        }
    }
    contentItem: Column {
        spacing: 16
        Accessible.name: dialogo.title
        Accessible.role: Accessible.Dialog
        Texto { tema: dialogo.tema; width: parent.width; text: dialogo.title; forte: true; font.pixelSize: dialogo.tema.medida.titulo; wrapMode: Text.Wrap }
        Texto { tema: dialogo.tema; width: parent.width; text: dialogo.texto; wrapMode: Text.Wrap }
        Row {
            spacing: 8
            Botao {
                id: cancelar
                tema: dialogo.tema; texto: qsTr("Cancelar")
                Accessible.name: texto; Accessible.role: Accessible.Button
                onAcionado: dialogo.responder(false)
            }
            Botao {
                objectName: "sim"
                tema: dialogo.tema; texto: dialogo.botao; tipo: "principal"
                Accessible.name: texto; Accessible.role: Accessible.Button
                onAcionado: dialogo.responder(true)
            }
        }
    }
    Connections {
        target: dialogo.ponte
        function onConfirmacao(titulo, texto, botao, numero) {
            // A ponte ja cancelou o callback anterior; nao ha resposta para reaproveitar.
            dialogo.title = titulo
            dialogo.texto = texto
            dialogo.botao = botao
            dialogo.numero = numero
            dialogo.respondida = false
            dialogo.open()
            cancelar.forceActiveFocus()
        }
    }
}
