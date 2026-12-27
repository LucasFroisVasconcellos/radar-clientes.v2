import QtQuick
import "../componentes"

// Quem indicou e quanto ele deve. A comissao so existe depois que o cliente paga.
Item {
    id: raiz
    required property var tema
    required property var ponte
    readonly property string titulo: qsTr("Indicações")
    readonly property var dinheiro: ponte.dinheiro
    readonly property var modelo: dinheiro.modeloIndicacoes
    signal irPara(string tela)
    Cabecalho { id: cab; width: parent.width; height: 56; tema: raiz.tema; titulo: raiz.titulo; direita: Botao { objectName: "novaIndicacao"; tema: raiz.tema; tipo: "principal"; icone: "mais"; texto: qsTr("Nova indicação"); onAcionado: raiz.dinheiro.novaIndicacao(0) } }
    ListaFoco {
        objectName: "listaIndicacoes"
        anchors { left: parent.left; top: cab.bottom; bottom: parent.bottom; leftMargin: 16 }
        width: Math.min(900, parent.width - 32)
        header: Texto { width: ListView.view.width; topPadding: 20; bottomPadding: 20; wrapMode: Text.Wrap; tema: raiz.tema; fraco: true; text: raiz.modelo.quantas ? qsTr("A comissão conta só o que o cliente pagou pelo site. Mensalidade não entra.") : qsTr("Nenhuma indicação. Anote aqui quem trouxe um cliente e quanto você combinou de pagar.") }
        model: raiz.modelo
        delegate: Item {
            id: linha
            required property var modelData
            width: ListView.view.width - 12; height: 52
            Column {
                anchors { left: parent.left; right: botoes.left; rightMargin: 12; verticalCenter: parent.verticalCenter } spacing: 2
                Texto { width: parent.width; tema: raiz.tema; forte: true; text: qsTr("%1 indicou: %2").arg(linha.modelData.quem).arg(linha.modelData.nomeEmpresa) }
                Texto { width: parent.width; tema: raiz.tema; fraco: true; text: [qsTr("Comissão de %1").arg(linha.modelData.regra), linha.modelData.devido, linha.modelData.situacao, linha.modelData.contato].filter(x => x).join(". ") }
            }
            Row {
                id: botoes
                anchors { right: parent.right; verticalCenter: parent.verticalCenter } spacing: 4
                Botao { objectName: "pagarComissao-" + linha.modelData.id; visible: linha.modelData.podePagar; tema: raiz.tema; texto: qsTr("Paguei"); Accessible.name: qsTr("Paguei a comissão de %1").arg(linha.modelData.quem); onAcionado: raiz.dinheiro.pagarComissao(linha.modelData.id) }
                Botao { visible: !linha.modelData.paga; tema: raiz.tema; tipo: "texto"; texto: qsTr("Mudar"); Accessible.name: qsTr("Mudar a indicação de %1").arg(linha.modelData.quem); onAcionado: raiz.dinheiro.novaIndicacao(linha.modelData.id) }
                Botao { visible: !linha.modelData.paga; tema: raiz.tema; tipo: "texto"; texto: qsTr("Apagar"); Accessible.name: qsTr("Apagar a indicação de %1").arg(linha.modelData.quem); onAcionado: raiz.dinheiro.apagarIndicacao(linha.modelData.id, linha.modelData.quem) }
            }
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: raiz.tema.cor.borda }
        }
    }
}
