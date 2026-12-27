import QtQuick

// Compromisso novo, ou so o dia e a hora de um que ja existe.
Janelinha {
    id: pedir
    objectName: "pedirCompromisso"
    required property var agenda
    property var p: ({})
    readonly property bool novo: !p.id
    title: !novo ? qsTr("Mudar o dia: %1").arg(p.nome) : p.nome ? qsTr("Novo compromisso com %1").arg(p.nome) : qsTr("Novo compromisso")
    width: 460
    primeiro: novo ? oque.campo : dia.campo
    function guardar() { if (agenda.guardar({id: p.id, empresa: p.empresa, tipo: tipo.currentValue, titulo: oque.texto, detalhe: detalhe.texto, dia: dia.texto, hora: hora.texto})) close() }
    Connections { target: pedir.agenda; function onPedir(p) { pedir.p = p; tipo.currentIndex = 0; dia.texto = p.dia; hora.texto = p.hora; oque.texto = p.nome && !p.id ? qsTr("Reunião: %1").arg(p.nome) : ""; detalhe.texto = ""; pedir.open() } }
    Row {
        spacing: 12
        Column {
            visible: pedir.novo; spacing: 4
            Texto { tema: pedir.tema; text: qsTr("Tipo"); fraco: true }
            Escolha { id: tipo; width: 120; implicitHeight: pedir.tema.medida.controle; tema: pedir.tema; model: pedir.agenda.tipos; Accessible.name: qsTr("Tipo: %1").arg(displayText); onActivated: if (pedir.p.nome) oque.texto = displayText + ": " + pedir.p.nome }
        }
        CampoNome { id: dia; objectName: "compromisso-dia"; width: 104; tema: pedir.tema; rotulo: qsTr("Dia"); limite: 10; onEnviado: pedir.guardar() }
        CampoNome { id: hora; objectName: "compromisso-hora"; width: 104; tema: pedir.tema; rotulo: qsTr("Hora"); limite: 5; onEnviado: pedir.guardar() }
    }
    CampoNome { id: oque; objectName: "compromisso-titulo"; visible: pedir.novo; width: parent.width; tema: pedir.tema; rotulo: qsTr("O que é"); limite: 160; onEnviado: pedir.guardar() }
    CampoNome { id: detalhe; visible: pedir.novo; width: parent.width; tema: pedir.tema; rotulo: qsTr("O que fazer, se quiser"); limite: 300; onEnviado: pedir.guardar() }
    botoes: [
        Botao { objectName: "compromisso-guardar"; tema: pedir.tema; tipo: "principal"; texto: pedir.novo ? qsTr("Marcar") : qsTr("Mudar o dia"); onAcionado: pedir.guardar() },
        Botao { tema: pedir.tema; tipo: "texto"; texto: qsTr("Cancelar"); onAcionado: pedir.close() }
    ]
}
