import QtQuick
import QtQuick.Controls.Basic

// tipo: "principal" (um por tela), "secundario" ou "texto".
Button {
    id: botao
    required property var tema
    property string texto
    property string icone
    property string tipo: "secundario"
    signal acionado
    readonly property color corTexto: tipo === "principal" ? tema.cor.sobrePrincipal : tipo === "texto" ? tema.cor.texto2 : tema.cor.texto
    text: texto
    implicitHeight: tema.medida.controle
    leftPadding: tipo === "texto" ? 8 : 13; rightPadding: leftPadding
    onClicked: acionado()
    contentItem: Item {
        opacity: botao.enabled ? 1 : 0.45
        implicitWidth: linha.implicitWidth; implicitHeight: linha.implicitHeight
        Row {
            id: linha
            anchors.centerIn: parent; spacing: 8
            Icone { visible: botao.icone; nome: botao.icone; cor: botao.corTexto; anchors.verticalCenter: parent.verticalCenter }
            Texto { visible: text; tema: botao.tema; text: botao.text; color: botao.corTexto; forte: botao.tipo !== "texto"; anchors.verticalCenter: parent.verticalCenter }
        }
    }
    background: Rectangle {
        radius: botao.tema.medida.raio
        color: botao.tipo === "principal" ? botao.tema.cor.principal : botao.hovered ? botao.tema.cor.passar : botao.tipo === "texto" ? "transparent" : botao.tema.cor.superficie
        opacity: botao.enabled ? (botao.down ? 0.8 : botao.hovered && botao.tipo === "principal" ? 0.92 : 1) : 0.45
        border.width: botao.visualFocus ? 2 : botao.tipo === "secundario" ? 1 : 0
        border.color: botao.visualFocus ? (botao.tipo === "principal" ? botao.tema.cor.texto : botao.tema.cor.foco) : botao.tema.cor.borda
        Behavior on opacity { NumberAnimation { duration: botao.tema.medida.animacao } }
    }
}
