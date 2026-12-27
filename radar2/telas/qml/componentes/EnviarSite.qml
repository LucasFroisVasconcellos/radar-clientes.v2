import QtQuick
import QtQuick.Dialogs

// O que vai para o cliente: link da amostra, foto e proposta. Nada sai sem um clique dele.
Janelinha {
    id: enviar
    objectName: "enviarSite"
    required property var envio
    required property var entrega
    required property string nome
    readonly property var a: envio.amostra
    readonly property bool noAr: a.estado === "no_ar"
    property string qual: "computador"
    title: qsTr("Enviar para %1").arg(nome)
    width: Math.min(620, parent ? parent.width - 48 : 620)
    primeiro: publicar.visible ? publicar : fechar

    component Risco: Rectangle { width: parent.width; height: 1; color: enviar.tema.cor.borda }
    component Titulo: Texto { tema: enviar.tema; forte: true; Accessible.role: Accessible.Heading; Accessible.name: text }

    Titulo { text: qsTr("Link da amostra") }
    Texto { objectName: "textoAmostra"; width: parent.width; wrapMode: Text.Wrap; tema: enviar.tema; text: enviar.envio.andamento || (enviar.a.texto ?? "") }
    Texto { objectName: "erroAmostra"; visible: !!enviar.envio.erro && !enviar.envio.andamento; width: parent.width; wrapMode: Text.Wrap; elide: Text.ElideNone; tema: enviar.tema; forte: true; text: qsTr("Não deu certo: %1").arg(enviar.envio.erro) }
    Row {
        visible: !!enviar.envio.publicacaoParada && !enviar.a.entregue; spacing: 12
        Texto { height: 32; verticalAlignment: Text.AlignVCenter; tema: enviar.tema; text: enviar.envio.publicacaoParada }
        Botao { objectName: "continuarPublicar"; tema: enviar.tema; texto: qsTr("Continuar"); Accessible.name: qsTr("Continuar a publicação"); onAcionado: enviar.envio.publicar() }
    }
    Row {
        visible: (enviar.a.fotosDaEmpresa ?? 0) > 0
        CaixaMarca { objectName: "autorizadas"; width: 32; height: 32; indicator.x: 0; tema: enviar.tema; checked: !!enviar.a.autorizadas; Accessible.name: qsTr("O dono autorizou usar as fotos da empresa"); onToggled: { enviar.envio.autorizarFotos(checked); checked = Qt.binding(() => !!enviar.a.autorizadas) } }
        Texto { height: 32; verticalAlignment: Text.AlignVCenter; tema: enviar.tema; text: qsTr("O dono autorizou usar as fotos da empresa. Sem isso, elas não vão no link.") }
    }
    Texto { objectName: "faltaNome"; visible: enviar.noAr && !!enviar.a.faltaNome; width: parent.width; wrapMode: Text.Wrap; elide: Text.ElideNone; tema: enviar.tema; forte: true; text: qsTr("Preencha Seu nome em Ajustes, Limites e serviços. Sem ele, o cliente não sabe quem está falando.") }
    CampoLongo { id: mensagem; objectName: "mensagemAmostra"; visible: enviar.noAr && !enviar.a.faltaNome; width: parent.width; tema: enviar.tema; nome: qsTr("Mensagem para enviar"); readonly property string pronta: enviar.a.mensagem ?? ""; onProntaChanged: text = pronta; Component.onCompleted: text = pronta }
    Texto { visible: enviar.noAr && !enviar.a.faltaNome; width: parent.width; wrapMode: Text.Wrap; elide: Text.ElideNone; tema: enviar.tema; fraco: true; text: qsTr("Abrir WhatsApp já copia a imagem do site no celular. Na conversa, aperte Ctrl+V para colar e envie.") }
    Flow {
        width: parent.width; spacing: 8
        Botao { objectName: "whatsappAmostra"; visible: enviar.noAr && !enviar.a.faltaNome; enabled: !enviar.envio.andamento; tema: enviar.tema; tipo: "principal"; icone: "conversa"; texto: qsTr("Abrir WhatsApp"); onAcionado: enviar.envio.abrirWhatsapp(mensagem.text) }
        Botao { objectName: "copiarLink"; visible: enviar.noAr; tema: enviar.tema; texto: qsTr("Copiar link"); onAcionado: enviar.envio.copiarTexto(enviar.a.link) }
        Botao { visible: enviar.noAr && !enviar.a.faltaNome; tema: enviar.tema; texto: qsTr("Copiar mensagem"); onAcionado: enviar.envio.copiarTexto(mensagem.text) }
        Botao { id: publicar; objectName: "publicar"; visible: !enviar.a.entregue; enabled: !enviar.envio.ocupado; tema: enviar.tema; tipo: enviar.noAr ? "secundario" : "principal"; texto: enviar.a.estado === "nenhuma" ? qsTr("Publicar por 1 dia") : qsTr("Renovar por 1 dia"); onAcionado: enviar.envio.publicar() }
        Botao { objectName: "tirarDoAr"; visible: ["no_ar", "sem_prova"].includes(enviar.a.estado); enabled: !enviar.envio.ocupado; tema: enviar.tema; tipo: "texto"; texto: qsTr("Tirar do ar"); onAcionado: enviar.envio.tirar() }
    }
    Risco { }
    Titulo { text: qsTr("Foto do site") }
    Repeater {
        model: enviar.envio.fotos.length
        delegate: Row {
            id: foto
            required property int index
            readonly property var f: enviar.envio.fotos[index] ?? ({})
            spacing: 8
            Texto { width: 90; height: 32; verticalAlignment: Text.AlignVCenter; tema: enviar.tema; text: foto.f.nome ?? "" }
            Botao { objectName: "foto-" + foto.f.id; enabled: !enviar.envio.ocupado; tema: enviar.tema; texto: foto.f.tem ? qsTr("Tirar outra") : qsTr("Tirar foto"); Accessible.name: texto + ": " + foto.f.nome; onAcionado: enviar.envio.tirarFoto(foto.f.id) }
            Botao { objectName: "copiar-" + foto.f.id; visible: !!foto.f.tem; tema: enviar.tema; texto: qsTr("Copiar imagem"); Accessible.name: texto + ": " + foto.f.nome; onAcionado: enviar.envio.copiarFoto(foto.f.id) }
            Botao { visible: !!foto.f.tem; tema: enviar.tema; tipo: "texto"; texto: qsTr("Salvar"); Accessible.name: texto + ": " + foto.f.nome; onAcionado: { enviar.qual = foto.f.id; salvar.open() } }
            Botao { visible: !!foto.f.tem; tema: enviar.tema; tipo: "texto"; texto: qsTr("Abrir a pasta"); onAcionado: enviar.envio.abrirFotos() }
        }
    }
    Risco { }
    Row {
        width: parent.width; spacing: 8
        Column {
            width: parent.width - proposta.width - 8; spacing: 2
            Titulo { text: qsTr("Proposta em PDF") }
            Texto { width: parent.width; wrapMode: Text.Wrap; tema: enviar.tema; fraco: true; text: qsTr("Tire antes a foto de computador para ela sair na proposta.") }
        }
        Botao { id: proposta; objectName: "fazerProposta"; tema: enviar.tema; texto: qsTr("Fazer a proposta"); onAcionado: { enviar.close(); enviar.envio.novaProposta(0) } }
    }
    Risco { }
    Row {
        width: parent.width; spacing: 8
        Column {
            width: parent.width - entregar.width - 8; spacing: 2
            Titulo { text: qsTr("Site vendido") }
            Texto { width: parent.width; wrapMode: Text.Wrap; tema: enviar.tema; fraco: true; text: qsTr("Uma pasta com o site inteiro, para o cliente guardar e pôr no ar.") }
        }
        Botao { id: entregar; objectName: "entregar"; tema: enviar.tema; texto: qsTr("Entregar o site"); onAcionado: { enviar.close(); enviar.entrega.abrir() } }
    }
    FileDialog { id: salvar; title: qsTr("Salvar a foto"); fileMode: FileDialog.SaveFile; defaultSuffix: "png"; nameFilters: [qsTr("Imagem (*.png)")]; onAccepted: enviar.envio.salvarFoto(enviar.qual, selectedFile) }
    botoes: [ Botao { id: fechar; objectName: "fecharEnvio"; tema: enviar.tema; tipo: "texto"; texto: qsTr("Fechar"); onAcionado: enviar.close() } ]
}
