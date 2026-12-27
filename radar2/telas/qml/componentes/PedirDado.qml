import QtQuick

// Algumas etapas pedem um dado: dia e hora, valor ou motivo.
Janelinha {
    id: pedir
    objectName: "pedirDado"
    required property var empresas
    property string etapa
    property int empresa
    title: etapa === "agendado" ? qsTr("Quando vai ser?") : etapa === "convertido" ? qsTr("Por quanto você vendeu?") : qsTr("Por que não deu certo?")
    primeiro: etapa === "agendado" ? dia.campo : etapa === "convertido" ? valor.campo : motivo
    width: 400
    onAboutToShow: { dia.texto = ""; hora.texto = ""; valor.texto = ""; motivo.currentIndex = 0; tipo.currentIndex = 0 }
    function guardar() { if (empresas.mudarComDado(empresa, etapa, {dia: dia.texto, hora: hora.texto, tipo: tipo.currentValue, valor: valor.texto, motivo: motivo.currentValue})) close() }
    Connections { target: pedir.empresas; function onPerguntar(etapa, empresa) { pedir.etapa = etapa; pedir.empresa = empresa; pedir.open() } }

    Row {
        visible: pedir.etapa === "agendado"; spacing: 12
        Column {
            spacing: 4
            Texto { tema: pedir.tema; text: qsTr("O que é"); fraco: true }
            Escolha { id: tipo; width: 120; implicitHeight: pedir.tema.medida.controle; tema: pedir.tema; model: [{id: "reuniao", nome: qsTr("Reunião")}, {id: "ligacao", nome: qsTr("Ligação")}]; Accessible.name: qsTr("O que é: %1").arg(displayText) }
        }
        CampoNome { id: dia; objectName: "pedir-dia"; width: 104; tema: pedir.tema; rotulo: qsTr("Dia"); dica: "28/12"; limite: 10; onEnviado: pedir.guardar() }
        CampoNome { id: hora; objectName: "pedir-hora"; width: 104; tema: pedir.tema; rotulo: qsTr("Hora"); dica: "14h30"; limite: 5; onEnviado: pedir.guardar() }
    }
    CampoNome { id: valor; objectName: "pedir-valor"; visible: pedir.etapa === "convertido"; width: 200; tema: pedir.tema; rotulo: qsTr("Valor em reais"); dica: "250,00"; limite: 14; onEnviado: pedir.guardar() }
    Escolha { id: motivo; objectName: "pedir-motivo"; visible: pedir.etapa === "perdido"; width: 260; implicitHeight: pedir.tema.medida.controle; tema: pedir.tema; model: pedir.empresas.motivos; Accessible.name: qsTr("Motivo: %1").arg(displayText) }
    botoes: [
        Botao { objectName: "pedir-guardar"; tema: pedir.tema; tipo: "principal"; texto: pedir.etapa === "agendado" ? qsTr("Marcar") : pedir.etapa === "convertido" ? qsTr("Registrar a venda") : qsTr("Mover para Perdido"); onAcionado: pedir.guardar() },
        Botao { tema: pedir.tema; tipo: "texto"; texto: qsTr("Cancelar"); onAcionado: pedir.close() }
    ]
}
