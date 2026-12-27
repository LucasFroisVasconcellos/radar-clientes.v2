import QtQuick
import QtQuick.Dialogs

// Fazer uma proposta, ou enviar uma que ja esta pronta. A pronta nao muda.
Janelinha {
    id: proposta
    objectName: "proposta"
    required property var envio
    property var p: ({})
    property var precos: []
    readonly property bool pronta: !!p.id
    readonly property var padrao: precos.find(x => x.id === modelo.currentValue) ?? ({})
    title: pronta ? qsTr("Proposta de %1 para %2").arg(p.total).arg(p.nome) : qsTr("Proposta para %1").arg(p.nome ?? "")
    width: Math.min(560, parent ? parent.width - 48 : 560)
    primeiro: pronta ? conversar : total.campo
    function encher() { total.texto = padrao.preco ?? ""; prazo.texto = padrao.prazo ?? ""; ajustes.texto = padrao.ajustes ?? ""; incluso.text = padrao.incluso ?? "" }
    Connections {
        target: proposta.envio
        function onPedirProposta(p) {
            proposta.p = p
            if (!p.id) { proposta.precos = proposta.envio.precos(); modelo.currentIndex = Math.max(0, proposta.precos.findIndex(x => x.id === p.modelo)); proposta.encher() }
            else texto.text = p.mensagem
            proposta.open()
        }
    }
    // ---- fazer
    Row {
        visible: !proposta.pronta; spacing: 12
        Column {
            spacing: 4
            Texto { tema: proposta.tema; fraco: true; text: qsTr("Modelo") }
            Escolha { id: modelo; objectName: "proposta-modelo"; width: 130; implicitHeight: proposta.tema.medida.controle; tema: proposta.tema; model: proposta.precos; Accessible.name: qsTr("Modelo: %1").arg(displayText); onActivated: proposta.encher() }
        }
        CampoNome { id: total; objectName: "proposta-total"; width: 120; tema: proposta.tema; rotulo: qsTr("Preço em reais"); limite: 14 }
        CampoNome { id: prazo; objectName: "proposta-prazo"; width: 100; tema: proposta.tema; rotulo: qsTr("Prazo em dias"); limite: 2 }
        CampoNome { id: ajustes; objectName: "proposta-ajustes"; width: 100; tema: proposta.tema; rotulo: qsTr("Ajustes"); limite: 2 }
    }
    Column {
        visible: !proposta.pronta; spacing: 4
        Texto { tema: proposta.tema; fraco: true; text: qsTr("Pagamento") }
        Escolha { id: pagar; width: 260; implicitHeight: proposta.tema.medida.controle; tema: proposta.tema; model: proposta.envio.pagamentos; Accessible.name: qsTr("Pagamento: %1").arg(displayText) }
    }
    Column {
        visible: !proposta.pronta; width: parent.width; spacing: 4
        Texto { tema: proposta.tema; fraco: true; text: qsTr("O que está incluso, um por linha") }
        CampoLongo { id: incluso; objectName: "proposta-incluso"; width: parent.width; tema: proposta.tema; nome: qsTr("O que está incluso, um por linha") }
    }
    Texto { visible: !proposta.pronta; width: parent.width; wrapMode: Text.Wrap; tema: proposta.tema; fraco: true; text: proposta.p.temFoto ? qsTr("Vale por 7 dias. A foto do site vai junto.") : qsTr("Vale por 7 dias. Vai sem a foto do site: para ela ir, tire a foto de computador no editor, em Enviar.") }
    // ---- pronta
    Texto { visible: proposta.pronta; tema: proposta.tema; fraco: true; text: proposta.p.validade ?? "" }
    CampoLongo { id: texto; objectName: "mensagemProposta"; visible: proposta.pronta; width: parent.width; tema: proposta.tema; nome: qsTr("Mensagem para enviar") }
    Texto { visible: proposta.pronta; width: parent.width; wrapMode: Text.Wrap; tema: proposta.tema; fraco: true; text: qsTr("O WhatsApp não recebe o arquivo sozinho. Abra a pasta e arraste o PDF para a conversa.") }
    FileDialog { id: salvar; title: qsTr("Salvar a proposta"); fileMode: FileDialog.SaveFile; defaultSuffix: "pdf"; nameFilters: [qsTr("PDF (*.pdf)")]; onAccepted: proposta.envio.salvarProposta(proposta.p.id, selectedFile) }
    botoes: [
        Botao { objectName: "proposta-criar"; visible: !proposta.pronta; tema: proposta.tema; tipo: "principal"; texto: qsTr("Criar a proposta"); onAcionado: proposta.envio.criarProposta({empresa: proposta.p.empresa, site: proposta.p.site, modelo: modelo.currentValue, total: total.texto, prazo: prazo.texto, ajustes: ajustes.texto, pagamento: pagar.currentValue, incluso: incluso.text}) },
        Botao { id: conversar; visible: proposta.pronta; tema: proposta.tema; tipo: "principal"; icone: "conversa"; texto: qsTr("Abrir WhatsApp"); onAcionado: proposta.envio.conversarSobre(proposta.p.empresa, texto.text) },
        Botao { visible: proposta.pronta; tema: proposta.tema; texto: qsTr("Abrir a pasta"); onAcionado: proposta.envio.abrirPropostas(proposta.p.id) },
        Botao { visible: proposta.pronta; tema: proposta.tema; texto: qsTr("Salvar o PDF"); onAcionado: salvar.open() },
        Botao { tema: proposta.tema; tipo: "texto"; texto: proposta.pronta ? qsTr("Fechar") : qsTr("Cancelar"); onAcionado: proposta.close() }
    ]
}
