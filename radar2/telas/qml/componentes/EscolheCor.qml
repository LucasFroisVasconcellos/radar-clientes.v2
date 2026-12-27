import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Dialogs

// Cores do proprio site em quadradinhos, mais "outra cor". `atual` vazio = a cor do tema.
Flow {
    id: raiz
    required property var tema
    property var cores: []          // [{nome, valor, cor}]
    property string atual
    property string nome
    property bool voltar: false
    signal escolhida(string valor)
    width: 224; spacing: 6
    component Amostra: AbstractButton {
        id: amostra
        property color tinta
        property bool marcada: false
        width: 32; height: 32
        Accessible.role: Accessible.RadioButton; Accessible.checked: marcada
        ToolTip.visible: hovered; ToolTip.delay: 500; ToolTip.text: Accessible.name
        background: Rectangle {
            radius: raiz.tema.medida.raio; color: amostra.tinta
            border.width: amostra.marcada || amostra.visualFocus ? 3 : 1; border.color: amostra.marcada || amostra.visualFocus ? raiz.tema.cor.foco : raiz.tema.cor.bordaCampo
        }
    }
    Repeater {
        model: raiz.cores.length
        delegate: Amostra {
            required property int index
            readonly property var c: raiz.cores[index] ?? {nome: "", valor: "", cor: raiz.tema.cor.fundo}
            tinta: c.cor; marcada: c.valor === raiz.atual; Accessible.name: raiz.nome + ": " + c.nome
            onClicked: raiz.escolhida(c.valor)
        }
    }
    Amostra {
        visible: raiz.atual.charCodeAt(0) === 35 && !raiz.cores.some(c => c.valor === raiz.atual)
        tinta: visible ? raiz.atual : raiz.tema.cor.fundo; marcada: true; Accessible.name: raiz.nome + ": " + raiz.atual
        onClicked: outra.open()
    }
    Botao { tema: raiz.tema; tipo: "texto"; texto: qsTr("Outra"); Accessible.name: qsTr("%1: outra cor").arg(raiz.nome); onAcionado: outra.open() }
    Botao { visible: raiz.voltar && raiz.atual; tema: raiz.tema; tipo: "texto"; texto: qsTr("Tirar"); Accessible.name: qsTr("%1: voltar para a cor do site").arg(raiz.nome); onAcionado: raiz.escolhida("") }
    ColorDialog { id: outra; title: raiz.nome; onAccepted: raiz.escolhida(String(selectedColor).toLowerCase()) }
}
