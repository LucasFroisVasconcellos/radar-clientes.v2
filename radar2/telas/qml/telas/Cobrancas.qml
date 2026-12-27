import QtQuick
import QtQuick.Controls.Basic
import "../componentes"

// Quem deve, quem pagou e as mensalidades. O app nunca diz que recebeu: quem marca e ele.
Item {
    id: raiz
    required property var tema
    required property var ponte
    readonly property string titulo: qsTr("Cobranças")
    readonly property var dinheiro: ponte.dinheiro
    readonly property var modelo: dinheiro.modeloCobrancas
    readonly property var listas: ["abertas", "pagas", "canceladas", "mensais"]
    signal irPara(string tela)
    Component.onCompleted: dinheiro.ver("abertas")
    Cabecalho {
        id: cab
        width: parent.width; tema: raiz.tema; titulo: raiz.titulo
        direita: Botao { objectName: "novaCobranca"; tema: raiz.tema; tipo: "principal"; icone: "mais"; texto: qsTr("Nova cobrança"); enabled: raiz.dinheiro.pix === "pronto"; onAcionado: raiz.dinheiro.nova(0, "") }
        filtros: Abas { id: abas; objectName: "abasCobrancas"; tema: raiz.tema; nomes: [qsTr("Em aberto"), qsTr("Pagas"), qsTr("Canceladas"), qsTr("Mensalidades")]; onAtualChanged: raiz.dinheiro.ver(raiz.listas[atual]) }
        opcoes: Texto { objectName: "totalCobrancas"; height: 32; verticalAlignment: Text.AlignVCenter; tema: raiz.tema; forte: true; text: raiz.dinheiro.total }
    }
    Rolagem {
        visible: raiz.dinheiro.pix !== "pronto" || !raiz.modelo.quantas
        anchors { left: parent.left; right: parent.right; top: cab.bottom; bottom: parent.bottom }
        tema: raiz.tema; largura: 900
        Column {
            visible: raiz.dinheiro.pix !== "pronto"; width: parent.width; spacing: 10
            Texto { tema: raiz.tema; forte: true; font.pixelSize: raiz.tema.medida.titulo; text: qsTr("Antes da primeira cobrança"); Accessible.role: Accessible.Heading; Accessible.name: text }
            Texto { width: parent.width; wrapMode: Text.Wrap; tema: raiz.tema; text: raiz.dinheiro.pix === "sem_chave" ? qsTr("Guarde a sua chave Pix em Ajustes, aba Chaves.") : qsTr("Pague um Pix de 1 centavo com o celular e veja se ele cai na sua conta. Assim você sabe que a chave está certa.") }
            Botao { objectName: "pixAjustes"; visible: raiz.dinheiro.pix === "sem_chave"; tema: raiz.tema; tipo: "principal"; texto: qsTr("Abrir os Ajustes"); onAcionado: raiz.irPara("Ajustes") }
            Botao { objectName: "pixTeste"; visible: raiz.dinheiro.pix === "sem_teste"; tema: raiz.tema; tipo: "principal"; texto: qsTr("Fazer o Pix de teste"); onAcionado: raiz.dinheiro.testarPix() }
        }
        Texto { visible: raiz.dinheiro.pix === "pronto" && !raiz.modelo.quantas; width: parent.width; wrapMode: Text.Wrap; tema: raiz.tema; fraco: true; text: raiz.dinheiro.lista === "mensais" ? qsTr("Nenhuma mensalidade. Crie uma em Nova cobrança.") : qsTr("Nada nesta lista.") }
    }
    // As pagas so crescem: lista com modelo, que desenha apenas o que aparece.
    ListView {
        id: lista
        objectName: "listaCobrancas"
        anchors { left: parent.left; top: cab.bottom; bottom: parent.bottom; leftMargin: 16; topMargin: 12 }
        width: Math.min(900, parent.width - 32); visible: raiz.modelo.quantas > 0
        clip: true; boundsBehavior: Flickable.StopAtBounds; keyNavigationEnabled: true
        ScrollBar.vertical: ScrollBar { }
        model: raiz.modelo
        delegate: LinhaLista {
            required property var modelData
            required property int index
            objectName: "cobranca-" + modelData.id
            width: ListView.view.width - 12
            tema: raiz.tema; um: modelData.nome; dois: modelData.detalhe; tres: modelData.quando; quatro: modelData.valor; alerta: modelData.alerta
            onActiveFocusChanged: if (activeFocus) ListView.view.positionViewAtIndex(index, ListView.Contain)
            onClicked: modelData.situacao === "mensal" ? raiz.dinheiro.encerrarMensal(modelData.id, modelData.nome) : raiz.dinheiro.abrir(modelData.id)
        }
        footer: Texto { visible: raiz.dinheiro.lista === "mensais"; height: visible ? 36 : 0; verticalAlignment: Text.AlignBottom; tema: raiz.tema; fraco: true; text: qsTr("Clique em uma para encerrar.") }
    }
}
