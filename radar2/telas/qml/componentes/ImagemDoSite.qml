import QtQuick
import QtQuick.Dialogs

// Imagem de uma secao, item, logo ou fundo: do computador ou por IA. `lugar` e o id que recebe.
Column {
    id: raiz
    required property var tema
    required property var editor
    property var imagem: ({})
    property string lugar
    property bool logo: false
    property string titulo: logo ? qsTr("Logo") : qsTr("Imagem")
    signal tirar()
    spacing: 8
    Texto { tema: raiz.tema; fraco: true; text: raiz.titulo }
    Row {
        spacing: 12; visible: !!raiz.imagem.tem
        Image { width: 96; height: 72; fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize.width: 192; source: raiz.imagem.url ?? ""; Accessible.role: Accessible.Graphic; Accessible.name: raiz.imagem.origem ?? "" }
        Column {
            spacing: 4
            Texto { objectName: "origemDaImagem"; tema: raiz.tema; text: raiz.imagem.origem ?? "" }
            Botao { tema: raiz.tema; tipo: "texto"; texto: qsTr("Tirar a imagem"); onAcionado: raiz.tirar() }
        }
    }
    Flow {
        width: parent.width; spacing: 8
        Botao { tema: raiz.tema; texto: qsTr("Do computador"); onAcionado: escolher.open() }
        Botao { tema: raiz.tema; enabled: !raiz.editor.ocupado; texto: raiz.logo ? qsTr("Símbolo por IA") : qsTr("Gerar só esta por IA"); onAcionado: raiz.editor.gerarImagens(raiz.lugar, quem.currentValue) }
        Botao { objectName: "gerarTodas"; visible: raiz.editor.faltamImagens > 0; enabled: !raiz.editor.ocupado; tema: raiz.tema; tipo: "principal"; texto: qsTr("Gerar todas que faltam (%1)").arg(raiz.editor.faltamImagens); onAcionado: raiz.editor.gerarImagens("", quem.currentValue) }
        Escolha { id: quem; tema: raiz.tema; model: raiz.editor.provedores; currentIndex: model.findIndex(p => p.id === raiz.editor.dados.provedor); Accessible.name: qsTr("Quem gera: %1").arg(displayText) }
    }
    Row {
        spacing: 0
        CaixaMarca { id: daEmpresa; width: 40; height: 32; indicator.x: 0; tema: raiz.tema; Accessible.name: qsTr("Esta foto é da empresa") }
        Texto { height: 32; verticalAlignment: Text.AlignVCenter; tema: raiz.tema; fraco: true; text: qsTr("O arquivo é uma foto da empresa") }
    }
    FileDialog { id: escolher; title: qsTr("Escolher a imagem"); nameFilters: [qsTr("Imagens (*.jpg *.jpeg *.png *.webp)")]; onAccepted: raiz.editor.porImagem(raiz.lugar, selectedFile, daEmpresa.checked) }
}
