import QtQuick

// Um servico: para que serve, onde pegar, campos e botoes. O valor guardado nunca volta para ca.
Column {
    id: cartao
    required property var tema
    required property var ponte
    required property var servico
    readonly property bool temCampos: servico.campos.length > 0
    width: parent ? parent.width : 0
    spacing: 10

    function guardar() {
        const valores = {}
        for (let i = 0; i < campos.count; i++) valores[campos.itemAt(i).ident] = campos.itemAt(i).valor
        if (!ponte.guardar(servico.id, valores)) return
        for (let i = 0; i < campos.count; i++) campos.itemAt(i).limpar()
    }

    Row {
        spacing: 10
        Texto { tema: cartao.tema; text: cartao.servico.nome; forte: true; font.pixelSize: cartao.tema.medida.titulo; Accessible.role: Accessible.Heading; Accessible.name: text }
        Icone { visible: cartao.temCampos; nome: cartao.servico.pronto ? "certo" : "alerta"; tamanho: 16; cor: cartao.servico.pronto ? cartao.tema.cor.sucesso : cartao.tema.cor.texto2; anchors.verticalCenter: parent.verticalCenter }
        Texto { objectName: "situacao-" + cartao.servico.id; visible: cartao.temCampos; tema: cartao.tema; fraco: true; text: cartao.servico.pronto ? qsTr("Configurada") : qsTr("Falta configurar"); anchors.verticalCenter: parent.verticalCenter }
    }
    Texto { width: parent.width; tema: cartao.tema; wrapMode: Text.Wrap; text: cartao.servico.paraQue }
    Texto { width: parent.width; tema: cartao.tema; wrapMode: Text.Wrap; fraco: true; text: cartao.servico.ondePegar }
    Flow {
        id: lugar
        visible: cartao.temCampos
        width: parent.width; spacing: 12
        Repeater {
            id: campos
            model: cartao.servico.campos.length
            delegate: Column {
                id: item
                required property int index
                readonly property var campo: cartao.servico.campos[index]
                readonly property string ident: campo.id
                readonly property bool escolhe: cartao.servico.id === "pix" && ident === "tipo"
                readonly property string valor: escolhe ? tipo.currentValue ?? "" : caixa.text
                function limpar() { caixa.text = "" }
                width: cartao.servico.campos.length === 1 ? lugar.width : (lugar.width - 12) / 2
                spacing: 4
                Texto { tema: cartao.tema; text: item.campo.nome; fraco: true }
                Campo {
                    id: caixa
                    objectName: item.escolhe ? "" : "campo-" + cartao.servico.id + "-" + item.ident
                    visible: !item.escolhe
                    width: parent.width; tema: cartao.tema
                    nome: cartao.servico.nome + ", " + item.campo.nome
                    echoMode: item.campo.segredo ? TextInput.Password : TextInput.Normal
                    inputMethodHints: Qt.ImhNoPredictiveText | Qt.ImhSensitiveData
                    maximumLength: 500
                    placeholderText: cartao.servico.pronto ? qsTr("Configurada. Digite outra para trocar.") : item.campo.dica
                    onAccepted: cartao.guardar()
                }
                Escolha {
                    id: tipo
                    objectName: item.escolhe ? "campo-" + cartao.servico.id + "-" + item.ident : ""
                    visible: item.escolhe
                    width: parent.width; implicitHeight: cartao.tema.medida.controle
                    tema: cartao.tema; model: item.escolhe ? cartao.ponte.tiposPix : []
                    Accessible.name: qsTr("Tipo da chave Pix: %1").arg(displayText)
                }
            }
        }
    }
    Row {
        visible: cartao.temCampos
        spacing: 8
        Botao { objectName: "guardar-" + cartao.servico.id; tema: cartao.tema; texto: qsTr("Guardar"); Accessible.name: texto + " " + cartao.servico.nome; onAcionado: cartao.guardar() }
        Botao { objectName: "testar-" + cartao.servico.id; tema: cartao.tema; tipo: "texto"; enabled: cartao.servico.pronto && !cartao.servico.testando; texto: cartao.servico.testando ? qsTr("Testando") : qsTr("Testar"); Accessible.name: texto + " " + cartao.servico.nome; onAcionado: cartao.ponte.testar(cartao.servico.id) }
        Botao { objectName: "apagar-" + cartao.servico.id; tema: cartao.tema; tipo: "texto"; enabled: cartao.servico.pronto; texto: qsTr("Apagar"); Accessible.name: texto + " " + cartao.servico.nome; onAcionado: cartao.ponte.apagar(cartao.servico.id) }
    }
    Texto {
        objectName: "resultado-" + cartao.servico.id
        visible: text; width: parent.width; tema: cartao.tema; wrapMode: Text.Wrap; text: cartao.servico.resultado
        onTextChanged: if (text) Accessible.announce(text, Accessible.Polite)
        Accessible.role: Accessible.StaticText; Accessible.name: text
    }
    Rectangle { width: parent.width; height: 1; color: cartao.tema.cor.borda }
}
