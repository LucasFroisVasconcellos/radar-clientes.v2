import QtQuick
import QtQuick.Controls.Basic
import "../componentes"

// Uma coluna por etapa. Arrastar o cartao ou usar as setas com Ctrl muda a etapa; Perdido e Nao contatar ficam recolhidas.
Item {
    id: raiz
    required property var tema
    required property var ponte
    readonly property string titulo: qsTr("Funil")
    readonly property var empresas: ponte.empresas
    signal irPara(string tela)
    property var abertas: ({})
    readonly property var colunas: empresas.colunas
    readonly property int recolhidas: colunas.filter(c => fechada(c.etapa)).length
    readonly property real larguraColuna: Math.max(200, (quadro.width - 24 - recolhidas * 48 - (colunas.length - recolhidas) * 8) / Math.max(1, colunas.length - recolhidas))
    function fechada(etapa) { return (etapa === "perdido" || etapa === "nao_contatar") && !abertas[etapa] }

    function posicaoDe(modelo, valor) { return Math.max(0, modelo.findIndex(x => x.id === (valor ?? modelo[0].id))) }
    component Filtro: Escolha {
        required property string campo
        tema: raiz.tema
        currentIndex: raiz.posicaoDe(model, raiz.empresas.filtro[campo])
        onActivated: indice => { raiz.empresas.filtrar(campo, model[indice].id); currentIndex = Qt.binding(() => raiz.posicaoDe(model, raiz.empresas.filtro[campo])) }
    }
    Component.onCompleted: empresas.abrirTela("Funil")
    Shortcut { sequences: [StandardKey.Find]; onActivated: procurar.forceActiveFocus() }
    FormEmpresa { id: form; tema: raiz.tema; empresas: raiz.empresas }

    Cabecalho {
        id: cab
        width: parent.width; tema: raiz.tema; titulo: raiz.titulo
        acima: Campo { id: procurar; objectName: "procurar"; tema: raiz.tema; icone: "lupa"; width: 260; placeholderText: qsTr("Procurar no funil"); text: raiz.empresas.filtro.texto ?? ""; onTextEdited: raiz.empresas.filtrar("texto", text) }
        direita: Botao { objectName: "novaEmpresa"; tema: raiz.tema; tipo: "principal"; icone: "mais"; texto: qsTr("Nova empresa"); onAcionado: form.abrir(null) }
        filtros: [
            Filtro { campo: "cidade"; rotulo: qsTr("Cidade"); model: raiz.empresas.cidades },
            Filtro { campo: "ramo"; rotulo: qsTr("Ramo"); model: raiz.empresas.ramos },
            Filtro { campo: "situacao"; rotulo: qsTr("Site"); model: raiz.empresas.situacoes },
            Filtro { campo: "nota_minima"; rotulo: qsTr("Nota"); model: [{id: 0, nome: qsTr("todas")}, {id: 50, nome: qsTr("50 ou mais")}, {id: 75, nome: qsTr("75 ou mais")}] },
            Filtro { campo: "passo"; rotulo: qsTr("Próximo passo"); model: [{id: "", nome: qsTr("qualquer")}, {id: "hoje", nome: qsTr("hoje")}, {id: "atrasado", nome: qsTr("atrasado")}] }
        ]
        opcoes: Ordem { tema: raiz.tema; atual: raiz.empresas.filtro.ordem ?? ""; opcoes: [{id: "passo", nome: qsTr("Próximo passo")}, {id: "nota", nome: qsTr("Maior nota")}, {id: "nome", nome: qsTr("Nome")}, {id: "recente", nome: qsTr("Mudou por último")}]; onEscolhida: id => raiz.empresas.filtrar("ordem", id) }
    }
    Rectangle { anchors { left: parent.left; right: parent.right; top: cab.bottom; bottom: parent.bottom } color: raiz.tema.cor.quadro }
    Flickable {
        id: quadro
        anchors { left: parent.left; right: parent.right; top: cab.bottom; bottom: parent.bottom }
        contentWidth: linha.width + 24; clip: true; boundsBehavior: Flickable.StopAtBounds
        ScrollBar.horizontal: ScrollBar { }
        Row {
            id: linha
            x: 16; y: 12; spacing: 8; height: quadro.height - 28
            Repeater {
                model: raiz.colunas
                delegate: Item {
                    id: coluna
                    required property var modelData
                    readonly property bool fechada: raiz.fechada(modelData.etapa)
                    width: fechada ? 40 : raiz.larguraColuna; height: linha.height
                    DropArea { id: alvo; anchors.fill: parent; keys: ["empresa"]; onDropped: gesto => { const id = gesto.source.empresaId, etapa = coluna.modelData.etapa; Qt.callLater(() => raiz.empresas.mudarEtapa(id, etapa)) } }
                    AbstractButton {
                        visible: coluna.fechada
                        anchors.fill: parent
                        Accessible.name: qsTr("Abrir %1, %2 empresas").arg(coluna.modelData.nome).arg(coluna.modelData.total)
                        onClicked: { const a = Object.assign({}, raiz.abertas); a[coluna.modelData.etapa] = true; raiz.abertas = a }
                        background: Rectangle { radius: raiz.tema.medida.raio; color: alvo.containsDrag ? raiz.tema.cor.escolhido : raiz.tema.cor.superficie; border.width: parent.visualFocus ? 2 : 1; border.color: parent.visualFocus ? raiz.tema.cor.foco : raiz.tema.cor.borda }
                        Icone { y: 12; anchors.horizontalCenter: parent.horizontalCenter; nome: "direita"; tamanho: 14; cor: raiz.tema.cor.texto2 }
                        Texto { y: 38; anchors.horizontalCenter: parent.horizontalCenter; tema: raiz.tema; fraco: true; text: coluna.modelData.total }
                        Texto { x: 27; y: 64; transformOrigin: Item.TopLeft; rotation: 90; tema: raiz.tema; text: coluna.modelData.nome }
                    }
                    Item {
                        visible: !coluna.fechada
                        width: parent.width; height: 42
                        Texto { x: 4; tema: raiz.tema; forte: true; text: coluna.modelData.nome }
                        Texto { anchors { right: parent.right; rightMargin: 4 } tema: raiz.tema; fraco: true; text: coluna.modelData.total }
                        Texto { x: 4; y: 18; tema: raiz.tema; fraco: true; text: coluna.modelData.soma }
                    }
                    Rectangle { visible: !coluna.fechada && alvo.containsDrag; anchors { fill: parent; topMargin: 44 } radius: 8; color: raiz.tema.cor.escolhido }
                    ListView {
                        visible: !coluna.fechada
                        anchors { fill: parent; topMargin: 48 }
                        objectName: "coluna-" + coluna.modelData.etapa; model: coluna.modelData.cartoes; spacing: 8; clip: !raiz.arrastando; boundsBehavior: Flickable.StopAtBounds
                        delegate: Cartao { width: ListView.view.width; tema: raiz.tema; escolhida: raiz.empresas.escolhida.id === empresa.id; palco: raiz; onEscolher: raiz.empresas.escolher(empresa.id); onMover: passo => raiz.mover(empresa, passo); onAbrir: raiz.irPara("Buscar"); Component.onCompleted: if (empresa.id === raiz.seguir) { raiz.seguir = 0; forceActiveFocus() } }
                    }
                }
            }
        }
    }
    property bool arrastando: false
    property int seguir: 0      // o foco do teclado acompanha o cartao na coluna nova
    function mover(empresa, passo) {
        const ordem = empresas.etapas.map(x => x.id), i = ordem.indexOf(empresa.etapa) + passo
        if (i >= 0 && i < 5) { seguir = empresa.id; empresas.mudarEtapa(empresa.id, ordem[i]) }
    }
}
