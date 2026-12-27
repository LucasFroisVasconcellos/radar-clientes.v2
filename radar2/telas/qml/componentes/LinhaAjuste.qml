import QtQuick

// Nome e explicacao a esquerda, controle a direita.
Item {
    id: linha
    required property var tema
    property string nome
    property string ajuda
    property real larguraControle: 300
    default property alias controle: lugar.data
    width: parent ? parent.width : 0
    height: Math.max(textos.height, lugar.height)
    Column {
        id: textos
        anchors.verticalCenter: parent.verticalCenter
        width: parent.width - lugar.width - 24; spacing: 3
        Texto { width: parent.width; tema: linha.tema; text: linha.nome; forte: true }
        Texto { visible: text; width: parent.width; tema: linha.tema; text: linha.ajuda; fraco: true; wrapMode: Text.Wrap }
    }
    Item { id: lugar; anchors { right: parent.right; verticalCenter: parent.verticalCenter } width: linha.larguraControle; height: linha.tema.medida.controle }
}
