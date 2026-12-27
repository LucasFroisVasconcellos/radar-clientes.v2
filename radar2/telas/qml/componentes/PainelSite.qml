import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Dialogs

// Visual, contato, busca do Google e extras: vale para o site inteiro.
Rolagem {
    id: raiz
    required property var editor
    property bool visual: true
    readonly property var t: editor.tema
    readonly property var d: editor.dados
    function mudar(campo, valor) { editor.fazer({op: "tema", campo: campo, valor: valor}) }

    FileDialog { id: variasFotos; title: qsTr("Escolher as fotos da empresa"); fileMode: FileDialog.OpenFiles; nameFilters: [qsTr("Imagens (*.jpg *.jpeg *.png *.webp)")]; onAccepted: raiz.editor.porFotos(selectedFiles) }

    component Dado: CampoNome {
        property string grupo: "contato"
        property string chave
        property string valor: raiz.d[chave] ?? ""
        objectName: "dado-" + chave
        width: parent.width; tema: raiz.tema
        Component.onCompleted: texto = valor
        onValorChanged: if (!campo.activeFocus) texto = valor
        campo.onEditingFinished: if (texto !== valor && !raiz.editor.dado(grupo, chave, texto)) texto = valor
    }
    component Titulo: Texto { tema: raiz.tema; forte: true; Accessible.role: Accessible.Heading; Accessible.name: text }

    // ---- visual
    Column {
        visible: raiz.visual; width: parent.width; spacing: 10
        Titulo { text: qsTr("Cores") }
        Repeater {
            model: raiz.editor.opcoes.cores
            delegate: Row {
                id: cor
                required property var modelData
                Texto { width: 104; height: 32; verticalAlignment: Text.AlignVCenter; tema: raiz.tema; fraco: true; text: cor.modelData.nome }
                EscolheCor { tema: raiz.tema; nome: cor.modelData.nome; atual: raiz.t[cor.modelData.id] ?? ""; onEscolhida: valor => raiz.mudar(cor.modelData.id, valor) }
            }
        }
        Texto { visible: text; width: parent.width; wrapMode: Text.Wrap; tema: raiz.tema; fraco: true; text: raiz.t.aviso ?? "" }
        Titulo { text: qsTr("Letras e forma"); topPadding: 8 }
        LinhaEscolha { tema: raiz.tema; objectName: "fonteTitulo"; nome: qsTr("Títulos"); opcoes: raiz.editor.opcoes.fontes; atual: raiz.t.fonte_titulo; onEscolhida: valor => raiz.mudar("fonte_titulo", valor) }
        LinhaEscolha { tema: raiz.tema; nome: qsTr("Textos"); opcoes: raiz.editor.opcoes.fontes; atual: raiz.t.fonte_texto; onEscolhida: valor => raiz.mudar("fonte_texto", valor) }
        LinhaEscolha { tema: raiz.tema; nome: qsTr("Cantos"); opcoes: [...new Set([0, 4, 8, 12, 16, 24, 32, raiz.t.raio ?? 0])].sort((a, b) => a - b).map(n => ({id: n, nome: n ? qsTr("%1 px").arg(n) : qsTr("Retos")})); atual: raiz.t.raio; onEscolhida: valor => raiz.mudar("raio", valor) }
        LinhaEscolha { tema: raiz.tema; nome: qsTr("Espaço"); opcoes: raiz.editor.opcoes.espacos; atual: raiz.t.espaco; onEscolhida: valor => raiz.mudar("espaco", valor) }
        LinhaEscolha { tema: raiz.tema; nome: qsTr("Movimento"); opcoes: raiz.editor.opcoes.movimentos; atual: raiz.t.movimento; onEscolhida: valor => raiz.mudar("movimento", valor) }
        Botao { tema: raiz.tema; tipo: "texto"; leftPadding: 0; texto: qsTr("Trocar o desenho decorativo"); onAcionado: raiz.mudar("desenho", ((raiz.t.desenho ?? 0) + 7919) % 1000000) }
        Titulo { text: qsTr("Imagens por IA"); topPadding: 8 }
        LinhaEscolha { tema: raiz.tema; objectName: "provedor"; nome: qsTr("Quem gera"); opcoes: raiz.editor.provedores; atual: raiz.d.provedor; onEscolhida: valor => raiz.editor.trocarProvedor(valor) }
        Texto { width: parent.width; wrapMode: Text.Wrap; tema: raiz.tema; fraco: true; text: raiz.editor.cotaImagens }
        Botao { tema: raiz.tema; enabled: !raiz.editor.ocupado && raiz.editor.faltamImagens > 0; texto: raiz.editor.faltamImagens ? qsTr("Gerar todas que faltam (%1)").arg(raiz.editor.faltamImagens) : qsTr("Não falta imagem"); onAcionado: raiz.editor.gerarImagens("", "") }
        Titulo { text: qsTr("Fotos da empresa"); topPadding: 8 }
        Texto { width: parent.width; wrapMode: Text.Wrap; tema: raiz.tema; fraco: true; text: qsTr("Escolha várias de uma vez. A primeira vai para a capa, a segunda para o Sobre e as outras para a Galeria.") }
        Botao { objectName: "fotoGoogle"; visible: raiz.editor.temFotoGoogle; tema: raiz.tema; enabled: !raiz.editor.ocupado; texto: qsTr("Usar a foto do Google"); onAcionado: raiz.editor.buscarFoto() }
        Botao { objectName: "variasFotos"; tema: raiz.tema; enabled: !raiz.editor.ocupado; texto: qsTr("Escolher as fotos"); onAcionado: variasFotos.open() }
        Titulo { text: qsTr("Textos por IA"); topPadding: 8 }
        Botao { tema: raiz.tema; enabled: !raiz.editor.ocupado; texto: qsTr("Escrever de novo os textos"); onAcionado: raiz.editor.escreverTextos() }
        Titulo { text: qsTr("Usar de novo"); topPadding: 8 }
        CampoNome { id: modelo; objectName: "nomeDoModelo"; width: parent.width; tema: raiz.tema; rotulo: qsTr("Nome do modelo"); limite: 60; dica: qsTr("Barbearia escura"); onEnviado: if (raiz.editor.salvarModelo(texto)) texto = "" }
        Botao { tema: raiz.tema; texto: qsTr("Salvar como modelo meu"); onAcionado: modelo.enviado() }
    }
    // ---- dados
    Column {
        visible: !raiz.visual; width: parent.width; spacing: 12
        Titulo { text: qsTr("Contato") }
        Dado { chave: "whatsapp"; rotulo: qsTr("WhatsApp com DDD") }
        Dado { chave: "telefone"; rotulo: qsTr("Telefone fixo com DDD") }
        Dado { chave: "endereco"; rotulo: qsTr("Endereço"); limite: 200 }
        Dado { chave: "cidade"; rotulo: qsTr("Cidade") }
        Dado { chave: "instagram"; rotulo: qsTr("Instagram, só o nome do perfil"); limite: 31 }
        Column {
            width: parent.width; spacing: 4
            Texto { tema: raiz.tema; fraco: true; text: qsTr("Horários, um por linha") }
            CampoLongo { id: horarios; objectName: "horarios"; width: parent.width; tema: raiz.tema; nome: qsTr("Horários, um por linha"); placeholderText: qsTr("Segunda a sexta: 8h às 18h"); text: raiz.d.horarios ?? ""; onEditingFinished: { if (text !== raiz.d.horarios) raiz.editor.horarios(text); text = Qt.binding(() => raiz.d.horarios ?? "") } }
        }
        Titulo { text: qsTr("No Google"); topPadding: 8 }
        Dado { grupo: "seo"; chave: "seo_titulo"; rotulo: qsTr("Título da página"); limite: 120 }
        Dado { grupo: "seo"; chave: "seo_descricao"; rotulo: qsTr("Descrição"); limite: 300 }
        Titulo { text: qsTr("Extras"); topPadding: 8 }
        Texto { width: parent.width; wrapMode: Text.Wrap; tema: raiz.tema; fraco: true; text: qsTr("Pixel e Analytics só entram no site entregue, com o aviso de aceite.") }
        Dado { grupo: "extra"; chave: "pixel"; rotulo: qsTr("Pixel da Meta"); limite: 20 }
        Dado { grupo: "extra"; chave: "ga4"; rotulo: qsTr("Google Analytics"); limite: 16; dica: "G-XXXXXXX" }
        Row {
            CaixaMarca { width: 40; height: 32; indicator.x: 0; tema: raiz.tema; checked: !!raiz.d.assinatura; Accessible.name: qsTr("Mostrar minha assinatura no rodapé"); onToggled: { raiz.editor.fazer({op: "extra", campo: "assinatura", valor: checked}); checked = Qt.binding(() => !!raiz.d.assinatura) } }
            Texto { height: 32; verticalAlignment: Text.AlignVCenter; tema: raiz.tema; text: qsTr("Mostrar minha assinatura no rodapé") }
        }
    }
}
