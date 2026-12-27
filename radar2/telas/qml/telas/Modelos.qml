import QtQuick
import "../componentes"

// O que vale para todo cliente: modelos de site, roteiros, objecoes e precos.
Item {
    id: raiz
    required property var tema
    required property var ponte
    readonly property var editor: ponte.editor
    readonly property string titulo: qsTr("Modelos")
    signal irPara(string tela)
    Cabecalho {
        id: cab
        width: parent.width; tema: raiz.tema; titulo: raiz.titulo
        filtros: Abas { id: abas; objectName: "abasModelos"; tema: raiz.tema; nomes: [qsTr("Sites"), qsTr("Roteiros"), qsTr("Objeções"), qsTr("Preços")] }
    }
    Item {
        anchors { left: parent.left; right: parent.right; top: cab.bottom; bottom: parent.bottom }
        Rolagem {
            anchors.fill: parent; visible: abas.atual === 0; tema: raiz.tema
            Texto { width: parent.width; wrapMode: Text.Wrap; tema: raiz.tema; fraco: true; text: qsTr("No editor, abra a aba Visual e salve um site como modelo. Ele leva as seções, as cores e as letras, sem nome, contato nem foto.") }
            Botao { objectName: "irParaSites"; visible: !raiz.editor.modelosProprios.length; tema: raiz.tema; texto: qsTr("Ir para os sites"); onAcionado: raiz.irPara("Sites") }
            Repeater {
                model: raiz.editor.modelosProprios
                delegate: LinhaAjuste { required property var modelData; tema: raiz.tema; nome: modelData.nome; ajuda: qsTr("%1. Salvo: %2").arg(modelData.base).arg(modelData.criado); larguraControle: apagar.implicitWidth; Botao { id: apagar; objectName: "apagarModelo-" + modelData.id; tema: raiz.tema; texto: qsTr("Apagar"); Accessible.name: texto + ": " + modelData.nome; onAcionado: raiz.editor.apagarModelo(modelData.id, modelData.nome) } }
            }
        }
        Loader {
            anchors.fill: parent; active: abas.atual === 1
            sourceComponent: Rolagem {
                tema: raiz.tema
                Texto { width: parent.width; wrapMode: Text.Wrap; tema: raiz.tema; fraco: true; text: qsTr("Cada ramo já tem o seu texto pronto. Se você guardar um aqui, ele passa a valer para todas as empresas em que você ainda não mexeu.") }
                Roteiro { width: parent.width; tema: raiz.tema; conversa: raiz.ponte.conversa }
            }
        }
        Loader {
            anchors.fill: parent; active: abas.atual === 2
            sourceComponent: Rolagem {
                tema: raiz.tema
                Texto { width: parent.width; wrapMode: Text.Wrap; tema: raiz.tema; fraco: true; text: qsTr("Em Provar, {fato} vira uma frase verdadeira da ficha: o que apareceu na busca ou a amostra pronta.") }
                Objecoes { width: parent.width; tema: raiz.tema; conversa: raiz.ponte.conversa }
            }
        }
        Loader {
            anchors.fill: parent; active: abas.atual === 3
            sourceComponent: Rolagem {
                tema: raiz.tema
                Texto { width: parent.width; wrapMode: Text.Wrap; tema: raiz.tema; fraco: true; text: qsTr("Vale para as próximas propostas. As que já estão prontas não mudam. Abaixo do seu mínimo, o app avisa e deixa você decidir.") }
                Precos { width: parent.width; tema: raiz.tema; dinheiro: raiz.ponte.dinheiro }
            }
        }
    }
}
