import QtQuick

// Site vendido: conferir, fazer a pasta e anotar a renovacao.
Janelinha {
    id: entregar
    objectName: "entregarSite"
    required property var entrega
    readonly property var d: entrega.dados
    title: qsTr("Entregar o site")
    width: Math.min(600, parent ? parent.width - 48 : 600)
    primeiro: fazer
    Connections { target: entregar.entrega; function onAbriu() { certo.checked = false; dominio.texto = entregar.d.dominio ?? ""; hospedagem.texto = entregar.d.hospedagem ?? ""; renovaDominio.texto = entregar.d.renovaDominio ?? ""; renovaHospedagem.texto = entregar.d.renovaHospedagem ?? ""; entregar.open() } }
    Texto { visible: !!entregar.d.falta; width: parent.width; wrapMode: Text.Wrap; tema: entregar.tema; color: entregar.tema.cor.perigo; text: entregar.d.falta ?? "" }
    Repeater {
        model: entregar.d.itens
        delegate: Row {
            id: item
            required property var modelData
            visible: modelData.ok !== "ele"; width: parent.width; spacing: 10
            Icone { y: 1; nome: item.modelData.ok === "sim" ? "certo" : "alerta"; tamanho: 16; cor: item.modelData.ok === "sim" ? entregar.tema.cor.sucesso : entregar.tema.cor.perigo }
            Texto { width: parent.width - 26; wrapMode: Text.Wrap; tema: entregar.tema; text: item.modelData.ok === "sim" ? item.modelData.texto : item.modelData.dica }
        }
    }
    Row {
        visible: (entregar.d.itens ?? []).some(i => i.ok === "ele"); width: parent.width
        CaixaMarca { id: certo; objectName: "contatoCerto"; width: 32; height: 32; indicator.x: 0; tema: entregar.tema; Accessible.name: qsTr("Conferi o contato do cliente") }
        Texto { width: parent.width - 26; wrapMode: Text.Wrap; topPadding: 3; tema: entregar.tema; text: qsTr("Conferi o contato. %1").arg((entregar.d.itens ?? []).find(i => i.ok === "ele")?.dica ?? "") }
    }
    Row {
        spacing: 8
        Botao { id: fazer; objectName: "fazerPasta"; enabled: !entregar.entrega.ocupado && (entregar.d.itens ?? []).every(i => i.ok !== "nao"); tema: entregar.tema; tipo: "principal"; texto: entregar.entrega.ocupado ? qsTr("Montando a pasta") : entregar.d.entregue ? qsTr("Fazer a pasta de novo") : qsTr("Fazer a pasta do site"); onAcionado: entregar.entrega.fazer(certo.checked) }
        Botao { objectName: "abrirEntrega"; visible: !!entregar.d.entregue; tema: entregar.tema; texto: qsTr("Abrir a pasta"); onAcionado: entregar.entrega.abrirPasta() }
        Texto { height: 32; verticalAlignment: Text.AlignVCenter; tema: entregar.tema; fraco: true; text: entregar.d.entregue ?? "" }
    }
    Column {
        visible: !!entregar.d.entregue; width: parent.width; spacing: 10
        Rectangle { width: parent.width; height: 1; color: entregar.tema.cor.borda }
        Texto { tema: entregar.tema; forte: true; text: qsTr("Renovação"); Accessible.role: Accessible.Heading; Accessible.name: text }
        Row {
            spacing: 12
            CampoNome { id: dominio; objectName: "entrega-dominio"; width: 300; tema: entregar.tema; rotulo: qsTr("Domínio"); dica: "nomedaloja.com.br"; limite: 253 }
            CampoNome { id: renovaDominio; objectName: "entrega-renovaDominio"; width: 150; tema: entregar.tema; rotulo: qsTr("Vence em"); dica: "28/12/2027"; limite: 10 }
        }
        Row {
            spacing: 12
            CampoNome { id: hospedagem; width: 300; tema: entregar.tema; rotulo: qsTr("Hospedagem"); limite: 80 }
            CampoNome { id: renovaHospedagem; width: 150; tema: entregar.tema; rotulo: qsTr("Vence em"); dica: "28/12/2027"; limite: 10 }
        }
        Botao { objectName: "guardarRenovacao"; tema: entregar.tema; texto: qsTr("Guardar a renovação"); onAcionado: entregar.entrega.guardarRenovacao({dominio: dominio.texto, hospedagem: hospedagem.texto, renovaDominio: renovaDominio.texto, renovaHospedagem: renovaHospedagem.texto}) }
    }
    botoes: Botao { tema: entregar.tema; tipo: "texto"; texto: qsTr("Fechar"); onAcionado: entregar.close() }
}
