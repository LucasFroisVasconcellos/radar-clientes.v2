import QtQuick
import QtQuick.Controls.Basic

CheckBox {
    id: marca
    required property var tema
    width: 48; padding: 0
    indicator: Rectangle {
        x: 16; anchors.verticalCenter: parent.verticalCenter; width: 16; height: 16; radius: 3
        color: marca.checked ? marca.tema.cor.principal : marca.tema.cor.superficie; border.width: marca.visualFocus ? 2 : 1; border.color: marca.visualFocus ? marca.tema.cor.foco : marca.tema.cor.bordaCampo
        Icone { visible: marca.checked; anchors.centerIn: parent; tamanho: 12; nome: "baixo"; cor: marca.tema.cor.sobrePrincipal }
    }
}
