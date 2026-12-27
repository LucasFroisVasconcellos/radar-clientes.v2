import QtQuick
import QtQuick.Controls.Basic
import "../componentes"

// Hoje primeiro, depois os numeros do mes. Cada numero abre a lista que o forma.
Item {
    id: raiz
    required property var tema
    required property var ponte
    readonly property string titulo: qsTr("Início")
    readonly property var dados: ponte.inicio
    readonly property var r: dados.resumo
    readonly property int paradas: ponte.dados.totalParadas
    signal irPara(string tela)
    Component.onCompleted: { dados.abrirNumero(""); dados.atualizar() }
    function abrirFicha(id) { if (id) { ponte.empresas.abrirTela("Buscar"); ponte.empresas.escolher(id); irPara("Buscar") } }

    component Linha: AbstractButton {
        id: linha
        property string um
        property string dois
        property string tres
        property bool alerta: false
        width: parent ? parent.width : 0; height: 44
        Accessible.role: Accessible.Button; Accessible.name: [um, dois, tres].filter(x => x).join(", ")
        background: Rectangle {
            color: linha.hovered ? raiz.tema.cor.passar : "transparent"
            border.width: linha.visualFocus ? 2 : 0; border.color: raiz.tema.cor.foco; radius: raiz.tema.medida.raio
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: raiz.tema.cor.borda }
        }
        contentItem: Item {
            Texto { id: direita; anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter } tema: raiz.tema; color: linha.alerta ? raiz.tema.cor.perigo : raiz.tema.cor.texto; text: linha.tres }
            Texto { id: nome; x: 8; anchors.verticalCenter: parent.verticalCenter; width: Math.min(implicitWidth, parent.width - direita.width - 24); tema: raiz.tema; forte: true; text: linha.um }
            Texto { anchors { left: nome.right; leftMargin: 10; right: direita.left; rightMargin: 10; verticalCenter: parent.verticalCenter } tema: raiz.tema; fraco: true; text: linha.dois }
        }
    }
    component Titulo: Texto { tema: raiz.tema; forte: true; font.pixelSize: raiz.tema.medida.titulo; Accessible.role: Accessible.Heading; Accessible.name: text }

    Cabecalho { id: cab; width: parent.width; height: 56; tema: raiz.tema; titulo: raiz.titulo }
    Rolagem {
        id: corpo
        anchors { left: parent.left; right: lado.visible ? lado.left : parent.right; top: cab.bottom; bottom: parent.bottom }
        tema: raiz.tema; largura: 820

        Column {
            visible: raiz.r.vazio; width: parent.width; spacing: 4
            Titulo { text: qsTr("Para começar"); bottomPadding: 8 }
            Repeater {
                model: raiz.r.passos
                delegate: Linha { required property var modelData; required property int index; objectName: "passo-" + index; um: (index + 1) + ". " + modelData.texto; tres: qsTr("Abrir"); onClicked: raiz.irPara(modelData.tela) }
            }
        }
        Column {
            visible: !raiz.r.vazio; width: parent.width; spacing: 4
            Titulo { text: qsTr("Hoje"); bottomPadding: 8 }
            Texto { visible: raiz.r.hoje.length === 0; tema: raiz.tema; fraco: true; text: qsTr("Nada marcado para hoje.") }
            Repeater {
                model: raiz.r.hoje
                delegate: Linha { required property var modelData; um: modelData.titulo; dois: modelData.detalhe; tres: modelData.atrasado ? qsTr("atrasado, %1").arg(modelData.quando) : modelData.quando; alerta: modelData.atrasado; onClicked: modelData.tipo === "cobranca" ? raiz.irPara("Cobrancas") : modelData.empresa_id ? raiz.abrirFicha(modelData.empresa_id) : raiz.irPara("Agenda") }
            }
        }
        Linha { objectName: "avisoCopia"; visible: !!raiz.ponte.dados.copia.aviso; um: qsTr("Cópia de segurança"); dois: raiz.ponte.dados.copia.aviso; tres: qsTr("Abrir"); onClicked: raiz.irPara("Ajustes") }
        Column {
            visible: !raiz.r.vazio; width: parent.width; spacing: 4
            Titulo { text: qsTr("Neste mês"); bottomPadding: 8 }
            Repeater {
                model: raiz.r.mes
                delegate: Linha { required property var modelData; objectName: "numero-" + modelData.id; um: modelData.nome; tres: modelData.escrito; alerta: modelData.id === "atrasado" && modelData.valor > 0; onClicked: raiz.dados.abrirNumero(modelData.id) }
            }
        }
        Column {
            visible: raiz.r.metas.length > 0; width: parent.width; spacing: 4
            Titulo { text: qsTr("Metas do mês"); bottomPadding: 8 }
            Repeater { model: raiz.r.metas; delegate: Linha { required property var modelData; um: modelData; onClicked: raiz.irPara("Metas") } }
        }
        Column {
            objectName: "paradas"
            visible: raiz.paradas > 0; width: parent.width; spacing: 4
            Titulo { text: qsTr("Paradas há 6 meses") }
            Texto { width: parent.width; bottomPadding: 8; tema: raiz.tema; fraco: true; wrapMode: Text.Wrap; text: qsTr("Ainda precisa destas empresas? Nada é apagado sem o seu ok.") }
            Repeater {
                model: raiz.ponte.dados.primeirasParadas
                delegate: Item {
                    id: parada
                    required property var modelData
                    width: parent.width; height: 48
                    Column {
                        anchors { left: parent.left; leftMargin: 8; right: decidir.left; rightMargin: 12; verticalCenter: parent.verticalCenter } spacing: 2
                        Texto { width: parent.width; tema: raiz.tema; forte: true; text: parada.modelData.nome }
                        Texto { width: parent.width; tema: raiz.tema; fraco: true; text: qsTr("%1, %2, desde %3").arg(parada.modelData.cidade).arg(parada.modelData.etapa).arg(parada.modelData.desde) }
                    }
                    Row {
                        id: decidir
                        anchors { right: parent.right; verticalCenter: parent.verticalCenter } spacing: 4
                        Botao { objectName: "ver-" + parada.modelData.id; tema: raiz.tema; tipo: "texto"; texto: qsTr("Ver"); Accessible.name: qsTr("Ver %1").arg(parada.modelData.nome); onAcionado: raiz.abrirFicha(parada.modelData.id) }
                        Botao { objectName: "manter-" + parada.modelData.id; tema: raiz.tema; tipo: "texto"; texto: qsTr("Manter"); Accessible.name: qsTr("Manter %1").arg(parada.modelData.nome); onAcionado: raiz.ponte.dados.manter([parada.modelData.id]) }
                        Botao { objectName: "apagarParada-" + parada.modelData.id; enabled: !raiz.ponte.dados.ocupado; tema: raiz.tema; tipo: "texto"; texto: qsTr("Apagar"); Accessible.name: qsTr("Apagar %1").arg(parada.modelData.nome); onAcionado: raiz.ponte.dados.apagar([parada.modelData.id]) }
                    }
                    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: raiz.tema.cor.borda }
                }
            }
            Row {
                visible: raiz.paradas > 1; topPadding: 8; spacing: 8
                Botao { objectName: "manterTodas"; tema: raiz.tema; texto: qsTr("Manter todas (%1)").arg(raiz.paradas); onAcionado: raiz.ponte.dados.manterParadas() }
                Botao { objectName: "apagarTodas"; enabled: !raiz.ponte.dados.ocupado; tema: raiz.tema; tipo: "texto"; texto: qsTr("Apagar todas (%1)").arg(raiz.paradas); onAcionado: raiz.ponte.dados.apagarParadas() }
            }
        }
        Texto { visible: !!raiz.r.saldo; tema: raiz.tema; fraco: true; text: qsTr("Restam %1 buscas do Serper.").arg(raiz.r.saldo) }
        Texto { objectName: "cotaImagens"; visible: !raiz.r.vazio; tema: raiz.tema; fraco: true; text: raiz.r.imagens }
    }
    Rectangle {
        id: lado
        objectName: "listaDoNumero"
        visible: !!raiz.dados.aberto.id
        anchors.right: parent.right; width: raiz.tema.medida.ficha; height: parent.height; color: raiz.tema.cor.painel
        Rectangle { width: 1; height: parent.height; color: raiz.tema.cor.borda }
        Titulo { x: 20; y: 16; text: raiz.dados.aberto.nome ?? "" }
        Botao { anchors { right: parent.right; rightMargin: 12 } y: 12; tema: raiz.tema; tipo: "texto"; icone: "fechar"; Accessible.name: qsTr("Fechar a lista"); onAcionado: raiz.dados.abrirNumero("") }
        ListView {
            objectName: "linhasDoNumero"
            anchors { fill: parent; topMargin: 56; leftMargin: 12; rightMargin: 12 }
            clip: true; model: raiz.dados.aberto.linhas ?? []; boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { }
            delegate: Linha { required property var modelData; width: ListView.view.width; um: modelData.nome; dois: modelData.detalhe; tres: modelData.valor; onClicked: raiz.abrirFicha(modelData.empresa_id) }
            Texto { visible: parent.count === 0; x: 8; y: 8; tema: raiz.tema; fraco: true; text: qsTr("Nada neste mês ainda.") }
        }
    }
}
