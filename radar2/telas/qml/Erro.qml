import QtQuick
import QtQuick.Controls.Basic
import "componentes"

ApplicationWindow {
    id: janela
    objectName: "janelaErro"
    required property var tema
    required property string mensagem
    width: 520; height: 240
    minimumWidth: 420; minimumHeight: 220
    visible: true
    title: qsTr("Não foi possível abrir o Radar")
    color: tema.cor.fundo

    Column {
        anchors { fill: parent; margins: 24 }
        spacing: 20
        Texto {
            tema: janela.tema; width: parent.width
            text: janela.title; forte: true; wrapMode: Text.Wrap
            font.pixelSize: janela.tema.medida.titulo
        }
        Texto {
            tema: janela.tema; width: parent.width
            text: janela.mensagem; wrapMode: Text.Wrap
            Accessible.role: Accessible.AlertMessage
            Accessible.name: text
        }
        Botao {
            objectName: "fecharErro"
            tema: janela.tema; texto: qsTr("Fechar"); tipo: "principal"
            Accessible.name: texto; Accessible.role: Accessible.Button
            onAcionado: janela.close()
            Component.onCompleted: forceActiveFocus()
        }
    }
    Shortcut { sequence: "Esc"; onActivated: janela.close() }
}
