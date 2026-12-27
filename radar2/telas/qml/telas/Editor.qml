import QtQuick
import QtQuick.Controls.Basic
import "../componentes"

// Tudo aqui dentro: painel a esquerda, site a direita. O navegador do Windows so abre em "Ver site pronto".
Item {
    id: raiz
    required property var tema
    required property var ponte
    readonly property string titulo: qsTr("Editor do site")
    readonly property var editor: ponte.editor
    readonly property int lado: 360
    property bool celular: false
    property bool caiu: false
    signal irPara(string tela)

    Component.onCompleted: if (editor.aberto) { editor.abrir(); site.abrir() }
    Component.onDestruction: { ponte.envio.sair(); editor.sair() }

    Connections {
        target: raiz.editor
        // O clique veio do site: mostra o campo certo.
        function onEscolhido(ident) { abas.atual = 0; Qt.callLater(secoes.focar) }
        function onEscolhaMudou() { if (site.item && raiz.editor.alvo.id) site.item.runJavaScript("window.mostrarParte && mostrarParte('" + raiz.editor.alvo.id + "')") }
    }
    Shortcut { sequences: [StandardKey.Undo]; onActivated: raiz.editor.desfazer() }
    Shortcut { sequences: ["Ctrl+Y", "Ctrl+Shift+Z"]; onActivated: raiz.editor.refazer() }

    Cabecalho {
        id: cab
        width: parent.width; height: 56; tema: raiz.tema; titulo: raiz.editor.nome || raiz.titulo
        acima: [
            Texto { visible: raiz.editor.aberto; height: 32; verticalAlignment: Text.AlignVCenter; tema: raiz.tema; fraco: true; text: raiz.editor.dados.situacaoNome ?? "" },
            Botao { objectName: "desfazer"; visible: raiz.editor.aberto; enabled: !!raiz.editor.pode.desfazer; tema: raiz.tema; tipo: "texto"; texto: qsTr("Desfazer"); onAcionado: raiz.editor.desfazer() },
            Botao { objectName: "refazer"; visible: raiz.editor.aberto; enabled: !!raiz.editor.pode.refazer; tema: raiz.tema; tipo: "texto"; texto: qsTr("Refazer"); onAcionado: raiz.editor.refazer() }
        ]
        direita: [
            Botao { visible: raiz.editor.aberto; tema: raiz.tema; tipo: "texto"; texto: raiz.celular ? qsTr("Ver como computador") : qsTr("Ver como celular"); onAcionado: raiz.celular = !raiz.celular },
            Botao { objectName: "aprovar"; visible: raiz.editor.aberto && raiz.editor.dados.situacao !== "entregue"; tema: raiz.tema; texto: raiz.editor.dados.situacao === "aprovado" ? qsTr("Voltar a rascunho") : qsTr("Aprovar"); onAcionado: raiz.editor.aprovar(raiz.editor.dados.situacao !== "aprovado") },
            Botao { visible: raiz.editor.aberto; tema: raiz.tema; texto: qsTr("Ver site pronto"); onAcionado: raiz.editor.verPronto() },
            Botao { objectName: "enviar"; visible: raiz.editor.aberto; tema: raiz.tema; tipo: "principal"; texto: qsTr("Enviar"); onAcionado: envio.open() }
        ]
    }
    Column {
        visible: !raiz.editor.aberto; anchors.centerIn: parent; spacing: 12
        Texto { anchors.horizontalCenter: parent.horizontalCenter; tema: raiz.tema; forte: true; font.pixelSize: raiz.tema.medida.titulo; text: qsTr("Nenhum site aberto") }
        Botao { anchors.horizontalCenter: parent.horizontalCenter; tema: raiz.tema; tipo: "principal"; texto: qsTr("Escolher um site"); onAcionado: raiz.irPara("Sites") }
    }
    Rectangle {
        id: painel
        visible: raiz.editor.aberto
        anchors { top: cab.bottom; bottom: parent.bottom } width: raiz.lado; color: raiz.tema.cor.painel
        Abas { id: abas; objectName: "abasEditor"; x: 16; y: 4; tema: raiz.tema; nomes: [qsTr("Seções"), qsTr("Visual"), qsTr("Dados"), qsTr("Versões")] }
        Rectangle { id: risco; y: 40; width: parent.width; height: 1; color: raiz.tema.cor.borda }
        Item {
            anchors { left: parent.left; right: parent.right; top: risco.bottom; bottom: conversa.top }
            PainelSecoes { id: secoes; objectName: "painelSecoes"; anchors.fill: parent; visible: abas.atual === 0; tema: raiz.tema; editor: raiz.editor }
            Loader { anchors.fill: parent; active: abas.atual === 1; sourceComponent: PainelSite { tema: raiz.tema; editor: raiz.editor } }
            Loader { anchors.fill: parent; active: abas.atual === 2; sourceComponent: PainelSite { tema: raiz.tema; editor: raiz.editor; visual: false } }
            Loader {
                anchors.fill: parent; active: abas.atual === 3
                sourceComponent: ListView {
                    objectName: "versoes"
                    topMargin: 8; clip: true; boundsBehavior: Flickable.StopAtBounds; model: raiz.editor.modeloVersoes
                    ScrollBar.vertical: ScrollBar { }
                    delegate: Item {
                        id: versao
                        required property var modelData
                        width: ListView.view.width; height: 48
                        Image { id: mini; objectName: "miniatura"; visible: !!versao.modelData.miniatura; x: 16; y: 6; width: visible ? 48 : 0; height: 36; asynchronous: true; sourceSize.width: 96; source: versao.modelData.miniatura; Accessible.role: Accessible.Graphic; Accessible.name: qsTr("Foto do site nesta versão") }
                        Texto { x: mini.visible ? 72 : 16; y: 7; width: parent.width - x - voltar.width - 24; tema: raiz.tema; forte: versao.modelData.atual; text: versao.modelData.resumo }
                        Texto { x: mini.visible ? 72 : 16; y: 25; tema: raiz.tema; fraco: true; text: versao.modelData.quando }
                        Botao { id: voltar; visible: !versao.modelData.atual; anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter } tema: raiz.tema; tipo: "texto"; texto: qsTr("Voltar para esta"); Accessible.name: qsTr("%1: %2").arg(texto).arg(versao.modelData.resumo); onAcionado: raiz.editor.voltarPara(versao.modelData.numero) }
                        Texto { visible: versao.modelData.atual; anchors { right: parent.right; rightMargin: 20; verticalCenter: parent.verticalCenter } tema: raiz.tema; fraco: true; text: qsTr("Agora") }
                    }
                }
            }
        }
        ConversaSite { id: conversa; anchors { left: parent.left; right: parent.right; bottom: parent.bottom } tema: raiz.tema; editor: raiz.editor }
        Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: raiz.tema.cor.borda }
    }
    // Atras de um fundo opaco: a foto precisa ser desenhada, mas nao vista.
    Loader {
        id: estudio
        objectName: "estudio"
        z: -2
        function acabou(certo, cortada) { source = ""; raiz.ponte.envio.fotografada(certo, cortada) }
        Connections { target: raiz.ponte.envio; function onFotografar(pedido) { estudio.setSource("../componentes/FotoDoSite.qml", pedido) } }
        Connections {
            target: estudio.item
            function onPronta() { estudio.acabou(true, estudio.item.cortada) }
            function onFalhou() { estudio.acabou(false, false) }
        }
    }
    EnviarSite { id: envio; tema: raiz.tema; envio: raiz.ponte.envio; entrega: raiz.ponte.entrega; nome: raiz.editor.nome }
    Rectangle { z: -1; anchors.fill: parent; color: raiz.tema.cor.quadro }
    Loader {
        id: site
        objectName: "site"
        visible: !raiz.caiu
        x: raiz.lado + 16 + (raiz.width - raiz.lado - 32 - width) / 2; y: 72; height: parent.height - 88
        width: raiz.celular ? 390 : parent.width - raiz.lado - 32
        function abrir() { raiz.caiu = false; setSource("../componentes/SiteNoEditor.qml", {endereco: raiz.editor.endereco, profile: raiz.editor.perfil}) }
        Connections { target: site.item; function onCaiu() { raiz.caiu = true } }
    }
    Column {
        objectName: "siteCaiu"
        visible: raiz.caiu; x: raiz.lado; width: raiz.width - raiz.lado; anchors.verticalCenter: parent.verticalCenter; spacing: 12
        Texto { anchors.horizontalCenter: parent.horizontalCenter; tema: raiz.tema; text: qsTr("O site não abriu aqui. Suas mudanças estão guardadas.") }
        Botao { anchors.horizontalCenter: parent.horizontalCenter; tema: raiz.tema; texto: qsTr("Tentar de novo"); onAcionado: site.abrir() }
    }
}
