import QtQuick
import QtQuick.Controls.Basic

// Pedir a mudanca com palavras. O pedido vale para o que esta escolhido.
Rectangle {
    id: raiz
    required property var tema
    required property var editor
    readonly property var falas: editor.conversa.slice(-3)
    height: coluna.height + 24; color: tema.cor.painel
    Rectangle { width: parent.width; height: 1; color: raiz.tema.cor.borda }
    Column {
        id: coluna
        x: 16; y: 12; width: parent.width - 32; spacing: 6
        Repeater {
            model: raiz.falas
            delegate: Texto { required property var modelData; width: coluna.width; wrapMode: Text.Wrap; maximumLineCount: 2; tema: raiz.tema; fraco: !modelData.minha; text: (modelData.minha ? qsTr("Você: ") : qsTr("IA: ")) + modelData.texto }
        }
        Row {
            visible: raiz.editor.ocupado; spacing: 8
            BusyIndicator { width: 20; height: 20; anchors.verticalCenter: parent.verticalCenter; running: parent.visible; palette.dark: raiz.tema.cor.principal; Accessible.ignored: true }
            Texto { height: 32; verticalAlignment: Text.AlignVCenter; tema: raiz.tema; text: raiz.editor.andamento }
            Botao { visible: raiz.editor.podeParar; tema: raiz.tema; tipo: "texto"; texto: qsTr("Parar"); onAcionado: raiz.editor.parar() }
        }
        Row {
            visible: !!raiz.editor.imagensParadas; spacing: 8
            Texto { height: 32; verticalAlignment: Text.AlignVCenter; tema: raiz.tema; text: raiz.editor.imagensParadas }
            Botao { objectName: "continuarImagens"; tema: raiz.tema; texto: qsTr("Continuar"); Accessible.name: qsTr("Continuar as imagens"); onAcionado: raiz.editor.continuarImagens() }
        }
        Texto { tema: raiz.tema; fraco: true; width: parent.width; text: raiz.editor.alvo.id ? qsTr("Mudar com a IA, em %1").arg(raiz.editor.alvo.nome) : qsTr("Mudar com a IA") }
        Row {
            width: parent.width; spacing: 8
            Campo { id: pedido; objectName: "pedidoIA"; width: parent.width - enviar.width - 8; tema: raiz.tema; nome: qsTr("O que mudar"); maximumLength: 1000; placeholderText: qsTr("Deixe este título mais curto"); onAccepted: enviar.acionado() }
            Botao { id: enviar; objectName: "enviarPedido"; tema: raiz.tema; enabled: !raiz.editor.ocupado; texto: qsTr("Mudar"); onAcionado: if (raiz.editor.conversar(pedido.text)) pedido.text = "" }
        }
    }
}
