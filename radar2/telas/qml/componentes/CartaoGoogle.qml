import QtQuick
import QtQuick.Dialogs

// Login do Google Agenda: arquivo dele, entrar no navegador e sair.
Column {
    id: raiz
    required property var tema
    required property var agenda
    readonly property var g: agenda.google
    width: parent ? parent.width : 0; spacing: 10
    Row {
        spacing: 10
        Texto { tema: raiz.tema; text: qsTr("Google Agenda"); forte: true; font.pixelSize: raiz.tema.medida.titulo; Accessible.role: Accessible.Heading; Accessible.name: text }
        Icone { nome: raiz.g.situacao === "ligado" && !raiz.g.erro ? "certo" : "alerta"; tamanho: 16; cor: raiz.g.situacao === "ligado" && !raiz.g.erro ? raiz.tema.cor.sucesso : raiz.tema.cor.texto2; anchors.verticalCenter: parent.verticalCenter }
        Texto { objectName: "situacao-google"; tema: raiz.tema; fraco: true; anchors.verticalCenter: parent.verticalCenter; text: ({ligado: qsTr("Ligado"), entrando: qsTr("Esperando você no navegador"), sem_login: qsTr("Falta entrar"), sem_arquivo: qsTr("Falta configurar")})[raiz.g.situacao] ?? "" }
    }
    Texto { width: parent.width; wrapMode: Text.Wrap; tema: raiz.tema; text: qsTr("Copia os compromissos para uma agenda chamada Radar do Cliente, com aviso 30 e 5 minutos antes. O app não vê as suas outras agendas.") }
    Texto { width: parent.width; wrapMode: Text.Wrap; tema: raiz.tema; fraco: true; text: qsTr("Em console.cloud.google.com, ligue a Google Calendar API, crie uma credencial do tipo App para computador e baixe o JSON.") }
    Texto { visible: text; width: parent.width; wrapMode: Text.Wrap; tema: raiz.tema; color: raiz.tema.cor.perigo; text: raiz.g.erro ?? "" }
    Row {
        spacing: 8
        Botao { objectName: "googleArquivo"; visible: raiz.g.situacao !== "entrando" && raiz.g.situacao !== "ligado"; tema: raiz.tema; tipo: raiz.g.situacao === "sem_arquivo" ? "secundario" : "texto"; texto: raiz.g.situacao === "sem_arquivo" ? qsTr("Escolher o arquivo do Google") : qsTr("Trocar o arquivo"); onAcionado: escolher.open() }
        Botao { objectName: "googleEntrar"; visible: raiz.g.situacao === "sem_login" || (raiz.g.situacao === "ligado" && !!raiz.g.vencido); tema: raiz.tema; texto: raiz.g.vencido ? qsTr("Entrar de novo") : qsTr("Entrar no Google"); onAcionado: raiz.agenda.entrar() }
        Botao { visible: raiz.g.situacao === "ligado" && !!raiz.g.erro && !raiz.g.vencido; tema: raiz.tema; texto: qsTr("Tentar de novo"); onAcionado: raiz.agenda.tentarDeNovo() }
        Botao { objectName: "googleCancelar"; visible: raiz.g.situacao === "entrando"; tema: raiz.tema; texto: qsTr("Cancelar o login"); onAcionado: raiz.agenda.cancelarLogin() }
        Botao { objectName: "googleSair"; visible: raiz.g.situacao === "ligado"; tema: raiz.tema; tipo: "texto"; texto: qsTr("Sair do Google"); onAcionado: raiz.agenda.sair() }
    }
    FileDialog { id: escolher; title: qsTr("Arquivo do Google"); nameFilters: [qsTr("Arquivo do Google (*.json)")]; onAccepted: raiz.agenda.escolherArquivo(selectedFile) }
    Rectangle { width: parent.width; height: 1; color: raiz.tema.cor.borda }
}
