import QtQuick

Rectangle {
    id: recado
    objectName: "recado"
    required property var tema
    required property var ponte
    property string texto: ""
    property bool podeDesfazer: false
    property bool comTecla: true        // no editor, Ctrl+Z e do site
    readonly property int duracao: podeDesfazer ? 10000 : 4000
    width: Math.min(letras.implicitWidth + 32 + (podeDesfazer ? desfazer.width + 16 : 0), parent.width - 40)
    height: Math.max(40, letras.implicitHeight + 16)
    radius: tema.medida.raio
    color: tema.cor.texto
    opacity: texto ? 1 : 0
    visible: opacity > 0
    Behavior on opacity { NumberAnimation { duration: recado.tema.medida.animacao } }

    Texto {
        id: letras
        anchors { left: parent.left; leftMargin: 16; right: recado.podeDesfazer ? desfazer.left : parent.right; rightMargin: 16; verticalCenter: parent.verticalCenter }
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.Wrap
        tema: recado.tema; text: recado.texto; color: recado.tema.cor.fundo
        Accessible.role: Accessible.AlertMessage
        Accessible.name: text
    }
    Botao {
        id: desfazer
        objectName: "desfazer"
        anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter }
        tema: recado.tema; texto: qsTr("Desfazer")
        visible: recado.podeDesfazer
        Accessible.name: texto; Accessible.role: Accessible.Button
        onAcionado: {
            if (recado.podeDesfazer && recado.texto)
                recado.ponte.desfazerAviso()
        }
    }
    Shortcut { sequences: [StandardKey.Undo]; enabled: recado.comTecla && recado.podeDesfazer && !!recado.texto; onActivated: recado.ponte.desfazerAviso() }
    Timer {
        id: some
        interval: recado.duracao
        onTriggered: {
            recado.texto = ""
            recado.podeDesfazer = false
            recado.ponte.dispensarAviso()
        }
    }
    Connections {
        target: recado.ponte
        function onAviso(texto, podeDesfazer) {
            some.stop()
            recado.texto = texto
            recado.podeDesfazer = podeDesfazer
            if (texto) some.restart()
        }
    }
}
