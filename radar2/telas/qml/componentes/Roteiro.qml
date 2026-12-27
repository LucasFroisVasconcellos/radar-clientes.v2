import QtQuick

// Roteiro de ligacao, WhatsApp ou reuniao. empresa 0: o texto que vale para todas.
Column {
    id: raiz
    required property var tema
    required property var conversa
    property var envio
    property int empresa: 0
    readonly property string tipo: conversa.tipos[abas.atual].id
    property var r: ({})
    readonly property bool mexido: caixa.text !== (r.texto ?? "")
    spacing: 10
    function reler() { r = conversa.roteiro(empresa, tipo); caixa.text = r.texto }
    onEmpresaChanged: reler()
    onTipoChanged: reler()
    Component.onCompleted: reler()
    Connections { target: raiz.conversa; function onMudou() { if (!raiz.conversa.ocupado && (!raiz.mexido || raiz.conversa.roteiro(raiz.empresa, raiz.tipo).texto !== raiz.r.texto)) raiz.reler() } }
    Abas { id: abas; objectName: "abasRoteiro"; tema: raiz.tema; nomes: raiz.conversa.tipos.map(t => t.nome) }
    CampoLongo { id: caixa; objectName: "roteiro"; width: parent.width; tema: raiz.tema; nome: qsTr("Roteiro de %1").arg(raiz.conversa.tipos[abas.atual].nome); limite: 4000 }
    Texto { objectName: "origemRoteiro"; width: parent.width; wrapMode: Text.Wrap; tema: raiz.tema; fraco: true; text: raiz.conversa.ocupado ? qsTr("A IA está escrevendo.") : raiz.mexido ? qsTr("Falta guardar.") : raiz.empresa ? raiz.r.nomeOrigem ?? "" : qsTr("%1. O app troca {empresa}, {cidade}, {situacao} e {preco}.").arg(raiz.r.nomeOrigem ?? "") }
    Flow {
        width: parent.width; spacing: 8
        Botao { objectName: "roteiroWhatsapp"; visible: raiz.tipo === "whatsapp" && raiz.empresa > 0; tema: raiz.tema; icone: "conversa"; texto: qsTr("Abrir WhatsApp"); onAcionado: raiz.envio.conversarSobre(raiz.empresa, caixa.text) }
        Botao { objectName: "guardarRoteiro"; visible: raiz.mexido; tema: raiz.tema; texto: qsTr("Guardar"); onAcionado: raiz.conversa.guardarRoteiro(raiz.empresa, raiz.tipo, caixa.text) }
        Botao { visible: raiz.empresa > 0; tema: raiz.tema; tipo: "texto"; texto: qsTr("Copiar"); onAcionado: raiz.envio.copiarTexto(caixa.text) }
        Botao { objectName: "ajustarRoteiro"; visible: raiz.empresa > 0; enabled: !raiz.conversa.ocupado; tema: raiz.tema; tipo: "texto"; texto: qsTr("Ajustar com a IA"); onAcionado: raiz.conversa.ajustarComIA(raiz.empresa, raiz.tipo, raiz.mexido) }
        Botao { objectName: "roteiroPronto"; visible: raiz.r.origem !== "pronto"; tema: raiz.tema; tipo: "texto"; texto: qsTr("Voltar ao pronto"); onAcionado: raiz.conversa.voltarAoPronto(raiz.empresa, raiz.tipo) }
    }
}
