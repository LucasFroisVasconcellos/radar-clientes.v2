import QtQuick
import QtQuick.Controls.Basic
import "../componentes"

// Menu lateral e miolo. Contrato: tema, menu, atual, escolher(indice) e `conteudo`.
Item {
    id: moldura
    required property var tema
    required property var menu
    required property int atual
    signal escolher(int indice)
    default property alias conteudo: miolo.data

    Rectangle {
        id: lado
        width: moldura.tema.medida.menu; height: parent.height; color: moldura.tema.cor.menu
        ListView {
            id: lista
            objectName: "menu"
            x: 8; y: 14; width: parent.width - 16; height: parent.height - 70
            model: moldura.menu.filter(m => !m.oculta); spacing: 2; clip: true; boundsBehavior: Flickable.StopAtBounds
            delegate: ItemMenu {
                required property var modelData
                tema: moldura.tema; width: ListView.view.width; text: modelData.nome; icone: modelData.icone; contador: modelData.contador ?? 0
                atual: modelData.arquivo === moldura.menu[moldura.atual].arquivo || modelData.arquivo === moldura.menu[moldura.atual].dentroDe
                onClicked: moldura.escolher(moldura.menu.findIndex(m => m.arquivo === modelData.arquivo))
            }
        }
        ItemMenu { x: 8; width: parent.width - 16; anchors { bottom: parent.bottom; bottomMargin: 12 } tema: moldura.tema; icone: moldura.tema.escuro ? "sol" : "lua"; text: moldura.tema.escuro ? qsTr("Tema claro") : qsTr("Tema escuro"); onClicked: moldura.tema.escuro = !moldura.tema.escuro }
        Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: moldura.tema.escuro ? moldura.tema.cor.borda : "transparent" }
    }
    Item { id: miolo; anchors { left: lado.right; right: parent.right; top: parent.top; bottom: parent.bottom } }
}
