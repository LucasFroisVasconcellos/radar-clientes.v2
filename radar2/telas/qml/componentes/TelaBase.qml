import QtQuick
import QtQuick.Controls.Basic

// Toda tela simples comeca daqui: cabecalho, conteudo e os cinco estados.
Item {
    id: base
    required property var tema
    required property var ponte
    property string titulo
    property string resumo: estado === "carregando" ? qsTr("Carregando") : estado === "erro" ? qsTr("Não foi possível concluir") : estado === "sem_internet" ? qsTr("Sem internet") : estado === "pronta" ? qsTr("Pronto") : qsTr("Nada por aqui ainda")
    property string estado: "vazia"
    property string icone: "janela"
    property string mensagem: estado === "carregando" ? qsTr("Aguarde enquanto preparo esta tela.") : estado === "erro" ? qsTr("Tente de novo.") : estado === "sem_internet" ? qsTr("Confira a conexão e tente de novo.") : estado === "pronta" ? "" : qsTr("Esta tela entra na fase %1.").arg(fase)
    property int fase: 2
    property string acao
    property bool podeParar: false
    signal acionada
    signal parar
    signal irPara(string tela)
    default property alias conteudo: corpo.data
    Accessible.role: Accessible.Pane
    Accessible.name: titulo
    Accessible.description: resumo + ". " + mensagem
    onEstadoChanged: Qt.callLater(function() { base.Accessible.announce(base.resumo + ". " + base.mensagem, Accessible.Polite) })

    Cabecalho { id: topo; width: parent.width; height: 56; tema: base.tema; titulo: base.titulo }
    Item { id: corpo; anchors { left: parent.left; right: parent.right; top: topo.bottom; bottom: parent.bottom } visible: base.estado === "pronta" }
    Column {
        visible: base.estado !== "pronta"
        anchors.centerIn: corpo; width: Math.min(420, parent.width - 64); spacing: 10
        BusyIndicator { objectName: "girando"; visible: base.estado === "carregando"; running: visible; anchors.horizontalCenter: parent.horizontalCenter; palette.dark: base.tema.cor.principal; Accessible.name: base.resumo }
        Icone { visible: base.estado !== "carregando"; tamanho: 28; nome: base.estado === "erro" ? "alerta" : base.icone; cor: base.estado === "erro" ? base.tema.cor.perigo : base.tema.cor.texto2; anchors.horizontalCenter: parent.horizontalCenter }
        Texto { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; tema: base.tema; text: base.resumo; forte: true; font.pixelSize: base.tema.medida.titulo }
        Texto { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; tema: base.tema; text: base.mensagem; fraco: true }
        Botao {
            objectName: "acaoEstado"
            visible: !!base.acao && ["vazia", "erro", "sem_internet"].includes(base.estado)
            tema: base.tema; texto: base.acao; tipo: "principal"
            anchors.horizontalCenter: parent.horizontalCenter
            Accessible.name: texto; Accessible.role: Accessible.Button
            onAcionado: base.acionada()
        }
        Botao {
            objectName: "pararEstado"
            visible: base.estado === "carregando" && base.podeParar
            tema: base.tema; texto: qsTr("Parar")
            anchors.horizontalCenter: parent.horizontalCenter
            Accessible.name: texto; Accessible.role: Accessible.Button
            onAcionado: base.parar()
        }
    }
}
