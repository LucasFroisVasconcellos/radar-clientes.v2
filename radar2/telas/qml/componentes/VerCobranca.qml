import QtQuick
import QtQuick.Dialogs

// Uma cobranca: QR Code e mensagem se esta em aberto; recibo se foi paga. Serve tambem para o Pix de teste.
Janelinha {
    id: ver
    objectName: "verCobranca"
    required property var dinheiro
    required property var envio
    property var c: ({})
    readonly property bool aberta: c.situacao === "aberta"
    readonly property bool teste: c.situacao === "teste"
    readonly property bool paga: c.situacao === "paga"
    title: c.titulo ?? ""
    width: Math.min(600, parent ? parent.width - 48 : 600)
    Connections { target: ver.dinheiro; function onMostrar(c) { ver.c = c; dia.texto = c.hoje ?? ""; motivo.texto = ""; texto.text = c.mensagem ?? ""; ver.open() } }
    Texto { visible: !ver.teste; width: parent.width; wrapMode: Text.Wrap; tema: ver.tema; color: ver.c.alerta ? ver.tema.cor.perigo : ver.tema.cor.texto2; text: qsTr("%1. %2.").arg(ver.c.detalhe ?? "").arg(ver.c.quando ?? "") }
    Texto { visible: ver.teste; width: parent.width; wrapMode: Text.Wrap; tema: ver.tema; text: qsTr("1. Abra o aplicativo de um banco e leia o código. Use outra conta, se puder.\n2. Veja se aparece o seu nome e R$ 0,01.\n3. Pague e confira no extrato se caiu.") }
    Row {
        visible: ver.aberta || ver.teste; width: parent.width; spacing: 16
        Image { id: qr; objectName: "qrPix"; width: 200; height: 200; source: ver.c.qr ?? ""; smooth: false; fillMode: Image.PreserveAspectFit; Accessible.role: Accessible.Graphic; Accessible.name: qsTr("QR Code do Pix") }
        Column {
            width: parent.width - qr.width - 16; spacing: 8
            Texto { width: parent.width; wrapMode: Text.Wrap; tema: ver.tema; text: qsTr("Quem recebe: %1").arg(ver.c.quemRecebe ?? "") }
            Botao { objectName: "copiarCodigo"; tema: ver.tema; texto: qsTr("Copiar o código Pix"); onAcionado: ver.dinheiro.copiarCodigo() }
            Botao { objectName: "copiarQr"; tema: ver.tema; tipo: "texto"; texto: qsTr("Copiar o QR Code"); onAcionado: ver.dinheiro.copiarQr() }
        }
    }
    CampoLongo { id: texto; objectName: "mensagemCobranca"; visible: ver.aberta; width: parent.width; tema: ver.tema; nome: qsTr("Mensagem para enviar") }
    Row {
        visible: ver.aberta; spacing: 8
        Botao { objectName: "whatsappCobranca"; visible: (ver.c.empresa ?? 0) > 0; tema: ver.tema; tipo: "principal"; icone: "conversa"; texto: qsTr("Abrir WhatsApp"); onAcionado: ver.envio.conversarSobre(ver.c.empresa, texto.text) }
        Botao { tema: ver.tema; texto: qsTr("Copiar mensagem"); onAcionado: ver.envio.copiarTexto(texto.text) }
    }
    Rectangle { visible: ver.aberta || ver.paga; width: parent.width; height: 1; color: ver.tema.cor.borda }
    Row {
        visible: ver.aberta; spacing: 12
        CampoNome { id: dia; objectName: "pagou-dia"; width: 120; tema: ver.tema; rotulo: qsTr("Caiu na conta em"); limite: 10 }
        Botao { objectName: "marcarPaga"; anchors.bottom: parent.bottom; tema: ver.tema; texto: qsTr("Marcar como paga"); onAcionado: if (ver.dinheiro.pagar(ver.c.id, dia.texto)) { const id = ver.c.id; ver.close(); ver.dinheiro.abrir(id) } }
    }
    Row {
        visible: ver.paga; spacing: 8
        Botao { objectName: "abrirRecibo"; tema: ver.tema; tipo: "principal"; texto: qsTr("Abrir a pasta do recibo"); onAcionado: ver.dinheiro.abrirRecibos(ver.c.id) }
        Botao { tema: ver.tema; texto: qsTr("Salvar o recibo"); onAcionado: salvar.open() }
    }
    Row {
        visible: ver.paga; spacing: 12
        CampoNome { id: motivo; objectName: "motivoDesmarcar"; width: 300; tema: ver.tema; rotulo: qsTr("Marcou por engano? Escreva o motivo"); limite: 200 }
        Botao { objectName: "desmarcar"; anchors.bottom: parent.bottom; tema: ver.tema; tipo: "texto"; texto: qsTr("Voltar para em aberto"); onAcionado: if (ver.dinheiro.desmarcar(ver.c.id, motivo.texto)) ver.close() }
    }
    FileDialog { id: salvar; title: qsTr("Salvar o recibo"); fileMode: FileDialog.SaveFile; defaultSuffix: "pdf"; nameFilters: [qsTr("PDF (*.pdf)")]; onAccepted: ver.dinheiro.salvarRecibo(ver.c.id, selectedFile) }
    botoes: [
        Botao { objectName: "pixCaiu"; visible: ver.teste; tema: ver.tema; tipo: "principal"; texto: qsTr("Fiz um Pix de teste e caiu na minha conta"); onAcionado: { ver.dinheiro.pixCaiu(); ver.close() } },
        Botao { objectName: "reabrirCobranca"; visible: ver.c.situacao === "cancelada"; tema: ver.tema; tipo: "principal"; texto: qsTr("Reabrir"); onAcionado: { ver.dinheiro.reabrir(ver.c.id); ver.close() } },
        Botao { tema: ver.tema; texto: qsTr("Fechar"); onAcionado: ver.close() },
        Botao { objectName: "cancelarCobranca"; visible: ver.aberta; tema: ver.tema; tipo: "texto"; texto: qsTr("Cancelar a cobrança"); onAcionado: { ver.dinheiro.cancelar(ver.c.id); ver.close() } }
    ]
}
