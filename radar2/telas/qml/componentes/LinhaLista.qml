import QtQuick
import QtQuick.Controls.Basic

// Linha de lista inteira clicavel: nome, detalhe, quando e valor.
AbstractButton {
    id: linha
    required property var tema
    property string um
    property string dois
    property string tres
    property string quatro
    property bool alerta: false
    width: parent ? parent.width : 0; height: 48
    Accessible.role: Accessible.Button; Accessible.name: [um, dois, tres, quatro].filter(x => x).join(", ")
    background: Rectangle {
        color: linha.hovered ? linha.tema.cor.passar : "transparent"; border.width: linha.visualFocus ? 2 : 0; border.color: linha.tema.cor.foco
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: linha.tema.cor.borda }
    }
    contentItem: Item {
        Column {
            anchors { left: parent.left; leftMargin: 8; right: quando.left; rightMargin: 12; verticalCenter: parent.verticalCenter } spacing: 2
            Texto { width: parent.width; tema: linha.tema; forte: true; text: linha.um }
            Texto { width: parent.width; tema: linha.tema; fraco: true; text: linha.dois }
        }
        Column {
            id: quando
            anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter } spacing: 2
            Texto { anchors.right: parent.right; tema: linha.tema; forte: true; text: linha.quatro }
            Texto { anchors.right: parent.right; tema: linha.tema; fraco: !linha.alerta; color: linha.alerta ? linha.tema.cor.perigo : linha.tema.cor.texto2; text: linha.tres }
        }
    }
}
