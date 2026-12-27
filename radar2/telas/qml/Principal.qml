import QtQuick
import QtQuick.Controls.Basic
import "visual"
import "componentes"

// Sabe QUAIS telas existem. COMO o menu aparece e assunto de visual/Moldura.qml.
ApplicationWindow {
    id: janela
    required property var ponte
    required property var tema
    property int atual: 0
    readonly property var menu: [{arquivo: "Inicio", nome: qsTr("Início"), icone: "casa"}, {arquivo: "Buscar", nome: qsTr("Buscar empresas"), icone: "lupa"}, {arquivo: "Novos", nome: qsTr("Negócios recentes"), icone: "relogio"}, {arquivo: "Funil", nome: qsTr("Funil"), icone: "colunas"}, {arquivo: "Agenda", nome: qsTr("Agenda"), icone: "agenda", contador: ponte.inicio.contadores.Agenda}, {arquivo: "Sites", nome: qsTr("Sites"), icone: "janela"}, {arquivo: "Cobrancas", nome: qsTr("Cobranças"), icone: "recibo", contador: ponte.inicio.contadores.Cobrancas}, {arquivo: "Metas", nome: qsTr("Metas"), icone: "bandeira"}, {arquivo: "Indicacoes", nome: qsTr("Indicações"), icone: "pessoas"}, {arquivo: "Modelos", nome: qsTr("Modelos"), icone: "arquivo"}, {arquivo: "Ajustes", nome: qsTr("Ajustes"), icone: "ajustes"}, {arquivo: "Editor", nome: qsTr("Editor"), oculta: true, dentroDe: "Sites"}]
    width: 1440; height: 868; minimumWidth: 1100; minimumHeight: 680
    visible: true
    title: "Radar do Cliente"
    color: tema.cor.fundo

    function irPara(nome) { const i = menu.findIndex(m => m.arquivo === nome); if (i < 0) return; if (i === atual && nome === "Editor") tela.abrir(); else atual = i }

    Moldura {
        id: moldura
        anchors.fill: parent
        tema: janela.tema
        menu: janela.menu
        atual: janela.atual
        onEscolher: indice => janela.atual = indice

        Loader {
            id: tela
            objectName: "tela"
            anchors.fill: parent
            function abrir() { setSource("telas/" + janela.menu[janela.atual].arquivo + ".qml", {tema: janela.tema, ponte: janela.ponte}) }
            Component.onCompleted: abrir()
            Connections { target: janela; function onAtualChanged() { tela.abrir() } }
            Connections { target: tela.item; function onIrPara(nome) { janela.irPara(nome) } }
        }
        Recado {
            Component.onCompleted: { const casa = parent; parent = Qt.binding(() => janela.Overlay.overlay.visible ? janela.Overlay.overlay : casa) }      // com janelinha aberta, o recado fica por cima dela
            z: 100
            comTecla: janela.menu[janela.atual].arquivo !== "Editor"
            tema: janela.tema
            ponte: janela.ponte
            anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 20 }
        }
    }
    Confirmar { tema: janela.tema; ponte: janela.ponte }
    NovoSite { tema: janela.tema; editor: janela.ponte.editor; empresas: janela.ponte.empresas; onIrPara: nome => janela.irPara(nome) }
    Connections { target: janela.ponte.editor; function onAbriu() { janela.irPara("Editor") } }
    Proposta { tema: janela.tema; envio: janela.ponte.envio }
    NovaCobranca { tema: janela.tema; dinheiro: janela.ponte.dinheiro }
    VerCobranca { tema: janela.tema; dinheiro: janela.ponte.dinheiro; envio: janela.ponte.envio }
    PedirIndicacao { tema: janela.tema; dinheiro: janela.ponte.dinheiro }
    Entregar { tema: janela.tema; entrega: janela.ponte.entrega }
    PedirCompromisso { tema: janela.tema; agenda: janela.ponte.agenda }
    EscolherDono { tema: janela.tema; receita: janela.ponte.receita }
    PedirDado { tema: janela.tema; empresas: janela.ponte.empresas }
    IrPara {
        id: irPara
        tema: janela.tema; menu: janela.menu
        onEscolher: indice => janela.atual = indice
    }
    Shortcut { sequence: "Ctrl+K"; onActivated: irPara.open() }
}
