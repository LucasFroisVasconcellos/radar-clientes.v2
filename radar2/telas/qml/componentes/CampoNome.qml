import QtQuick

// Campo com o nome em cima. `texto` e o valor.
Column {
    id: raiz
    required property var tema
    required property string rotulo
    property alias texto: campo.text
    property alias campo: campo
    property alias dica: campo.placeholderText
    property alias limite: campo.maximumLength
    signal enviado
    signal mexido
    spacing: 4
    Texto { tema: raiz.tema; text: raiz.rotulo; fraco: true }
    Campo { id: campo; objectName: raiz.objectName ? raiz.objectName + "-campo" : ""; width: raiz.width; tema: raiz.tema; nome: raiz.rotulo; maximumLength: 80; onAccepted: raiz.enviado(); onTextEdited: raiz.mexido() }
}
