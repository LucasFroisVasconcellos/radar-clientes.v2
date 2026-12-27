import QtQuick
import QtQuick.Controls.Basic

// Lista de escolha. `rotulo` vira filtro ("Etapa: todas"); `etapas` mostra o circulo de cada etapa.
ComboBox {
    id: escolha
    required property var tema
    property string rotulo
    property bool etapas: false
    implicitHeight: tema.medida.controle
    implicitWidth: conteudo.implicitWidth + 40
    textRole: "nome"; valueRole: "id"
    Accessible.name: (rotulo ? rotulo + ": " : "") + displayText
    contentItem: Item {
        Row {
            id: conteudo
            x: 9; spacing: 6; height: parent.height
            EtapaIcone { visible: escolha.etapas; tema: escolha.tema; etapa: escolha.currentValue ?? ""; anchors.verticalCenter: parent.verticalCenter }
            Texto { visible: escolha.rotulo; tema: escolha.tema; text: escolha.rotulo + ":"; anchors.verticalCenter: parent.verticalCenter }
            Texto { tema: escolha.tema; text: escolha.displayText; forte: escolha.rotulo; anchors.verticalCenter: parent.verticalCenter }
        }
    }
    indicator: Icone { nome: "baixo"; cor: escolha.tema.cor.texto2; tamanho: 14; x: escolha.width - 22; anchors.verticalCenter: parent.verticalCenter }
    background: Rectangle { radius: escolha.tema.medida.raio; color: escolha.hovered ? escolha.tema.cor.passar : escolha.tema.cor.superficie; border.width: escolha.visualFocus ? 2 : 1; border.color: escolha.visualFocus ? escolha.tema.cor.foco : escolha.rotulo ? escolha.tema.cor.borda : escolha.tema.cor.bordaCampo }
    delegate: ItemDelegate {
        id: opcao
        required property var modelData
        required property int index
        width: ListView.view.width; height: 32; highlighted: escolha.highlightedIndex === index
        contentItem: Row {
            spacing: 8
            EtapaIcone { visible: escolha.etapas; tema: escolha.tema; etapa: opcao.modelData.id; anchors.verticalCenter: parent.verticalCenter }
            Texto { tema: escolha.tema; text: opcao.modelData.nome; forte: escolha.currentIndex === opcao.index; anchors.verticalCenter: parent.verticalCenter }
        }
        background: Rectangle { color: opcao.highlighted ? escolha.tema.cor.escolhido : "transparent"; radius: 4 }
    }
    popup: Popup {
        y: escolha.height + 4; width: Math.max(escolha.width, 180); padding: 4
        implicitHeight: Math.min(contentItem.implicitHeight + 8, 320)
        contentItem: ListView { clip: true; implicitHeight: contentHeight; model: escolha.popup.visible ? escolha.delegateModel : null; currentIndex: escolha.highlightedIndex }
        background: Rectangle { radius: escolha.tema.medida.raio; color: escolha.tema.cor.painel; border.color: escolha.tema.cor.borda }
    }
}
