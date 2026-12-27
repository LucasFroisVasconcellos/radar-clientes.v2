import QtQuick
import QtQuick.Controls.Basic

// Lista com modelo: desenha so o que aparece. Com Tab, o item em foco sempre aparece.
ListView {
    id: lista
    readonly property Item emFoco: Window.activeFocusItem
    clip: true; boundsBehavior: Flickable.StopAtBounds
    ScrollBar.vertical: ScrollBar { }
    onEmFocoChanged: {
        let pai = emFoco
        while (pai && pai !== contentItem) pai = pai.parent
        if (!pai) return
        const p = emFoco.mapToItem(contentItem, 0, emFoco.height / 2), i = indexAt(1, p.y)
        if (i >= 0) positionViewAtIndex(i, ListView.Contain)
        else positionViewAtBeginning()
    }
}
