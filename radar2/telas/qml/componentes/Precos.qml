import QtQuick

// A tabela dele (C1). Vale para as proximas propostas; as prontas nao mudam.
Column {
    id: raiz
    required property var tema
    required property var dinheiro
    property var lista: dinheiro.precos()
    spacing: 20
    Repeater {
        model: raiz.lista.length
        delegate: Column {
            id: um
            required property int index
            readonly property var p: raiz.lista[index]
            width: raiz.width; spacing: 10
            Texto { tema: raiz.tema; forte: true; font.pixelSize: raiz.tema.medida.titulo; text: um.p.nome; Accessible.role: Accessible.Heading; Accessible.name: text }
            Row {
                spacing: 12
                CampoNome { id: preco; objectName: "preco-" + um.p.id; width: 130; tema: raiz.tema; rotulo: qsTr("Preço em reais"); texto: um.p.preco; limite: 14 }
                CampoNome { id: piso; objectName: "piso-" + um.p.id; width: 130; tema: raiz.tema; rotulo: qsTr("Seu mínimo"); texto: um.p.piso; limite: 14 }
                CampoNome { id: prazo; width: 110; tema: raiz.tema; rotulo: qsTr("Prazo em dias"); texto: um.p.prazo; limite: 2 }
                CampoNome { id: ajustes; width: 110; tema: raiz.tema; rotulo: qsTr("Ajustes"); texto: um.p.ajustes; limite: 2 }
            }
            Texto { tema: raiz.tema; fraco: true; text: qsTr("O que está incluso, um por linha") }
            CampoLongo { id: incluso; width: parent.width; tema: raiz.tema; nome: qsTr("O que está incluso no %1, um por linha").arg(um.p.nome); text: um.p.incluso }
            Botao { objectName: "guardarPreco-" + um.p.id; tema: raiz.tema; texto: qsTr("Guardar"); Accessible.name: qsTr("Guardar o preço do %1").arg(um.p.nome); onAcionado: raiz.dinheiro.guardarPreco({id: um.p.id, preco: preco.texto, piso: piso.texto, prazo: prazo.texto, ajustes: ajustes.texto, incluso: incluso.text}) }
        }
    }
}
