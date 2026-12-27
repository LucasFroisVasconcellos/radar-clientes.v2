import QtQuick
import QtQuick.Controls.Basic

// O que procurar e quanto vai gastar. O botao so busca depois de mostrar a previsao.
Janelinha {
    id: painel
    objectName: "painelBusca"
    required property var ponte
    signal irPara(string tela)
    readonly property var p: ponte.previsao
    title: qsTr("Buscar empresas no Google")
    primeiro: ramo.campo
    onAboutToShow: {
        const u = ponte.ultimo
        uf.currentIndex = ponte.ufs.findIndex(x => x.id === u.uf); cidade.texto = u.cidade; bairro.texto = u.bairro; ramo.texto = u.ramo; quantos.currentIndex = Math.max(0, quantos.model.findIndex(x => x.id === u.quantidade)); link.texto = ""
        ponte.abrir()
        conta.restart()
    }
    function dados() { return {uf: uf.currentValue ?? "", cidade: cidade.texto, bairro: bairro.texto, ramo: ramo.texto, quantidade: quantos.currentValue} }
    function ir(forcar) {
        conta.stop(); ponte.prever(dados())
        if (p.da && ponte.buscar(forcar)) close()
    }
    Timer { id: conta; interval: 250; onTriggered: painel.ponte.prever(painel.dados()) }

    CampoNome { id: ramo; objectName: "busca-ramo"; width: parent.width; tema: painel.tema; rotulo: qsTr("Ramo"); dica: qsTr("Barbearia, pet shop, oficina"); onMexido: conta.restart(); onEnviado: painel.ir(false) }
    Row {
        width: parent.width; spacing: 12
        Column {
            spacing: 4
            Texto { tema: painel.tema; text: qsTr("Estado"); fraco: true }
            Escolha { id: uf; objectName: "busca-uf"; width: 84; implicitHeight: painel.tema.medida.controle; tema: painel.tema; model: painel.ponte.ufs; Accessible.name: qsTr("Estado: %1").arg(displayText); onActivated: conta.restart() }
        }
        CampoCidade { id: cidade; objectName: "busca-cidade"; width: parent.width - 96; tema: painel.tema; ponte: painel.ponte; uf: uf.currentValue ?? ""; onMexido: conta.restart(); onEscolhida: conta.restart(); onEnviado: painel.ir(false) }
    }
    Row {
        width: parent.width; spacing: 12
        CampoNome { id: bairro; objectName: "busca-bairro"; width: parent.width - 172; tema: painel.tema; rotulo: qsTr("Bairro, se quiser"); onMexido: conta.restart(); onEnviado: painel.ir(false) }
        Column {
            spacing: 4
            Texto { tema: painel.tema; text: qsTr("Quantas empresas"); fraco: true }
            Escolha { id: quantos; objectName: "busca-quantos"; width: 160; implicitHeight: painel.tema.medida.controle; tema: painel.tema; model: [1, 20, 40, 60, 100, 200].map(n => ({id: n, nome: n === 1 ? qsTr("só 1") : qsTr("até %1").arg(n)})); Accessible.name: qsTr("Quantas empresas: %1").arg(displayText); onActivated: conta.restart() }
        }
    }
    CampoNome {
        id: link
        objectName: "busca-link"; width: parent.width; tema: painel.tema; rotulo: qsTr("Ou cole o link de uma empresa no Google Maps"); dica: "https://www.google.com/maps/place/..."; limite: 2000
        onMexido: if (texto.length > 30) { const nome = painel.ponte.nomeDoLink(texto); if (nome) { ramo.texto = nome.slice(0, 80); quantos.currentIndex = 0; conta.restart() } }
    }
    Texto { objectName: "busca-previsao"; width: parent.width; tema: painel.tema; wrapMode: Text.Wrap; forte: true; text: !painel.ponte.temChave && !painel.p.repetida ? qsTr("Falta a chave do Serper. Ela é grátis e fica em Ajustes.") : painel.p.texto ?? ""; Accessible.role: Accessible.StaticText; Accessible.name: text }
    botoes: [
        Botao { objectName: "busca-ir"; visible: painel.ponte.temChave || !!painel.p.repetida; enabled: !!painel.p.da; tema: painel.tema; tipo: "principal"; texto: painel.p.botao || qsTr("Buscar"); onAcionado: painel.ir(false) },
        Botao { objectName: "busca-chave"; visible: !painel.ponte.temChave; tema: painel.tema; texto: qsTr("Abrir Ajustes"); onAcionado: { painel.close(); painel.irPara("Ajustes") } },
        Botao { objectName: "busca-denovo"; visible: painel.ponte.temChave && !!painel.p.repetida; tema: painel.tema; texto: qsTr("Buscar de novo, gastando"); onAcionado: painel.ir(true) },
        Botao { tema: painel.tema; tipo: "texto"; texto: qsTr("Cancelar"); onAcionado: painel.close() }
    ]
}
