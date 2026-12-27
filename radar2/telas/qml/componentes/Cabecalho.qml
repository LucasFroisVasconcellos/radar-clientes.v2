import QtQuick

// Titulo e procura em cima; filtros embaixo. Igual em toda tela de lista.
Rectangle {
    id: cab
    required property var tema
    property string titulo
    property alias acima: acima.data
    property alias direita: direita.data
    property alias filtros: filtros.data
    property alias opcoes: opcoes.data
    height: 100; color: tema.cor.fundo
    Texto { id: nome; x: 16; y: 12; height: 32; verticalAlignment: Text.AlignVCenter; tema: cab.tema; text: cab.titulo; forte: true; font.pixelSize: cab.tema.medida.titulo; Accessible.role: Accessible.Heading; Accessible.name: text }
    Row { id: acima; anchors { left: nome.right; leftMargin: 20 } y: 12; spacing: 8 }
    Row { id: direita; anchors { right: parent.right; rightMargin: 16 } y: 12; spacing: 8 }
    Row { id: filtros; x: 16; y: 60; spacing: 6 }
    Row { id: opcoes; anchors { right: parent.right; rightMargin: 16 } y: 58; spacing: 4; visible: filtros.width + width + 40 < parent.width }
    Rectangle { anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 1; color: cab.tema.cor.borda }
}
