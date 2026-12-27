import QtQuick
import QtQuick.Controls.Basic

// Botao de ordem: mostra a atual e abre a lista. `atual` e o id escolhido.
Botao {
    id: ordem
    property var opcoes: []
    property string atual
    signal escolhida(string id)
    tipo: "texto"; icone: "ordem"
    texto: (opcoes.find(o => o.id === atual) ?? {nome: ""}).nome
    Accessible.name: qsTr("Ordem: %1").arg(texto)
    onAcionado: lista.open()
    Popup {
        id: lista
        x: ordem.width - width; y: ordem.height + 4; width: 180; padding: 4; focus: true
        onOpened: itens.itemAt(0).forceActiveFocus()
        background: Rectangle { radius: ordem.tema.medida.raio; color: ordem.tema.cor.painel; border.color: ordem.tema.cor.borda }
        contentItem: Column {
            Repeater {
                id: itens
                model: ordem.opcoes
                delegate: Botao { required property var modelData; width: 172; tema: ordem.tema; tipo: "texto"; texto: modelData.nome; Accessible.name: texto; onAcionado: { lista.close(); ordem.escolhida(modelData.id) } }
            }
        }
    }
}
