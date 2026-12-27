import QtQuick
import QtQuick.Controls.Basic

// Lista de objecoes: um clique abre as quatro partes. Em Modelos (empresa 0) da para mudar e criar.
Column {
    id: raiz
    required property var tema
    required property var conversa
    property int empresa: 0
    property var lista: conversa.objecoes(empresa)
    property int aberta: -1
    readonly property var partes: [{id: "entender", nome: qsTr("Entender")}, {id: "responder", nome: qsTr("Responder")}, {id: "provar", nome: qsTr("Provar")}, {id: "perguntar", nome: qsTr("Perguntar")}]
    onEmpresaChanged: lista = conversa.objecoes(empresa)
    Connections { target: raiz.conversa; function onMudou() { raiz.lista = raiz.conversa.objecoes(raiz.empresa) } }
    Botao { objectName: "novaObjecao"; visible: raiz.empresa === 0; tema: raiz.tema; icone: "mais"; texto: qsTr("Nova objeção"); onAcionado: janela.editar({}) }
    Item { visible: raiz.empresa === 0; width: 1; height: 8 }
    Repeater {
        model: raiz.lista.length
        delegate: Column {
            id: uma
            required property int index
            readonly property var o: raiz.lista[index] ?? ({})
            readonly property bool abre: raiz.aberta === index
            width: raiz.width
            AbstractButton {
                id: titulo
                objectName: "objecao-" + uma.index
                width: parent.width; height: 36
                Accessible.role: Accessible.Button; Accessible.name: uma.o.titulo ?? ""
                onClicked: raiz.aberta = uma.abre ? -1 : uma.index
                background: Rectangle { color: titulo.hovered ? raiz.tema.cor.passar : "transparent"; radius: raiz.tema.medida.raio; border.width: titulo.visualFocus ? 2 : 0; border.color: raiz.tema.cor.foco }
                contentItem: Item {
                    Icone { id: seta; anchors.verticalCenter: parent.verticalCenter; tamanho: 14; nome: uma.abre ? "baixo" : "direita"; cor: raiz.tema.cor.texto2 }
                    Texto { x: 22; anchors.verticalCenter: parent.verticalCenter; tema: raiz.tema; forte: true; text: uma.o.titulo ?? "" }
                    Texto { visible: !!uma.o.mudada || !!uma.o.propria; anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter } tema: raiz.tema; fraco: true; text: uma.o.propria ? qsTr("Sua") : qsTr("Mudada por você") }
                }
            }
            Column {
                visible: uma.abre; x: 22; width: parent.width - 22; spacing: 8; topPadding: 4; bottomPadding: 12
                Repeater {
                    model: raiz.partes
                    delegate: Column {
                        id: parte
                        required property var modelData
                        width: parent.width; spacing: 2
                        Texto { tema: raiz.tema; fraco: true; text: parte.modelData.nome }
                        Texto { width: parent.width; wrapMode: Text.Wrap; tema: raiz.tema; text: uma.o[parte.modelData.id] ?? "" }
                    }
                }
                Row {
                    visible: raiz.empresa === 0; spacing: 8
                    Botao { objectName: "mudarObjecao-" + uma.index; tema: raiz.tema; texto: qsTr("Mudar"); Accessible.name: texto + ": " + uma.o.titulo; onAcionado: janela.editar(uma.o) }
                    Botao { visible: !!uma.o.mudada || !!uma.o.propria; tema: raiz.tema; tipo: "texto"; texto: uma.o.propria ? qsTr("Apagar") : qsTr("Voltar ao pronto"); Accessible.name: texto + ": " + uma.o.titulo; onAcionado: raiz.conversa.apagarObjecao({id: uma.o.id, chave: uma.o.chave}) }
                }
            }
            Rectangle { width: parent.width; height: 1; color: raiz.tema.cor.borda }
        }
    }
    Janelinha {
        id: janela
        objectName: "editarObjecao"
        property var o: ({})
        tema: raiz.tema; primeiro: nome.campo; width: 560
        title: o.titulo ? qsTr("Mudar a objeção") : qsTr("Nova objeção")
        function editar(o) { janela.o = o; nome.texto = o.titulo ?? ""; for (let i = 0; i < caixas.count; i++) caixas.itemAt(i).valor = o[raiz.partes[i].id] ?? ""; open() }
        function guardar() { const d = {id: o.id ?? 0, chave: o.chave ?? "", titulo: nome.texto}; for (let i = 0; i < caixas.count; i++) d[raiz.partes[i].id] = caixas.itemAt(i).valor; if (raiz.conversa.guardarObjecao(d)) close() }
        CampoNome { id: nome; objectName: "objecao-titulo"; width: parent.width; tema: raiz.tema; rotulo: qsTr("O que a pessoa diz"); limite: 80 }
        Repeater {
            id: caixas
            model: raiz.partes
            delegate: Column {
                id: caixa
                required property var modelData
                property alias valor: campo.text
                width: parent.width; spacing: 4
                Texto { tema: raiz.tema; fraco: true; text: caixa.modelData.nome }
                CampoLongo { id: campo; objectName: "objecao-" + caixa.modelData.id; width: parent.width; tema: raiz.tema; nome: caixa.modelData.nome; limite: 1000 }
            }
        }
        botoes: [
            Botao { objectName: "objecao-guardar"; tema: raiz.tema; tipo: "principal"; texto: qsTr("Guardar"); onAcionado: janela.guardar() },
            Botao { tema: raiz.tema; tipo: "texto"; texto: qsTr("Cancelar"); onAcionado: janela.close() }
        ]
    }
}
