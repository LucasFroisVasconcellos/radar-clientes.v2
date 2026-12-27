import QtQuick
import QtQuick.Controls.Basic
import "../componentes"

TelaBase {
    id: raiz
    readonly property var editor: ponte.editor
    titulo: qsTr("Sites")
    readonly property var modelo: editor.modeloSites
    estado: modelo.quantas ? "pronta" : "vazia"
    resumo: qsTr("Nenhum site ainda")
    mensagem: qsTr("Escolha uma empresa e o site nasce pronto para editar.")
    icone: "janela"
    acao: qsTr("Criar o primeiro site")
    onAcionada: editor.comecar(0)
    readonly property var larguras: {const l = width - 32 - 100 - 100 - 190 - 110 - 24; return {nome: l * 0.55, ramo: l * 0.45, modelo: 100, situacao: 100, amostra: 190, mudou: 110}}

    component Celula: Texto { tema: raiz.tema; height: parent.height; verticalAlignment: Text.AlignVCenter; rightPadding: 12 }
    Botao { parent: raiz; visible: raiz.estado === "pronta"; anchors { right: parent.right; rightMargin: 16 } y: 12; objectName: "novoSiteBotao"; tema: raiz.tema; tipo: "principal"; icone: "mais"; texto: qsTr("Novo site"); onAcionado: raiz.editor.comecar(0) }
    Row {
        id: nomes
        x: 24; height: 36
        Celula { width: raiz.larguras.nome; fraco: true; forte: true; text: qsTr("Empresa") }
        Celula { width: raiz.larguras.ramo; fraco: true; forte: true; text: qsTr("Ramo e cidade") }
        Celula { width: raiz.larguras.modelo; fraco: true; forte: true; text: qsTr("Modelo") }
        Celula { width: raiz.larguras.situacao; fraco: true; forte: true; text: qsTr("Situação") }
        Celula { width: raiz.larguras.amostra; fraco: true; forte: true; text: qsTr("Amostra") }
        Celula { width: raiz.larguras.mudou; fraco: true; forte: true; text: qsTr("Mudou") }
    }
    Rectangle { anchors.top: nomes.bottom; width: parent.width; height: 1; color: raiz.tema.cor.borda }
    ListView {
        id: lista
        objectName: "listaSites"
        anchors { left: parent.left; right: parent.right; top: nomes.bottom; topMargin: 1; bottom: parent.bottom }
        clip: true; boundsBehavior: Flickable.StopAtBounds; model: raiz.modelo
        ScrollBar.vertical: ScrollBar { }
        delegate: AbstractButton {
            id: linha
            required property var modelData
            width: ListView.view.width; height: raiz.tema.medida.linha
            Accessible.role: Accessible.Button; Accessible.name: qsTr("Editar o site de %1, %2").arg(modelData.nome).arg(modelData.situacaoNome)
            onClicked: raiz.editor.abrirSite(modelData.id)
            background: Rectangle {
                color: linha.hovered ? raiz.tema.cor.passar : "transparent"; border.width: linha.visualFocus ? 2 : 0; border.color: raiz.tema.cor.foco
                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: raiz.tema.cor.borda }
            }
            contentItem: Row {
                leftPadding: 24
                Celula { width: raiz.larguras.nome; forte: true; text: linha.modelData.nome }
                Celula { width: raiz.larguras.ramo; text: [linha.modelData.ramo, linha.modelData.cidade].filter(x => x).join(qsTr(" em ")) }
                Celula { width: raiz.larguras.modelo; text: linha.modelData.modelo }
                Celula { width: raiz.larguras.situacao; text: linha.modelData.situacaoNome }
                Celula { width: raiz.larguras.amostra; text: linha.modelData.amostra }
                Celula { width: raiz.larguras.mudou; fraco: true; text: linha.modelData.mudou }
            }
        }
    }
}
