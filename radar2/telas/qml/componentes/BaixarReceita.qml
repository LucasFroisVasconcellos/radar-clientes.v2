import QtQuick

// De quais cidades, com ou sem os donos, e quanto vai baixar. Nada baixa antes do ok.
Janelinha {
    id: painel
    objectName: "baixarReceita"
    required property var receita
    required property var busca
    property var cidades: []
    title: qsTr("Baixar a base da Receita")
    primeiro: cidade.campo
    onAboutToShow: { cidades = (receita.base.cidades ?? []).map(c => ({uf: c.id.split("|")[0], nome: c.id.split("|")[1]})); cidade.texto = ""; dono.checked = receita.base.dono ?? true; uf.currentIndex = busca.ufs.findIndex(x => x.id === busca.ultimo.uf); busca.listaDeCidades(); receita.prever(dono.checked) }
    function juntar() {
        const nome = receita.cidade(uf.currentValue, cidade.texto)
        aviso.text = nome ? "" : qsTr("Não achei essa cidade nesse estado. Escolha uma da lista.")
        if (!nome || cidades.length >= 20) return
        if (!cidades.some(c => c.uf === uf.currentValue && c.nome === nome)) cidades = [...cidades, {uf: uf.currentValue, nome: nome}]
        cidade.texto = ""
    }
    function ir() { if (cidade.texto) juntar(); if (!cidade.texto && receita.baixar(cidades, dono.checked)) close() }

    Row {
        width: parent.width; spacing: 12
        Column {
            spacing: 4
            Texto { tema: painel.tema; text: qsTr("Estado"); fraco: true }
            Escolha { id: uf; objectName: "receita-uf"; width: 84; implicitHeight: painel.tema.medida.controle; tema: painel.tema; model: painel.busca.ufs; Accessible.name: qsTr("Estado: %1").arg(displayText) }
        }
        CampoCidade { id: cidade; objectName: "receita-cidade"; width: parent.width - 96 - botaoJuntar.width - 12; tema: painel.tema; ponte: painel.busca; uf: uf.currentValue ?? ""; onEscolhida: painel.juntar(); onEnviado: painel.juntar() }
        Botao { id: botaoJuntar; objectName: "receita-juntar"; anchors.bottom: parent.bottom; enabled: cidade.texto.length > 1 && painel.cidades.length < 20; tema: painel.tema; texto: qsTr("Pôr na lista"); onAcionado: painel.juntar() }
    }
    Texto { id: aviso; visible: !!text; width: parent.width; wrapMode: Text.Wrap; tema: painel.tema; color: painel.tema.cor.perigo }
    Texto { tema: painel.tema; fraco: true; text: painel.cidades.length ? qsTr("%1 de 20 cidades. Clique numa para tirar.").arg(painel.cidades.length) : qsTr("Escolha de 1 a 20 cidades.") }
    Flow {
        width: parent.width; spacing: 6
        Repeater {
            model: painel.cidades
            delegate: Botao { required property var modelData; required property int index; tema: painel.tema; icone: "fechar"; texto: modelData.nome + ", " + modelData.uf; Accessible.name: qsTr("Tirar %1").arg(texto); onAcionado: painel.cidades = painel.cidades.filter((_, i) => i !== index) }
        }
    }
    Row {
        spacing: 8
        CaixaMarca { id: dono; objectName: "receita-dono"; width: 32; height: 32; indicator.x: 0; tema: painel.tema; Accessible.name: qsTr("Descobrir o dono"); onToggled: painel.receita.prever(checked) }
        Texto { height: 32; verticalAlignment: Text.AlignVCenter; tema: painel.tema; text: qsTr("Baixar também os sócios, para descobrir o dono") }
    }
    Texto { objectName: "receita-previsao"; width: parent.width; wrapMode: Text.Wrap; tema: painel.tema; forte: true; text: painel.receita.previsao.texto ?? "" }
    botoes: [
        Botao { objectName: "receita-ir"; enabled: !!painel.receita.previsao.da && (painel.cidades.length > 0 || cidade.texto.length > 1); tema: painel.tema; tipo: "principal"; texto: qsTr("Baixar"); onAcionado: painel.ir() },
        Botao { tema: painel.tema; tipo: "texto"; texto: qsTr("Cancelar"); onAcionado: painel.close() }
    ]
}
