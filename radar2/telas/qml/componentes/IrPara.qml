import QtQuick
import QtQuick.Controls.Basic

Popup {
    id: busca
    objectName: "irPara"
    required property var tema
    required property var menu
    signal escolher(int indice)
    anchors.centerIn: parent
    width: Math.min(480, parent.width - 48)
    padding: 16
    modal: true
    focus: true
    closePolicy: Popup.CloseOnEscape
    background: Rectangle { color: busca.tema.cor.superficie; radius: busca.tema.medida.raio; border.color: busca.tema.cor.borda }

    function normalizar(texto) { return texto.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase() }
    function ir() {
        if (lista.currentIndex < 0 || lista.currentIndex >= lista.count) return
        const arquivo = lista.model[lista.currentIndex].arquivo
        const indice = menu.findIndex(m => m.arquivo === arquivo)
        close()
        escolher(indice)
    }
    function mover(delta) {
        if (!lista.count) return
        lista.currentIndex = Math.max(0, Math.min(lista.count - 1, lista.currentIndex + delta))
        lista.positionViewAtIndex(lista.currentIndex, ListView.Contain)
    }
    onOpened: {
        campo.text = ""
        lista.currentIndex = lista.count ? 0 : -1
        campo.forceActiveFocus()
    }
    contentItem: Column {
        spacing: 12
        Accessible.name: qsTr("Ir para uma tela")
        Accessible.role: Accessible.Dialog
        Campo {
            id: campo
            width: parent.width; tema: busca.tema
            placeholderText: qsTr("Ir para uma tela"); icone: "lupa"
            Accessible.role: Accessible.EditableText
            onTextChanged: lista.currentIndex = lista.count ? 0 : -1
            Keys.onDownPressed: busca.mover(1)
            Keys.onUpPressed: busca.mover(-1)
            onAccepted: busca.ir()
        }
        ListView {
            id: lista
            width: parent.width
            height: Math.min(contentHeight, busca.tema.medida.linha * 8)
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            model: busca.menu.filter(m => !m.oculta && busca.normalizar(m.nome).includes(busca.normalizar(campo.text)))
            onCountChanged: currentIndex = count ? 0 : -1
            Keys.onReturnPressed: busca.ir()
            Keys.onEnterPressed: busca.ir()
            delegate: AbstractButton {
                id: item
                required property var modelData
                required property int index
                width: ListView.view.width; height: busca.tema.medida.linha
                text: modelData.nome
                Accessible.name: text; Accessible.role: Accessible.ListItem
                Accessible.selected: ListView.isCurrentItem
                onClicked: { lista.currentIndex = index; busca.ir() }
                contentItem: Texto { tema: busca.tema; text: item.text; verticalAlignment: Text.AlignVCenter; leftPadding: 12 }
                background: Rectangle {
                    color: item.ListView.isCurrentItem ? busca.tema.cor.escolhido : item.hovered ? busca.tema.cor.passar : busca.tema.cor.superficie
                    radius: busca.tema.medida.raio
                    border.width: item.visualFocus ? 2 : 0
                    border.color: busca.tema.cor.foco
                }
            }
        }
        Texto { tema: busca.tema; text: qsTr("Nenhuma tela encontrada."); visible: lista.count === 0 }
    }
}
