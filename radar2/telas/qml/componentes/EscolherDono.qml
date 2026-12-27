import QtQuick

// Empate: mostra as candidatas para escolher. Sem resultado: consulta pelo CNPJ ou digita o nome.
Janelinha {
    id: escolher
    objectName: "escolherDono"
    required property var receita
    property int empresa
    property var candidatas: []
    property string aviso
    title: candidatas.length ? qsTr("Qual é a empresa?") : qsTr("Dono da empresa")
    width: 500; primeiro: candidatas.length ? null : nome.campo
    Connections { target: escolher.receita; function onEscolherDono(empresa, candidatas, aviso) { escolher.empresa = empresa; escolher.candidatas = candidatas; escolher.aviso = aviso; nome.texto = ""; cnpj.texto = ""; escolher.open() } }
    function guardar() { if (receita.informarDono(empresa, nome.texto)) close() }
    function consultar() { if (receita.pelaInternet(empresa, cnpj.texto)) close() }

    Texto { objectName: "avisoDono"; visible: !!text; width: parent.width; wrapMode: Text.Wrap; tema: escolher.tema; text: escolher.aviso }
    ListView {
        visible: count > 0; width: parent.width; height: Math.min(contentHeight, 260); clip: true
        model: escolher.candidatas
        delegate: LinhaLista { required property var modelData; objectName: "candidata-" + modelData.cnpj; tema: escolher.tema; um: modelData.nome; dois: modelData.endereco; quatro: modelData.dono; tres: "CNPJ " + modelData.cnpj; onClicked: if (escolher.receita.ficarCom(escolher.empresa, modelData.cnpj)) escolher.close() }
    }
    CampoNome { id: nome; objectName: "dono-nome"; width: parent.width; tema: escolher.tema; rotulo: qsTr("Nome do dono. Vazio apaga"); limite: 160; onEnviado: escolher.guardar() }
    Row {
        visible: !escolher.candidatas.length; width: parent.width; spacing: 8
        CampoNome { id: cnpj; objectName: "dono-cnpj"; width: 200; tema: escolher.tema; rotulo: qsTr("Ou o CNPJ, se você souber"); dica: "12.345.678/0001-95"; limite: 20; onEnviado: escolher.consultar() }
        Botao { objectName: "dono-consultar"; anchors.bottom: parent.bottom; enabled: cnpj.texto.length > 0; tema: escolher.tema; texto: qsTr("Consultar grátis"); Accessible.name: qsTr("Consultar o CNPJ na internet"); onAcionado: escolher.consultar() }
    }
    botoes: [
        Botao { objectName: "dono-guardar"; tema: escolher.tema; tipo: "principal"; texto: qsTr("Guardar o nome"); onAcionado: escolher.guardar() },
        Botao { tema: escolher.tema; tipo: "texto"; texto: qsTr("Cancelar"); onAcionado: escolher.close() }
    ]
}
