import QtQuick

// Todo texto passa por aqui: nunca interpreta HTML vindo de fora.
Text {
    required property var tema
    property bool fraco: false
    property bool forte: false
    textFormat: Text.PlainText
    elide: Text.ElideRight
    color: fraco ? tema.cor.texto2 : tema.cor.texto
    font.pixelSize: tema.medida.corpo
    font.weight: forte ? Font.DemiBold : Font.Normal
}
