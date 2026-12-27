import QtQuick
import QtQuick.Controls.Basic
import "../componentes"

// Empresas abertas ha pouco, da base mensal. A data da base fica sempre no topo.
Item {
    id: raiz
    required property var tema
    required property var ponte
    readonly property string titulo: qsTr("Negócios recentes")
    readonly property var receita: ponte.receita
    readonly property var base: receita.base
    signal irPara(string tela)
    Component.onCompleted: receita.atualizar()
    Shortcut { sequences: [StandardKey.Find]; onActivated: if (ramo.visible) ramo.forceActiveFocus() }
    BaixarReceita { id: baixar; tema: raiz.tema; receita: raiz.receita; busca: raiz.ponte.buscar }

    Cabecalho {
        id: cab
        width: parent.width; height: raiz.base.ate ? 100 : 56; tema: raiz.tema; titulo: raiz.titulo
        acima: Texto { objectName: "dataDaBase"; height: 32; verticalAlignment: Text.AlignVCenter; tema: raiz.tema; fraco: true; text: raiz.base.ate ?? "" }
        direita: Botao { objectName: "baixarBase"; visible: !raiz.receita.ocupado && !raiz.receita.parada && !!raiz.base.ate; tema: raiz.tema; texto: qsTr("Baixar de novo"); onAcionado: baixar.open() }
        filtros: [
            Escolha { objectName: "novos-cidade"; visible: !!raiz.base.ate; tema: raiz.tema; rotulo: qsTr("Cidade"); model: raiz.base.cidades ?? []; currentIndex: model.findIndex(c => c.id === raiz.receita.filtro.cidade); onActivated: raiz.receita.filtrar("cidade", currentValue) },
            Escolha { objectName: "novos-dias"; visible: !!raiz.base.ate; tema: raiz.tema; rotulo: qsTr("Abertas"); model: [30, 60, 90, 180].map(n => ({id: n, nome: qsTr("nos últimos %1 dias").arg(n)})); currentIndex: model.findIndex(d => d.id === raiz.receita.filtro.dias); onActivated: raiz.receita.filtrar("dias", currentValue) },
            Escolha { objectName: "novos-telefone"; visible: !!raiz.base.ate; tema: raiz.tema; rotulo: qsTr("Telefone"); model: [{id: true, nome: qsTr("só com")}, {id: false, nome: qsTr("tanto faz")}]; currentIndex: raiz.receita.filtro.telefone ? 0 : 1; onActivated: raiz.receita.filtrar("telefone", currentValue) },
            Campo { id: ramo; objectName: "novos-ramo"; visible: !!raiz.base.ate; tema: raiz.tema; icone: "lupa"; width: Math.max(120, Math.min(220, raiz.width - 620)); nome: qsTr("Ramo ou nome"); placeholderText: qsTr("Ramo ou nome"); text: raiz.receita.filtro.ramo; onTextEdited: espera.restart(); Timer { id: espera; interval: 300; onTriggered: raiz.receita.filtrar("ramo", ramo.text) } }
        ]
    }
    Column {
        id: avisos
        anchors { left: parent.left; right: parent.right; top: cab.bottom; margins: 16 } spacing: 12
        Column {
            visible: !raiz.base.ate && !raiz.receita.ocupado && !raiz.receita.parada; width: Math.min(620, parent.width); spacing: 12
            Texto { width: parent.width; wrapMode: Text.Wrap; tema: raiz.tema; text: qsTr("Aqui aparecem as empresas que abriram há pouco nas suas cidades. Quem acabou de abrir pode ainda não ter site.") }
            Texto { width: parent.width; wrapMode: Text.Wrap; tema: raiz.tema; fraco: true; text: qsTr("Os dados são públicos, da Receita Federal, e saem uma vez por mês. São uns 8 GB para baixar; o app guarda só as suas cidades e apaga o resto.") }
            Botao { objectName: "baixarPrimeira"; tema: raiz.tema; tipo: "principal"; texto: qsTr("Escolher as cidades e baixar"); onAcionado: baixar.open() }
        }
        Column {
            objectName: "andamento"
            visible: raiz.receita.ocupado; width: parent.width; spacing: 8
            Row {
                spacing: 12
                Texto { objectName: "progressoReceita"; height: 32; verticalAlignment: Text.AlignVCenter; tema: raiz.tema; forte: true; text: raiz.receita.progresso }
                Botao { objectName: "pararReceita"; tema: raiz.tema; texto: qsTr("Parar"); Accessible.name: qsTr("Parar de baixar a base"); onAcionado: raiz.receita.parar() }
            }
            Rectangle {
                width: Math.min(620, parent.width); height: 6; radius: 3; color: raiz.tema.cor.borda
                Accessible.role: Accessible.ProgressBar; Accessible.name: qsTr("%1 por cento").arg(Math.round(raiz.receita.fracao * 100))
                Rectangle { width: parent.width * raiz.receita.fracao; height: parent.height; radius: 3; color: raiz.tema.cor.principal }
            }
            Texto { tema: raiz.tema; fraco: true; text: qsTr("Pode usar o resto do app enquanto isso. Se fechar, ele continua depois de onde parou.") }
        }
        Row {
            visible: !!raiz.receita.parada && !raiz.receita.perguntas.length; spacing: 8
            Texto { height: 32; verticalAlignment: Text.AlignVCenter; tema: raiz.tema; text: raiz.receita.parada }
            Botao { objectName: "continuarReceita"; tema: raiz.tema; tipo: "principal"; texto: qsTr("Continuar"); onAcionado: raiz.receita.continuar() }
            Botao { objectName: "desistirReceita"; tema: raiz.tema; tipo: "texto"; texto: qsTr("Desistir"); onAcionado: raiz.receita.desistir() }
        }
        Repeater {
            model: raiz.receita.perguntas
            delegate: Row {
                id: pergunta
                required property var modelData
                spacing: 8
                Texto { height: 32; verticalAlignment: Text.AlignVCenter; tema: raiz.tema; text: qsTr("Qual destas é %1, %2?").arg(pergunta.modelData.nome).arg(pergunta.modelData.uf) }
                Escolha { id: resposta; objectName: "qualCidade"; width: 220; implicitHeight: raiz.tema.medida.controle; tema: raiz.tema; model: pergunta.modelData.opcoes; Accessible.name: qsTr("Cidade na lista da Receita: %1").arg(displayText) }
                Botao { objectName: "responderCidade"; tema: raiz.tema; texto: qsTr("É esta"); onAcionado: raiz.receita.responder(pergunta.modelData.uf, pergunta.modelData.nome, resposta.currentValue) }
            }
        }
        Row {
            visible: !!raiz.base.novo && !raiz.receita.ocupado && !raiz.receita.parada; spacing: 8
            Texto { objectName: "mesNovo"; height: 32; verticalAlignment: Text.AlignVCenter; tema: raiz.tema; text: raiz.base.novo ?? "" }
            Botao { tema: raiz.tema; texto: qsTr("Baixar"); Accessible.name: qsTr("Baixar a base nova"); onAcionado: baixar.open() }
        }
        Texto { objectName: "totalNovos"; visible: !!raiz.base.ate; width: parent.width; wrapMode: Text.Wrap; tema: raiz.tema; fraco: true; text: raiz.receita.total }
    }
    ListView {
        id: lista
        objectName: "listaNovos"
        anchors { left: parent.left; right: parent.right; top: avisos.bottom; topMargin: 4; bottom: parent.bottom; leftMargin: 16; rightMargin: 16 }
        visible: !!raiz.base.ate; clip: true; boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { }
        model: raiz.receita.modeloNovos
        delegate: Item {
            id: linha
            required property var modelData
            width: ListView.view.width - 12; height: 52
            Column {
                anchors { left: parent.left; right: quando.left; rightMargin: 12; verticalCenter: parent.verticalCenter } spacing: 2
                Texto { width: parent.width; tema: raiz.tema; forte: true; text: linha.modelData.nome }
                Texto { width: parent.width; tema: raiz.tema; fraco: true; text: linha.modelData.detalhe }
            }
            Texto { id: quando; anchors { right: parent.right; rightMargin: 128; verticalCenter: parent.verticalCenter } tema: raiz.tema; fraco: true; text: linha.modelData.abriu }
            Botao {
                objectName: "guardar-" + linha.modelData.cnpj
                anchors { right: parent.right; verticalCenter: parent.verticalCenter } width: 112; tema: raiz.tema; tipo: linha.modelData.guardada ? "texto" : "secundario"
                texto: linha.modelData.guardada ? qsTr("Abrir a ficha") : qsTr("Guardar"); Accessible.name: texto + ": " + linha.modelData.nome
                onAcionado: linha.modelData.guardada ? (raiz.receita.ver(linha.modelData.cnpj) && raiz.irPara("Buscar")) : raiz.receita.guardar(linha.modelData.cnpj)
            }
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: raiz.tema.cor.borda }
        }
    }
}
