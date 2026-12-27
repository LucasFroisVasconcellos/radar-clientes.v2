import QtQuick

// Nome a esquerda e lista a direita, para paineis estreitos. `atual` e o id escolhido.
Row {
    id: linha
    required property var tema
    property string nome
    property var opcoes: []
    property var atual
    signal escolhida(var valor)
    width: parent ? parent.width : 0; spacing: 0
    Texto { width: 104; height: 32; verticalAlignment: Text.AlignVCenter; tema: linha.tema; fraco: true; text: linha.nome }
    Escolha {
        width: linha.width - 104; tema: linha.tema; model: linha.opcoes; Accessible.name: qsTr("%1: %2").arg(linha.nome).arg(displayText)
        objectName: linha.objectName ? linha.objectName + "-lista" : ""
        currentIndex: linha.opcoes.findIndex(o => o.id === linha.atual)
        onActivated: { linha.escolhida(currentValue); currentIndex = Qt.binding(() => linha.opcoes.findIndex(o => o.id === linha.atual)) }
    }
}
