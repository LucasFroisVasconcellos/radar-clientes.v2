import QtQuick
import QtQuick.Controls.Basic

AbstractButton {
    id: item
    required property var tema
    property bool atual: false
    property string icone
    property int contador: 0
    implicitHeight: tema.medida.controle
    Accessible.role: Accessible.PageTab
    Accessible.name: contador ? qsTr("%1, %2 pendentes").arg(text).arg(contador) : text
    Accessible.selected: atual
    contentItem: Item {
        Icone { x: 11; anchors.verticalCenter: parent.verticalCenter; nome: item.icone; cor: item.atual ? item.tema.cor.menuMarca : item.tema.cor.menuTexto }
        Texto { x: 36; width: parent.width - 76; anchors.verticalCenter: parent.verticalCenter; tema: item.tema; text: item.text; forte: item.atual; color: item.atual ? item.tema.cor.menuTextoAtual : item.tema.cor.menuTexto }
        Rectangle {
            visible: item.contador > 0
            anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter }
            width: Math.max(20, numero.implicitWidth + 12); height: 18; radius: 6; color: item.tema.cor.contador
            Texto { id: numero; anchors.centerIn: parent; tema: item.tema; text: item.contador; forte: true; font.pixelSize: 12; color: item.tema.cor.sobreContador }
        }
    }
    background: Rectangle { radius: item.tema.medida.raio; color: item.atual || item.hovered ? item.tema.cor.menuAtual : "transparent"; opacity: item.atual || item.visualFocus ? 1 : 0.55; border.width: item.visualFocus ? 2 : 0; border.color: item.tema.cor.menuFoco }
}
