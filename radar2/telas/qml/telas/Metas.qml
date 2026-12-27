import QtQuick
import "../componentes"

// O alvo e digitado; o feito o app conta.
Item {
    id: raiz
    required property var tema
    required property var ponte
    readonly property string titulo: qsTr("Metas")
    readonly property var metas: ponte.dinheiro.metas
    signal irPara(string tela)
    Cabecalho { id: cab; width: parent.width; height: 56; tema: raiz.tema; titulo: raiz.titulo }
    Rolagem {
        anchors { left: parent.left; right: parent.right; top: cab.bottom; bottom: parent.bottom }
        tema: raiz.tema
        Texto { width: parent.width; wrapMode: Text.Wrap; tema: raiz.tema; fraco: true; text: qsTr("Metas deste mês. O app conta pelo que você marca no funil, na agenda e nas cobranças. Deixe vazio para ficar sem meta.") }
        Repeater {
            model: raiz.metas.length
            delegate: Column {
                id: meta
                required property int index
                readonly property var m: raiz.metas[index]
                width: parent.width; spacing: 8
                LinhaAjuste {
                    tema: raiz.tema; nome: meta.m.nome; larguraControle: 140
                    ajuda: [qsTr("Feito: %1").arg(meta.m.feitoTexto), meta.m.falta].filter(x => x).join(". ")
                    Campo { objectName: "meta-" + meta.m.tipo; width: 140; tema: raiz.tema; nome: qsTr("Meta de %1").arg(meta.m.nome); text: meta.m.alvoTexto; placeholderText: qsTr("Sem meta"); maximumLength: 14; onEditingFinished: if (text !== meta.m.alvoTexto && !raiz.ponte.dinheiro.guardarMeta(meta.m.tipo, text)) text = meta.m.alvoTexto }
                }
                Rectangle {
                    visible: meta.m.alvo > 0; width: parent.width; height: 6; radius: 3; color: raiz.tema.cor.borda
                    Accessible.role: Accessible.ProgressBar; Accessible.name: qsTr("%1: %2 de %3").arg(meta.m.nome).arg(meta.m.feitoTexto).arg(meta.m.alvoTexto)
                    Rectangle { width: parent.width * meta.m.parte; height: 6; radius: 3; color: meta.m.parte >= 1 ? raiz.tema.cor.sucesso : raiz.tema.cor.principal }
                }
            }
        }
    }
}
