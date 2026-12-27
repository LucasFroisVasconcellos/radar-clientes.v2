import QtQuick
import QtQuick.Controls.Basic

// Um texto do site: o campo, e embaixo cor, tamanho, peso e lado. Botao ganha a ligacao.
Column {
    id: raiz
    required property var tema
    required property var editor
    property var c: ({})
    property var secoes: []
    property bool aberto: false
    property string antes
    readonly property alias campo: texto
    spacing: 6
    onCChanged: { if (texto.text !== (c.texto ?? "")) texto.text = c.texto ?? ""; if (c.id !== antes) { antes = c.id ?? ""; aberto = false } }
    function estilo(prop, valor) { editor.fazer({op: "estilo", id: c.id, prop: prop, valor: valor || null}) }
    Item {
        width: parent.width; height: 32
        Texto { anchors.verticalCenter: parent.verticalCenter; tema: raiz.tema; fraco: true; text: raiz.c.nome ?? "" }
        Botao { anchors.right: parent.right; tema: raiz.tema; tipo: "texto"; objectName: "aparencia-" + (raiz.c.chave ?? ""); texto: raiz.aberto ? qsTr("Fechar") : raiz.c.botao ? qsTr("Ligação e estilo") : qsTr("Estilo"); Accessible.name: qsTr("%1 de %2").arg(texto).arg(raiz.c.nome ?? ""); onAcionado: raiz.aberto = !raiz.aberto }
    }
    CampoLongo {
        id: texto
        objectName: "texto-" + (raiz.c.chave ?? "")
        width: parent.width; tema: raiz.tema; nome: raiz.c.nome ?? ""; marcado: !!raiz.c.escolhido
        // So o que ele digita vira mudanca; a troca feita por fora chega igual ao que ja esta guardado.
        onTextChanged: if (activeFocus && raiz.c.id && text !== raiz.c.texto) raiz.editor.digitar({op: "definir", id: raiz.c.id, valor: text})
        onActiveFocusChanged: if (!activeFocus) raiz.editor.guardar_ja()
    }
    Loader {
        width: parent.width; active: raiz.aberto && !!raiz.c.id; visible: active
        sourceComponent: Column {
            spacing: 6
            Row {
                Texto { width: 104; height: 32; verticalAlignment: Text.AlignVCenter; tema: raiz.tema; fraco: true; text: qsTr("Cor") }
                EscolheCor { tema: raiz.tema; nome: qsTr("Cor do texto"); atual: raiz.c.cor ?? ""; voltar: true; cores: ["principal", "destaque", "texto"].map(k => ({nome: k, valor: raiz.editor.tema[k], cor: raiz.editor.tema[k]})); onEscolhida: valor => raiz.estilo("cor", valor) }
            }
            LinhaEscolha { tema: raiz.tema; objectName: "tamanho"; nome: qsTr("Tamanho"); atual: raiz.c.tamanho; opcoes: [{id: 0, nome: qsTr("Do site")}, ...[...new Set([12, 14, 16, 18, 20, 24, 28, 32, 40, 48, 56, 64, 80, 96, raiz.c.tamanho || 16])].sort((a, b) => a - b).map(n => ({id: n, nome: qsTr("%1 px").arg(n)}))]; onEscolhida: valor => raiz.estilo("tamanho", valor) }
            LinhaEscolha { tema: raiz.tema; nome: qsTr("Peso"); atual: raiz.c.peso; opcoes: [{id: 0, nome: qsTr("Do site")}, {id: 400, nome: qsTr("Normal")}, {id: 500, nome: qsTr("Médio")}, {id: 600, nome: qsTr("Forte")}, {id: 700, nome: qsTr("Negrito")}, {id: 800, nome: qsTr("Muito forte")}]; onEscolhida: valor => raiz.estilo("peso", valor) }
            LinhaEscolha { tema: raiz.tema; nome: qsTr("Lado"); atual: raiz.c.alinhar; opcoes: [{id: "", nome: qsTr("Do site")}, {id: "esquerda", nome: qsTr("Esquerda")}, {id: "centro", nome: qsTr("Centro")}, {id: "direita", nome: qsTr("Direita")}]; onEscolhida: valor => raiz.estilo("alinhar", valor) }
            LinhaEscolha {
                id: tipo
                visible: !!raiz.c.botao; tema: raiz.tema; objectName: "ligacao"; nome: qsTr("Abre"); opcoes: raiz.editor.opcoes.ligacoes
                property string novo: raiz.c.ligacao?.tipo ?? ""
                atual: novo
                onEscolhida: valor => { if (valor === "whatsapp" || valor === "telefone") raiz.editor.fazer({op: "ligacao", id: raiz.c.id, tipo: valor, valor: ""}); else novo = valor }
            }
            LinhaEscolha { visible: !!raiz.c.botao && tipo.novo === "secao"; tema: raiz.tema; nome: qsTr("Seção"); opcoes: raiz.secoes; atual: raiz.c.ligacao?.valor; onEscolhida: valor => raiz.editor.fazer({op: "ligacao", id: raiz.c.id, tipo: "secao", valor: valor}) }
            CampoNome { visible: !!raiz.c.botao && (tipo.novo === "https" || tipo.novo === "email"); width: parent.width; tema: raiz.tema; limite: 500; rotulo: tipo.novo === "email" ? qsTr("E-mail que recebe") : qsTr("Endereço, com https://"); Component.onCompleted: texto = raiz.c.ligacao?.tipo === tipo.novo ? raiz.c.ligacao.valor : ""; campo.onEditingFinished: if (texto.trim() && texto.trim() !== raiz.c.ligacao?.valor) raiz.editor.fazer({op: "ligacao", id: raiz.c.id, tipo: tipo.novo, valor: texto.trim()}) }
        }
    }
}
