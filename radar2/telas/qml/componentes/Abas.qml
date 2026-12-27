import QtQuick
import QtQuick.Controls.Basic

Row {
    id: abas
    required property var tema
    property var nomes: []
    property int atual: 0
    spacing: 16
    Repeater {
        model: abas.nomes
        delegate: AbstractButton {
            id: aba
            required property string modelData
            required property int index
            readonly property bool ativa: abas.atual === index
            height: 36
            text: modelData
            Accessible.role: Accessible.PageTab; Accessible.name: text; Accessible.selected: ativa
            onClicked: abas.atual = index
            contentItem: Texto { tema: abas.tema; text: aba.text; forte: aba.ativa; fraco: !aba.ativa; verticalAlignment: Text.AlignVCenter }
            background: Item {
                Rectangle { anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 2; color: aba.ativa ? abas.tema.cor.principal : "transparent" }
                Rectangle { visible: aba.visualFocus; anchors.fill: parent; anchors.margins: -3; radius: 4; color: "transparent"; border.width: 2; border.color: abas.tema.cor.foco }
            }
        }
    }
}
