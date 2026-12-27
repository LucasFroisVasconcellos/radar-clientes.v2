import QtQuick

Janelinha {
    id: pedir
    objectName: "pedirIndicacao"
    required property var dinheiro
    property var p: ({})
    title: p.id ? qsTr("Mudar a indicação") : qsTr("Nova indicação")
    width: 480; primeiro: quem.campo
    function guardar() { if (dinheiro.guardarIndicacao({id: p.id, quem: quem.texto, contato: contato.texto, tipo: tipo.currentValue, valor: valor.texto, empresa: empresa.currentValue})) close() }
    Connections { target: pedir.dinheiro; function onPedirIndicacao(p) { pedir.p = p; quem.texto = p.quem; contato.texto = p.contato; tipo.currentIndex = p.tipo === "fixo" ? 1 : 0; valor.texto = p.valor; empresa.currentIndex = p.linha; pedir.open() } }
    CampoNome { id: quem; objectName: "indicacao-quem"; width: parent.width; tema: pedir.tema; rotulo: qsTr("Quem indicou"); limite: 80; onEnviado: pedir.guardar() }
    CampoNome { id: contato; width: parent.width; tema: pedir.tema; rotulo: qsTr("Contato, se quiser"); limite: 80; onEnviado: pedir.guardar() }
    Column {
        spacing: 4
        Texto { tema: pedir.tema; fraco: true; text: qsTr("Cliente que veio") }
        Escolha { id: empresa; objectName: "indicacao-empresa"; width: 320; implicitHeight: pedir.tema.medida.controle; tema: pedir.tema; model: pedir.dinheiro.modeloClientes; Accessible.name: qsTr("Cliente que veio: %1").arg(displayText) }
    }
    Row {
        spacing: 12
        Column {
            spacing: 4
            Texto { tema: pedir.tema; fraco: true; text: qsTr("Comissão") }
            Escolha { id: tipo; width: 190; implicitHeight: pedir.tema.medida.controle; tema: pedir.tema; model: [{id: "percentual", nome: qsTr("Parte da venda, em %")}, {id: "fixo", nome: qsTr("Valor fixo, em reais")}]; Accessible.name: qsTr("Comissão: %1").arg(displayText) }
        }
        CampoNome { id: valor; objectName: "indicacao-valor"; width: 118; tema: pedir.tema; rotulo: tipo.currentValue === "fixo" ? qsTr("Reais") : qsTr("Por cento"); limite: 12; onEnviado: pedir.guardar() }
    }
    botoes: [
        Botao { objectName: "indicacao-guardar"; tema: pedir.tema; tipo: "principal"; texto: qsTr("Guardar"); onAcionado: pedir.guardar() },
        Botao { tema: pedir.tema; tipo: "texto"; texto: qsTr("Cancelar"); onAcionado: pedir.close() }
    ]
}
