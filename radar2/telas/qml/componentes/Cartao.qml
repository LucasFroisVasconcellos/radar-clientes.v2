import QtQuick

// Cartao do funil. Arrasta com o mouse; no teclado, Ctrl + setas muda de etapa e Enter abre a ficha.
Item {
    id: lugar
    required property var tema
    required property var empresa
    required property Item palco
    property bool escolhida: false
    signal escolher()
    signal abrir()
    signal mover(int passo)
    height: 80
    activeFocusOnTab: true
    Accessible.role: Accessible.ListItem; Accessible.name: qsTr("%1, %2, %3").arg(empresa.nome).arg(empresa.etapaNome).arg(empresa.passo || empresa.situacao)
    Keys.onPressed: tecla => {
        if (tecla.modifiers & Qt.ControlModifier && (tecla.key === Qt.Key_Right || tecla.key === Qt.Key_Left)) { mover(tecla.key === Qt.Key_Right ? 1 : -1); tecla.accepted = true }
        else if (tecla.key === Qt.Key_Return || tecla.key === Qt.Key_Enter) { escolher(); abrir(); tecla.accepted = true }
    }
    Rectangle {
        id: cartao
        property int empresaId: lugar.empresa.id
        width: lugar.width; height: lugar.height; radius: lugar.tema.medida.raio
        color: lugar.tema.cor.superficie
        border.width: lugar.escolhida || lugar.activeFocus ? 2 : 1
        border.color: lugar.escolhida || lugar.activeFocus ? lugar.tema.cor.principal : toque.hovered ? lugar.tema.cor.bordaCampo : lugar.tema.cor.borda
        Drag.active: mao.active; Drag.keys: ["empresa"]; Drag.hotSpot.x: width / 2; Drag.hotSpot.y: 20
        HoverHandler { id: toque }
        TapHandler { onTapped: { lugar.forceActiveFocus(); lugar.escolher() } onDoubleTapped: { lugar.escolher(); lugar.abrir() } }
        DragHandler {
            id: mao
            onActiveChanged: { if (active) { lugar.palco.arrastando = true; lugar.escolher() } else { lugar.palco.arrastando = false; cartao.Drag.drop(); cartao.x = 0; cartao.y = 0 } }
        }
        states: State { when: mao.active; ParentChange { target: cartao; parent: lugar.palco } PropertyChanges { cartao.opacity: 0.92; cartao.z: 10 } }
        Texto { x: 12; y: 10; width: parent.width - 24; tema: lugar.tema; forte: true; text: lugar.empresa.nome }
        Texto { x: 12; y: 29; width: parent.width - 24 - direita.width - 8; tema: lugar.tema; fraco: true; text: lugar.empresa.ramo }
        Texto { id: direita; y: 29; anchors { right: parent.right; rightMargin: 12 } tema: lugar.tema; forte: true; text: lugar.empresa.valor || qsTr("Nota %1").arg(lugar.empresa.nota) }
        Icone { x: 12; y: 53; tamanho: 14; nome: lugar.empresa.atrasado ? "alerta" : lugar.empresa.etapa === "convertido" ? "certo" : lugar.empresa.passo ? "relogio" : "janela"; cor: lugar.empresa.atrasado ? lugar.tema.cor.perigo : lugar.empresa.etapa === "convertido" ? lugar.tema.cor.sucesso : lugar.tema.cor.texto2 }
        Texto { x: 32; y: 52; width: parent.width - 44; tema: lugar.tema; fraco: true; color: lugar.empresa.atrasado ? lugar.tema.cor.perigo : lugar.tema.cor.texto2; text: lugar.empresa.passo || lugar.empresa.situacao }
    }
}
