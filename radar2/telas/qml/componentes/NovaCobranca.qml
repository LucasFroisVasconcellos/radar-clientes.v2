import QtQuick

// Cobranca de uma vez, em duas partes ou por mes. O pedido sorteado impede criar duas com dois cliques.
Janelinha {
    id: nova
    objectName: "novaCobrancaJanela"
    required property var dinheiro
    property var p: ({})
    readonly property bool mensal: forma.currentValue === "mensal"
    title: p.empresa ? qsTr("Cobrança para %1").arg(p.nome) : qsTr("Nova cobrança")
    width: 480
    primeiro: p.empresa ? valor.campo : cliente.campo
    function guardar() { if (dinheiro.criar({pedido: p.pedido, empresa: p.empresa, nome: p.empresa ? p.nome : cliente.texto, descricao: descricao.texto, valor: valor.texto, forma: forma.currentValue, dia1: dia1.texto, dia2: dia2.texto, comeca: comeca.texto, diaMes: diaMes.texto})) close() }
    Connections { target: nova.dinheiro; function onPedirCobranca(p) { nova.p = p; forma.currentIndex = 0; cliente.texto = ""; descricao.texto = p.descricao; valor.texto = p.valor; dia1.texto = p.dia1; dia2.texto = p.dia2; comeca.texto = p.comeca; diaMes.texto = p.diaMes; nova.open() } }
    CampoNome { id: cliente; objectName: "cobranca-cliente"; visible: !nova.p.empresa; width: parent.width; tema: nova.tema; rotulo: qsTr("Cliente"); limite: 120 }
    Column {
        spacing: 4
        Texto { tema: nova.tema; fraco: true; text: qsTr("Como") }
        Escolha { id: forma; objectName: "cobranca-forma"; width: 280; implicitHeight: nova.tema.medida.controle; tema: nova.tema; model: nova.dinheiro.formas; Accessible.name: qsTr("Como: %1").arg(displayText); onActivated: if (nova.mensal && (valor.texto === nova.p.valor || !valor.texto)) valor.texto = nova.p.mensal; else if (!nova.mensal && valor.texto === nova.p.mensal) valor.texto = nova.p.valor }
    }
    CampoNome { id: descricao; objectName: "cobranca-descricao"; visible: !nova.mensal; width: parent.width; tema: nova.tema; rotulo: qsTr("O que está sendo cobrado"); limite: 130 }
    Row {
        spacing: 12
        CampoNome { id: valor; objectName: "cobranca-valor"; width: 140; tema: nova.tema; rotulo: nova.mensal ? qsTr("Valor por mês") : qsTr("Valor total"); dica: "250,00"; limite: 14; onEnviado: nova.guardar() }
        CampoNome { id: dia1; objectName: "cobranca-dia1"; visible: !nova.mensal; width: 120; tema: nova.tema; rotulo: forma.currentValue === "metade" ? qsTr("Entrada em") : qsTr("Vence em"); limite: 10; onEnviado: nova.guardar() }
        CampoNome { id: dia2; objectName: "cobranca-dia2"; visible: forma.currentValue === "metade"; width: 120; tema: nova.tema; rotulo: qsTr("Entrega em"); limite: 10; onEnviado: nova.guardar() }
        CampoNome { id: comeca; objectName: "cobranca-comeca"; visible: nova.mensal; width: 120; tema: nova.tema; rotulo: qsTr("Começa em"); limite: 10; onEnviado: nova.guardar() }
        CampoNome { id: diaMes; objectName: "cobranca-diaMes"; visible: nova.mensal; width: 140; tema: nova.tema; rotulo: qsTr("Todo dia (1 a 28)"); limite: 2; onEnviado: nova.guardar() }
    }
    botoes: [
        Botao { objectName: "cobranca-guardar"; tema: nova.tema; tipo: "principal"; texto: qsTr("Criar"); onAcionado: nova.guardar() },
        Botao { tema: nova.tema; tipo: "texto"; texto: qsTr("Cancelar"); onAcionado: nova.close() }
    ]
}
