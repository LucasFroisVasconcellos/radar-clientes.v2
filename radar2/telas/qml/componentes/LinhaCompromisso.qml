import QtQuick

// Um compromisso com o que da para fazer com ele. Igual na Agenda e na ficha.
Item {
    id: linha
    required property var tema
    required property var agenda
    required property var c
    property bool naFicha: false
    signal abrir(int empresa)
    width: parent ? parent.width : 0; height: naFicha ? 72 : 48
    Texto { id: hora; y: linha.naFicha ? 6 : 0; height: linha.naFicha ? 18 : parent.height; width: linha.naFicha ? 120 : 150; verticalAlignment: Text.AlignVCenter; tema: linha.tema; color: linha.c.atrasado ? linha.tema.cor.perigo : linha.tema.cor.texto; text: linha.c.atrasado || linha.naFicha ? linha.c.quando : linha.c.hora }
    Column {
        anchors { left: hora.right; right: linha.naFicha ? parent.right : acoes.left; rightMargin: 12 } y: linha.naFicha ? 6 : 6; spacing: 2
        Texto { width: parent.width; tema: linha.tema; forte: !linha.c.feito; fraco: linha.c.feito; text: linha.c.titulo }
        Texto { visible: !linha.naFicha; width: parent.width; tema: linha.tema; fraco: true; text: [linha.c.tipo, linha.c.detalhe, linha.c.feito ? qsTr("Feito") : linha.c.nuvem].filter(x => x).join(". ") }
    }
    Row {
        id: acoes
        visible: !linha.c.feito; spacing: 2
        anchors { right: parent.right; bottom: parent.bottom; bottomMargin: linha.naFicha ? 8 : 10 }
        Botao { objectName: "feito-" + linha.c.id; tema: linha.tema; texto: qsTr("Feito"); Accessible.name: texto + ": " + linha.c.titulo; onAcionado: linha.agenda.concluir(linha.c.id, "feito") }
        Botao { objectName: "amanha-" + linha.c.id; tema: linha.tema; tipo: "texto"; texto: qsTr("Mais 1 dia"); Accessible.name: texto + ": " + linha.c.titulo; onAcionado: linha.agenda.adiarUmDia(linha.c.id) }
        Botao { objectName: "adiar-" + linha.c.id; tema: linha.tema; tipo: "texto"; texto: qsTr("Mudar"); Accessible.name: qsTr("Mudar o dia: %1").arg(linha.c.titulo); onAcionado: linha.agenda.mudarHora(linha.c.id) }
        Botao { objectName: "cancelar-" + linha.c.id; tema: linha.tema; tipo: "texto"; texto: qsTr("Cancelar"); Accessible.name: texto + ": " + linha.c.titulo; onAcionado: linha.agenda.concluir(linha.c.id, "cancelado") }
        Botao { visible: !linha.naFicha && linha.agenda.google.situacao !== "ligado" && !linha.c.atrasado; tema: linha.tema; tipo: "texto"; texto: qsTr("Pôr no Google"); Accessible.name: texto + ": " + linha.c.titulo; onAcionado: linha.agenda.abrirNoGoogle(linha.c.id) }
        Botao { visible: !linha.naFicha && linha.c.empresa > 0; tema: linha.tema; tipo: "texto"; texto: qsTr("Ficha"); Accessible.name: qsTr("Abrir a ficha: %1").arg(linha.c.titulo); onAcionado: linha.abrir(linha.c.empresa) }
    }
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: linha.tema.cor.borda }
}
