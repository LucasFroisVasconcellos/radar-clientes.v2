import QtQuick
import QtQuick.Controls.Basic

// Conteudo que rola. Com Tab, o campo em foco sempre aparece.
Flickable {
    id: rolagem
    required property var tema
    property real largura: 760
    default property alias itens: coluna.data
    readonly property Item emFoco: Window.activeFocusItem
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    contentHeight: coluna.height + 40
    ScrollBar.vertical: ScrollBar { }
    onEmFocoChanged: {
        let pai = emFoco
        while (pai && pai !== coluna) pai = pai.parent
        if (!pai) return
        const y = emFoco.mapToItem(contentItem, 0, 0).y
        if (y - 24 < contentY) contentY = Math.max(0, y - 24)
        else if (y + emFoco.height + 24 > contentY + height) contentY = Math.min(contentHeight - height, y + emFoco.height + 24 - height)
    }
    Column { id: coluna; x: 16; y: 20; width: Math.min(rolagem.largura, rolagem.width - 32); spacing: 20 }
}
