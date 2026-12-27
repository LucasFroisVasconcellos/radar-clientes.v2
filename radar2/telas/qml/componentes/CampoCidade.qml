import QtQuick
import QtQuick.Controls.Basic

// Cidade com sugestoes do IBGE enquanto ele digita. Setas e Enter escolhem.
CampoNome {
    id: cidade
    required property var ponte
    property string uf
    signal escolhida(string nome)
    rotulo: qsTr("Cidade")
    onMexido: { sugestoes.model = ponte.sugerir(uf, texto); sugestoes.currentIndex = -1; lista.visible = sugestoes.count > 0 }
    Keys.onDownPressed: if (lista.visible) sugestoes.incrementCurrentIndex()
    Keys.onUpPressed: if (lista.visible) sugestoes.decrementCurrentIndex()
    Keys.onReturnPressed: tecla => { if (lista.visible && sugestoes.currentIndex >= 0) escolher(sugestoes.model[sugestoes.currentIndex].nome); else tecla.accepted = false }
    function escolher(nome) { texto = nome; lista.visible = false; escolhida(nome) }
    Popup {
        id: lista
        y: cidade.height + 4; width: cidade.width; padding: 4; focus: false; closePolicy: Popup.CloseOnPressOutsideParent
        background: Rectangle { radius: cidade.tema.medida.raio; color: cidade.tema.cor.painel; border.color: cidade.tema.cor.borda }
        contentItem: ListView {
            id: sugestoes
            implicitHeight: contentHeight; model: []
            delegate: ItemDelegate {
                id: opcao
                required property var modelData
                required property int index
                width: ListView.view.width; height: 32; focusPolicy: Qt.NoFocus
                text: modelData.nome
                onClicked: cidade.escolher(modelData.nome)
                contentItem: Texto { tema: cidade.tema; text: opcao.text; verticalAlignment: Text.AlignVCenter }
                background: Rectangle { radius: 4; color: opcao.hovered || opcao.ListView.isCurrentItem ? cidade.tema.cor.escolhido : "transparent" }
            }
        }
    }
}
