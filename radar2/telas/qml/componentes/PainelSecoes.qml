import QtQuick
import QtQuick.Controls.Basic

// Lista de secoes em cima; embaixo, tudo o que muda no que esta escolhido.
Item {
    id: raiz
    required property var tema
    required property var editor
    readonly property var alvo: editor.alvo
    readonly property bool noItem: !!alvo.item
    readonly property var linha: noItem ? (alvo.itens.find(i => i.id === alvo.item) ?? {}) : (editor.secoes.find(s => s.id === alvo.secao) ?? {})
    readonly property string escolhido: noItem ? alvo.item : alvo.secao ?? ""

    function andar(passo) { if (noItem) editor.andarItem(alvo.item, passo); else editor.andarSecao(alvo.secao, passo) }
    /** Leva ao campo clicado no site. */
    function focar() {
        for (let i = 0; i < textos.count; i++) {
            const t = textos.itemAt(i)
            if (t && t.c.escolhido) { t.campo.forceActiveFocus(); return }
        }
    }
    component Acao: Botao { leftPadding: 6; tema: raiz.tema; tipo: "texto"; Accessible.name: qsTr("%1: %2").arg(texto).arg(raiz.linha.nome ?? "") }

    ListView {
        id: lista
        objectName: "secoes"
        x: 8; y: 8; width: parent.width - 16; height: Math.min(contentHeight, Math.max(128, raiz.height * 0.34)); clip: true; boundsBehavior: Flickable.StopAtBounds
        model: raiz.editor.secoes.length
        ScrollBar.vertical: ScrollBar { }
        readonly property int escolhida: raiz.editor.secoes.findIndex(s => s.id === raiz.alvo.secao)
        onEscolhidaChanged: if (escolhida >= 0) positionViewAtIndex(escolhida, ListView.Contain)
        delegate: Item {
            id: lugar
            objectName: "secao-" + index
            required property int index
            readonly property var s: raiz.editor.secoes[index] ?? {id: "", nome: "", titulo: "", motivo: "", exemplos: 0, visivel: true, move: false}
            width: ListView.view.width; height: 32; z: mao.active ? 5 : 0
            activeFocusOnTab: index === Math.max(0, lista.escolhida) || activeFocus
            Accessible.role: Accessible.ListItem; Accessible.name: [s.nome, s.titulo, s.motivo, s.exemplos ? qsTr("%1 a conferir").arg(s.exemplos) : ""].filter(x => x).join(", "); Accessible.selected: s.id === raiz.alvo.secao
            Keys.onPressed: tecla => {
                const passo = tecla.key === Qt.Key_Down ? 1 : tecla.key === Qt.Key_Up ? -1 : 0
                if (tecla.key === Qt.Key_Return || tecla.key === Qt.Key_Space) raiz.editor.escolher(s.id)
                else if (!passo) return
                else {
                    if (tecla.modifiers & Qt.ControlModifier) raiz.editor.andarSecao(s.id, passo)
                    else if (raiz.editor.secoes[index + passo]) raiz.editor.escolher(raiz.editor.secoes[index + passo].id)
                    const agora = lista.itemAtIndex(lista.escolhida)
                    if (agora) agora.forceActiveFocus()
                }
                tecla.accepted = true
            }
            Rectangle {
                id: faixa
                width: parent.width; height: parent.height; radius: raiz.tema.medida.raio
                color: lugar.s.id === raiz.alvo.secao ? raiz.tema.cor.escolhido : toque.hovered || mao.active ? raiz.tema.cor.passar : "transparent"
                border.width: lugar.activeFocus ? 2 : 0; border.color: raiz.tema.cor.foco
                HoverHandler { id: toque }
                TapHandler { onTapped: { lugar.forceActiveFocus(); raiz.editor.escolher(lugar.s.id) } }
                DragHandler {
                    id: mao
                    enabled: lugar.s.move; xAxis.enabled: false
                    onActiveChanged: if (!active) {
                        const topo = raiz.editor.secoes.length && !raiz.editor.secoes[0].move ? 1 : 0
                        const para = Math.round((lugar.y + faixa.y) / lugar.height) - topo
                        faixa.y = 0
                        raiz.editor.moverSecao(lugar.s.id, para)
                    }
                }
                Icone { x: 8; anchors.verticalCenter: parent.verticalCenter; tamanho: 13; nome: "ordem"; visible: lugar.s.move; cor: raiz.tema.cor.texto2 }
                Texto { id: nome; x: 30; height: parent.height; verticalAlignment: Text.AlignVCenter; tema: raiz.tema; forte: lugar.s.id === raiz.alvo.secao; fraco: !!lugar.s.motivo; text: lugar.s.nome }
                Texto { anchors { left: nome.right; leftMargin: 8; right: parent.right; rightMargin: 12 } height: parent.height; verticalAlignment: Text.AlignVCenter; tema: raiz.tema; fraco: true; text: lugar.s.motivo || (lugar.s.exemplos ? qsTr("%1 a conferir").arg(lugar.s.exemplos) : "") || (lugar.s.titulo === lugar.s.nome ? "" : lugar.s.titulo) }
            }
        }
    }
    Escolha {
        id: nova
        objectName: "novaSecao"
        x: 16; anchors.top: lista.bottom; anchors.topMargin: 8; width: parent.width - 32; tema: raiz.tema
        model: raiz.editor.opcoes.secoes; currentIndex: -1; displayText: qsTr("Pôr seção nova"); Accessible.name: displayText
        onActivated: { raiz.editor.porSecao(currentValue); currentIndex = -1 }
    }
    Rectangle { id: risco; anchors { top: nova.bottom; topMargin: 10 } width: parent.width; height: 1; color: raiz.tema.cor.borda }

    Rolagem {
        id: corpo
        anchors { left: parent.left; right: parent.right; top: risco.bottom; bottom: parent.bottom }
        tema: raiz.tema
        Texto { visible: !raiz.alvo.id; width: parent.width; wrapMode: Text.Wrap; tema: raiz.tema; fraco: true; text: qsTr("Clique em uma parte do site, ou escolha uma seção acima.") }
        Column {
            visible: !!raiz.alvo.id; width: parent.width; spacing: 4
            Texto { objectName: "nomeDoAlvo"; width: parent.width; tema: raiz.tema; forte: true; font.pixelSize: raiz.tema.medida.titulo; text: raiz.noItem ? raiz.linha.nome ?? "" : raiz.alvo.nome ?? ""; Accessible.role: Accessible.Heading; Accessible.name: text }
            Botao { visible: raiz.noItem; leftPadding: 0; tema: raiz.tema; tipo: "texto"; texto: qsTr("Voltar para %1").arg(raiz.alvo.nome ?? ""); onAcionado: raiz.editor.escolher(raiz.alvo.secao) }
            Flow {
                x: -6; width: parent.width + 12; spacing: 0
                Acao { objectName: "subir"; texto: qsTr("Subir"); enabled: !!raiz.linha.sobe; onAcionado: raiz.andar(-1) }
                Acao { objectName: "descer"; texto: qsTr("Descer"); enabled: !!raiz.linha.desce; onAcionado: raiz.andar(1) }
                Acao { objectName: "esconder"; visible: !raiz.noItem; texto: raiz.alvo.visivel === false ? qsTr("Mostrar") : qsTr("Esconder"); onAcionado: raiz.editor.fazer({op: "visivel", id: raiz.alvo.secao, valor: !raiz.alvo.visivel}) }
                Acao { objectName: "duplicar"; visible: raiz.noItem || !raiz.alvo.unica; texto: qsTr("Duplicar"); onAcionado: raiz.editor.fazer({op: "duplicar", id: raiz.escolhido}) }
                Acao { objectName: "remover"; texto: qsTr("Remover"); onAcionado: raiz.editor.remover(raiz.escolhido) }
            }
        }
        Row {
            visible: !!raiz.alvo.exemplo; width: parent.width; spacing: 8
            Texto { width: parent.width - conferido.width - 8; height: conferido.height; verticalAlignment: Text.AlignVCenter; wrapMode: Text.Wrap; elide: Text.ElideNone; tema: raiz.tema; fraco: true; text: qsTr("Exemplo. A empresa faz isto? Faltam %1.").arg(raiz.editor.dados.exemplos ?? 0) }
            Botao { id: conferido; objectName: "conferido"; tema: raiz.tema; icone: "certo"; texto: qsTr("Conferido"); onAcionado: raiz.editor.conferir(raiz.alvo.item) }
        }
        Texto { visible: !!raiz.alvo.soDigitado; width: parent.width; wrapMode: Text.Wrap; tema: raiz.tema; fraco: true; text: qsTr("Só coloque o que é verdade, e diga de onde veio. Sem isso, não aparece no site.") }
        Repeater {
            id: textos
            model: (raiz.alvo.campos ?? []).length
            delegate: CampoDoSite { required property int index; width: parent.width; tema: raiz.tema; editor: raiz.editor; c: (raiz.alvo.campos ?? [])[index] ?? {}; secoes: raiz.editor.secoes.filter(s => s.move) }
        }
        Column {
            visible: !raiz.noItem && !!raiz.alvo.temItens; width: parent.width; spacing: 2
            Texto { tema: raiz.tema; fraco: true; text: qsTr("Itens"); bottomPadding: 4 }
            Repeater {
                model: (raiz.alvo.itens ?? []).length
                delegate: AbstractButton {
                    id: item
                    required property int index
                    readonly property var i: (raiz.alvo.itens ?? [])[index] ?? {id: "", nome: "", exemplo: false}
                    width: parent.width; height: 32
                    objectName: "item-" + index
                    Accessible.role: Accessible.Button; Accessible.name: i.nome + (i.exemplo ? qsTr(", exemplo") : "")
                    onClicked: raiz.editor.escolher(i.id)
                    background: Rectangle { radius: raiz.tema.medida.raio; color: item.hovered ? raiz.tema.cor.passar : "transparent"; border.width: item.visualFocus ? 2 : 0; border.color: raiz.tema.cor.foco }
                    contentItem: Item {
                        Texto { x: 8; width: parent.width - marca.width - 32; height: parent.height; verticalAlignment: Text.AlignVCenter; tema: raiz.tema; text: item.i.nome }
                        Texto { id: marca; anchors { right: parent.right; rightMargin: 28 } height: parent.height; verticalAlignment: Text.AlignVCenter; tema: raiz.tema; fraco: true; text: item.i.exemplo ? qsTr("exemplo") : "" }
                        Icone { anchors { right: parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter } tamanho: 13; nome: "direita"; cor: raiz.tema.cor.texto2 }
                    }
                }
            }
            Botao { objectName: "novoItem"; tema: raiz.tema; tipo: "texto"; icone: "mais"; texto: qsTr("Novo %1").arg(raiz.alvo.nomeItem ?? ""); onAcionado: raiz.editor.porItem(raiz.alvo.secao) }
        }
        ImagemDoSite { visible: !!raiz.alvo.aceitaImagem; width: parent.width; tema: raiz.tema; editor: raiz.editor; imagem: raiz.alvo.imagem ?? {}; lugar: raiz.alvo.donoDaImagem ?? ""; logo: !!raiz.alvo.logo; onTirar: raiz.editor.fazer({op: "imagem", id: lugar, sha256: null}) }
        Column {
            visible: !raiz.noItem && !!raiz.alvo.id; width: parent.width; spacing: 8
            LinhaEscolha { tema: raiz.tema; objectName: "variante"; nome: qsTr("Desenho"); opcoes: raiz.alvo.variantes ?? []; atual: raiz.alvo.variante; onEscolhida: valor => raiz.editor.fazer({op: "variante", id: raiz.alvo.secao, valor: valor}) }
            LinhaEscolha { tema: raiz.tema; objectName: "fundo"; nome: qsTr("Fundo"); opcoes: [...raiz.editor.opcoes.fundos.map(f => ({id: "cor " + f.id, nome: f.nome})), ...raiz.editor.opcoes.fundos.map(f => ({id: "degrade " + f.id, nome: qsTr("Degradê, %1").arg(f.nome.toLowerCase())}))]; atual: raiz.alvo.fundo ? raiz.alvo.fundo.tipo + " " + raiz.alvo.fundo.valor : ""; onEscolhida: valor => { const p = valor.split(" "); raiz.editor.fazer({op: "fundo", id: raiz.alvo.secao, tipo: p[0], valor: p[1]}) } }
            Row {
                Texto { width: 104; height: 32; verticalAlignment: Text.AlignVCenter; tema: raiz.tema; fraco: true; text: qsTr("Cor do fundo") }
                EscolheCor { tema: raiz.tema; nome: qsTr("Cor do fundo"); atual: raiz.alvo.fundo && raiz.alvo.fundo.tipo !== "imagem" ? raiz.alvo.fundo.valor : ""; cores: ["fundo", "principal", "destaque", "texto"].map(k => ({nome: k, valor: k, cor: raiz.editor.tema[k] ?? raiz.tema.cor.fundo})); onEscolhida: valor => raiz.editor.fazer({op: "fundo", id: raiz.alvo.secao, tipo: "cor", valor: valor}) }
            }
            ImagemDoSite { width: parent.width; tema: raiz.tema; editor: raiz.editor; titulo: qsTr("Imagem no fundo"); imagem: raiz.alvo.imagemFundo ?? {}; lugar: "fundo:" + (raiz.alvo.secao ?? ""); onTirar: raiz.editor.fazer({op: "fundo", id: raiz.alvo.secao, tipo: "cor", valor: "fundo"}) }
        }
    }
}
