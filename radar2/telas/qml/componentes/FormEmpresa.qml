import QtQuick

// Cadastro a mao e edicao da ficha. O que ele muda aqui, busca nenhuma troca.
Janelinha {
    id: form
    objectName: "formEmpresa"
    required property var empresas
    property var ficha: null
    property bool fez: false
    readonly property var campos: [["nome", qsTr("Nome"), 1], ["ramo", qsTr("Ramo"), 0.5], ["telefone", qsTr("Telefone com DDD"), 0.5], ["cidade", qsTr("Cidade"), 0.75], ["uf", qsTr("Estado"), 0.25], ["bairro", qsTr("Bairro"), 0.4], ["endereco", qsTr("Endereço"), 0.6], ["site", qsTr("Site"), 0.5], ["rede_social", qsTr("Rede social"), 0.5]]
    title: ficha ? qsTr("Editar a ficha") : qsTr("Nova empresa")
    primeiro: itens.count ? itens.itemAt(0).campo : null
    function abrir(f) { fez = false; ficha = f; for (let i = 0; i < campos.length; i++) itens.itemAt(i).texto = f ? f[campos[i][0]] ?? "" : ""; open() }
    function guardar() {
        const d = {}
        for (let i = 0; i < campos.length; i++) d[campos[i][0]] = itens.itemAt(i).texto.trim()
        if (ficha ? empresas.editar(ficha.versao, d) : empresas.cadastrar(d)) { fez = true; close() }
    }
    Flow {
        id: lugar
        width: parent.width; spacing: 12
        Repeater {
            id: itens
            model: form.campos
            delegate: CampoNome {
                required property var modelData
                objectName: "form-" + modelData[0]
                width: modelData[2] === 1 ? lugar.width : (lugar.width - 12) * modelData[2]
                tema: form.tema; rotulo: modelData[1]; limite: ["site", "rede_social", "endereco"].includes(modelData[0]) ? 300 : modelData[0] === "nome" ? 160 : modelData[0] === "uf" ? 2 : 80
                onEnviado: form.guardar()
            }
        }
    }
    botoes: [
        Botao { objectName: "form-guardar"; tema: form.tema; tipo: "principal"; texto: form.ficha ? qsTr("Guardar") : qsTr("Cadastrar"); onAcionado: form.guardar() },
        Botao { tema: form.tema; tipo: "texto"; texto: qsTr("Cancelar"); onAcionado: form.close() }
    ]
}
