import QtQuick
import QtQuick.Dialogs
import "../componentes"

// Quatro abas. Tema e movimento falam direto com `tema`; o resto passa por `ponte.ajustes`.
Item {
    id: tela
    required property var tema
    required property var ponte
    readonly property var dados: ponte.ajustes
    readonly property var guarda: ponte.dados
    readonly property var lixeira: guarda.modeloLixeira
    readonly property var bloqueadas: dados.modeloBloqueadas
    readonly property string titulo: qsTr("Ajustes")
    signal irPara(string tela)

    component CampoAjuste: Campo {
        required property string chave
        objectName: "campo-" + chave
        anchors.fill: parent
        tema: tela.tema
        text: tela.dados.valores[chave]
        // Digitar solta a ligacao com o valor guardado; ao sair do campo ela volta, certa ou recusada.
        onEditingFinished: { tela.dados.ajustar(chave, text); text = Qt.binding(() => tela.dados.valores[chave]) }
    }
    component Opcoes: Escolha {
        property var atual
        signal escolhida(var valor)
        anchors.fill: parent
        tema: tela.tema
        currentIndex: model.findIndex(o => o.id === atual)
        onActivated: indice => { escolhida(model[indice].id); currentIndex = Qt.binding(() => model.findIndex(o => o.id === atual)) }
    }
    component Titulo: Texto { tema: tela.tema; forte: true; font.pixelSize: tela.tema.medida.titulo; Accessible.role: Accessible.Heading; Accessible.name: text }

    FolderDialog { id: pastaCopia; title: qsTr("Pasta da cópia"); onAccepted: tela.guarda.escolherPasta(selectedFolder) }
    FileDialog { id: zip; title: qsTr("Cópia do Radar"); nameFilters: [qsTr("Cópia (*.zip)")]; onAccepted: tela.guarda.voltarCopia(selectedFile) }
    FileDialog { id: antigo; title: qsTr("Banco do Radar antigo"); nameFilters: [qsTr("Banco (*.db)")]; onAccepted: tela.dados.importarAntigo(selectedFile) }

    Cabecalho {
        id: topo
        width: parent.width; tema: tela.tema; titulo: tela.titulo
        filtros: Abas { id: abas; objectName: "abasAjustes"; tema: tela.tema; nomes: [qsTr("Chaves"), qsTr("Limites e serviços"), qsTr("Dados"), qsTr("Aparência"), qsTr("Sobre")] }
    }
    Item {
        anchors { left: parent.left; right: parent.right; top: topo.bottom; bottom: parent.bottom }

        Rolagem {
            anchors.fill: parent; visible: abas.atual === 0; tema: tela.tema
            Texto { width: parent.width; tema: tela.tema; fraco: true; wrapMode: Text.Wrap; text: qsTr("As chaves ficam cifradas neste computador, só para o seu usuário do Windows. Depois de guardadas, nem esta tela mostra o valor.") }
            Texto { visible: text; width: parent.width; tema: tela.tema; color: tela.tema.cor.perigo; wrapMode: Text.Wrap; text: tela.dados.problema }
            Repeater {
                model: tela.dados.servicos.length
                delegate: CartaoChave { visible: servico.id !== "google"; required property int index; tema: tela.tema; ponte: tela.dados; servico: tela.dados.servicos[index] }
            }
            CartaoGoogle { tema: tela.tema; agenda: tela.ponte.agenda }
        }
        Rolagem {
            anchors.fill: parent; visible: abas.atual === 1; tema: tela.tema
            Titulo { text: qsTr("Você") }
            LinhaAjuste { tema: tela.tema; nome: qsTr("Seu nome"); ajuda: qsTr("Aparece na assinatura dos sites e nas mensagens."); CampoAjuste { chave: "meu_nome"; nome: qsTr("Seu nome"); maximumLength: 60 } }
            LinhaAjuste { tema: tela.tema; nome: qsTr("Sua cidade"); ajuda: qsTr("Aparece na mensagem da amostra."); CampoAjuste { chave: "minha_cidade"; nome: qsTr("Sua cidade"); maximumLength: 60 } }
            LinhaAjuste { tema: tela.tema; nome: qsTr("Seu contato"); ajuda: qsTr("Telefone ou e-mail. Aparece no fim da proposta."); CampoAjuste { chave: "meu_contato"; nome: qsTr("Seu contato"); maximumLength: 80 } }
            Titulo { text: qsTr("Limite de gasto") }
            LinhaAjuste { tema: tela.tema; nome: qsTr("Teto por mês, em dólar"); ajuda: qsTr("Com 0,00, o app não usa nada pago."); larguraControle: 140; CampoAjuste { chave: "teto"; nome: qsTr("Teto de gasto por mês, em dólar"); inputMethodHints: Qt.ImhFormattedNumbersOnly } }
            Titulo { text: qsTr("Modelos de IA") }
            LinhaAjuste { tema: tela.tema; nome: qsTr("Gemini, texto"); CampoAjuste { chave: "gemini_texto"; nome: qsTr("Modelo do Gemini para texto") } }
            LinhaAjuste { tema: tela.tema; nome: qsTr("Gemini, imagem"); ajuda: qsTr("Este é pago. Só é usado se couber no teto."); CampoAjuste { chave: "gemini_imagem"; nome: qsTr("Modelo do Gemini para imagem") } }
            LinhaAjuste { tema: tela.tema; nome: qsTr("Cloudflare, imagem"); CampoAjuste { chave: "cloudflare_imagem"; nome: qsTr("Modelo da Cloudflare para imagem") } }
            Titulo { text: qsTr("Endereços") }
            LinhaAjuste { tema: tela.tema; nome: qsTr("Página da amostra"); ajuda: qsTr("O endereço do seu Worker, que termina em .workers.dev."); CampoAjuste { chave: "meu_worker"; nome: qsTr("Endereço da página da amostra"); placeholderText: "nome.conta.workers.dev" } }
            LinhaAjuste { tema: tela.tema; nome: qsTr("Dados da Receita"); ajuda: qsTr("Só mude se a Receita trocar o endereço."); CampoAjuste { chave: "receita_endereco"; nome: qsTr("Endereço dos dados da Receita") } }
        }
        Rolagem {
            anchors.fill: parent; visible: abas.atual === 2; tema: tela.tema
            Titulo { text: qsTr("Cópia de segurança") }
            Texto { width: parent.width; tema: tela.tema; fraco: true; wrapMode: Text.Wrap; text: qsTr("Uma por dia, na primeira vez que o app abre. Guardo as 14 últimas. A cópia tem dados de empresas: deixe num lugar só seu. As chaves dos serviços não vão na cópia.") }
            Texto { objectName: "avisoCopia"; visible: text; width: parent.width; tema: tela.tema; color: tela.tema.cor.perigo; wrapMode: Text.Wrap; text: tela.guarda.copia.aviso }
            LinhaAjuste {
                tema: tela.tema; nome: qsTr("Pasta da cópia"); ajuda: tela.guarda.copia.pasta ? tela.guarda.copia.pasta + "\n" + (tela.guarda.andamento || tela.guarda.copia.ultima) : qsTr("Nenhuma pasta escolhida."); larguraControle: botoesCopia.implicitWidth
                Row {
                    id: botoesCopia
                    spacing: 8
                    Botao { objectName: "copiarAgora"; visible: !!tela.guarda.copia.pasta; enabled: !tela.guarda.ocupado; tema: tela.tema; texto: qsTr("Copiar agora"); onAcionado: tela.guarda.copiar() }
                    Botao { objectName: "escolherPasta"; enabled: !tela.guarda.ocupado; tema: tela.tema; texto: tela.guarda.copia.pasta ? qsTr("Trocar") : qsTr("Escolher pasta"); Accessible.name: qsTr("Escolher a pasta da cópia"); onAcionado: pastaCopia.open() }
                }
            }
            Row {
                visible: !!tela.guarda.copiaParada || tela.guarda.podeParar; spacing: 12
                Texto { visible: !!text; height: 32; verticalAlignment: Text.AlignVCenter; tema: tela.tema; text: tela.guarda.copiaParada }
                Botao { objectName: "continuarCopia"; visible: !!tela.guarda.copiaParada; tema: tela.tema; texto: qsTr("Continuar"); Accessible.name: qsTr("Continuar a cópia"); onAcionado: tela.guarda.copiar() }
                Botao { objectName: "pararCopia"; visible: tela.guarda.podeParar; tema: tela.tema; texto: qsTr("Parar"); Accessible.name: qsTr("Parar a cópia"); onAcionado: tela.guarda.parar() }
            }
            LinhaAjuste {
                tema: tela.tema; nome: qsTr("Voltar uma cópia"); larguraControle: botaoVolta.implicitWidth
                ajuda: tela.guarda.copia.volta ? qsTr("Cópia conferida. Feche e abra o app para trocar. O que existe agora fica guardado na pasta dos dados.") : qsTr("Confiro o arquivo antes. A troca acontece quando você fechar e abrir o app. Quem pediu para não ser contatado continua bloqueado; empresa apagada depois dessa cópia volta.")
                Botao { id: botaoVolta; objectName: "voltarCopia"; enabled: !tela.guarda.ocupado; tema: tela.tema; texto: tela.guarda.copia.volta ? qsTr("Desistir") : qsTr("Escolher cópia"); onAcionado: tela.guarda.copia.volta ? tela.guarda.desistirDaVolta() : zip.open() }
            }
            Titulo { text: qsTr("Lixeira") }
            Texto { width: parent.width; tema: tela.tema; fraco: true; wrapMode: Text.Wrap; text: tela.lixeira.quantas ? qsTr("Somem de vez depois de 30 dias. As 14 cópias mais novas ainda guardam os dados, até serem trocadas.") : qsTr("A lixeira está vazia.") }
            ListaFoco {
                objectName: "lixeira"
                width: parent.width; height: Math.min(contentHeight, 400); visible: count > 0; spacing: 20
                model: tela.lixeira
                delegate: LinhaAjuste {
                    id: jogada
                    width: ListView.view.width
                    required property var modelData
                    tema: tela.tema; nome: modelData.nome; ajuda: !modelData.faltam && modelData.google ? qsTr("%1. Ainda não apaguei: há compromisso dela na sua Agenda Google. Entre de novo na conta ou apague aqui.").arg(modelData.cidade) : modelData.faltam ? qsTr("%1. Faltam %2 dias.").arg(modelData.cidade).arg(modelData.faltam) : qsTr("%1. Some assim que houver internet.").arg(modelData.cidade); larguraControle: opcoesLixo.implicitWidth
                    Row {
                        id: opcoesLixo
                        spacing: 8
                        Botao { objectName: "recuperar-" + jogada.modelData.id; enabled: !tela.guarda.ocupado; tema: tela.tema; texto: qsTr("Voltar"); Accessible.name: qsTr("Voltar %1 para a lista").arg(jogada.modelData.nome); onAcionado: tela.guarda.voltar(jogada.modelData.id) }
                        Botao { objectName: "apagar-" + jogada.modelData.id; enabled: !tela.guarda.ocupado; tema: tela.tema; tipo: "texto"; texto: qsTr("Apagar de vez"); Accessible.name: qsTr("Apagar %1 de vez").arg(jogada.modelData.nome); onAcionado: tela.guarda.apagar([jogada.modelData.id]) }
                    }
                }
            }
            Titulo { text: qsTr("Base da Receita") }
            LinhaAjuste { tema: tela.tema; nome: qsTr("Conferir toda semana"); ajuda: qsTr("Só vê se saiu um mês novo e avisa em Negócios recentes. Nada é baixado sem o seu ok."); larguraControle: 200; Opcoes { objectName: "escolha-semanal"; Accessible.name: qsTr("Conferir toda semana: %1").arg(displayText); model: [{id: false, nome: qsTr("Desligado")}, {id: true, nome: qsTr("Ligado")}]; atual: tela.dados.valores.receita_semanal; onEscolhida: valor => tela.dados.ajustar("receita_semanal", valor) } }
            LinhaAjuste { tema: tela.tema; nome: qsTr("Apagar a base"); ajuda: tela.ponte.receita.base.ate ? qsTr("%1. As empresas guardadas ficam.").arg(tela.ponte.receita.base.ate) : qsTr("Você ainda não baixou a base."); larguraControle: apagarBase.implicitWidth; Botao { id: apagarBase; objectName: "apagarBase"; enabled: !!tela.ponte.receita.base.ate || !!tela.ponte.receita.parada; tema: tela.tema; texto: qsTr("Apagar"); Accessible.name: qsTr("Apagar a base da Receita"); onAcionado: tela.ponte.receita.apagar() } }
            Titulo { text: qsTr("Radar antigo") }
            LinhaAjuste { tema: tela.tema; nome: qsTr("Trazer quem você já abordou"); ajuda: qsTr("Escolha o banco do Radar antigo. Só leio telefone, etapa e data; nome nenhum vem, e o arquivo não muda."); larguraControle: escolher.implicitWidth; Botao { id: escolher; objectName: "importarAntigo"; tema: tela.tema; texto: qsTr("Escolher o arquivo"); onAcionado: antigo.open() } }
            Titulo { text: qsTr("Não contatar") }
            Texto { width: parent.width; tema: tela.tema; fraco: true; wrapMode: Text.Wrap; text: tela.bloqueadas.quantas ? qsTr("Estas pediram para não ser contatadas. Só volte atrás se a pessoa mudou de ideia.") : qsTr("Ninguém pediu para não ser contatado.") }
            ListaFoco {
                objectName: "bloqueadas"
                width: parent.width; height: Math.min(contentHeight, 400); visible: count > 0; spacing: 20
                model: tela.bloqueadas
                delegate: LinhaAjuste { width: ListView.view.width; required property var modelData; tema: tela.tema; nome: modelData.nome; ajuda: modelData.cidade; larguraControle: voltar.implicitWidth; Botao { id: voltar; objectName: "voltar-" + modelData.id; tema: tela.tema; texto: qsTr("Pode contatar"); Accessible.name: texto + ": " + modelData.nome; onAcionado: tela.dados.voltarAContatar(modelData.id) } }
            }
        }
        Rolagem {
            anchors.fill: parent; visible: abas.atual === 3; tema: tela.tema
            LinhaAjuste { tema: tela.tema; nome: qsTr("Tema"); larguraControle: 200; Opcoes { objectName: "escolha-tema"; Accessible.name: qsTr("Tema: %1").arg(displayText); model: [{id: false, nome: qsTr("Claro")}, {id: true, nome: qsTr("Escuro")}]; atual: tela.tema.escuro; onEscolhida: valor => tela.tema.escuro = valor } }
            LinhaAjuste { tema: tela.tema; nome: qsTr("Movimento"); ajuda: qsTr("Animações curtas ao abrir e trocar."); larguraControle: 200; Opcoes { objectName: "escolha-movimento"; Accessible.name: qsTr("Movimento: %1").arg(displayText); model: [{id: "sistema", nome: qsTr("Seguir o Windows")}, {id: "sim", nome: qsTr("Sempre")}, {id: "nao", nome: qsTr("Nunca")}]; atual: tela.tema.movimento; onEscolhida: valor => tela.tema.movimento = valor } }
            LinhaAjuste { tema: tela.tema; nome: qsTr("Menos efeitos"); ajuda: qsTr("Para computador mais lento."); larguraControle: 200; Opcoes { objectName: "escolha-efeitos"; Accessible.name: qsTr("Menos efeitos: %1").arg(displayText); model: [{id: false, nome: qsTr("Desligado")}, {id: true, nome: qsTr("Ligado")}]; atual: tela.tema.menosEfeitos; onEscolhida: valor => tela.tema.menosEfeitos = valor } }
        }
        Rolagem {
            anchors.fill: parent; visible: abas.atual === 4; tema: tela.tema
            LinhaAjuste { tema: tela.tema; nome: qsTr("Radar do Cliente"); larguraControle: 460; Texto { anchors.verticalCenter: parent.verticalCenter; tema: tela.tema; text: qsTr("Versão %1").arg(tela.ponte.versao) } }
            LinhaAjuste { tema: tela.tema; nome: qsTr("Pasta dos dados"); larguraControle: 460; Texto { width: parent.width; anchors.verticalCenter: parent.verticalCenter; tema: tela.tema; elide: Text.ElideMiddle; text: tela.dados.pasta } }
            Titulo { text: qsTr("Licenças") }
            Texto { width: parent.width; tema: tela.tema; fraco: true; wrapMode: Text.Wrap; text: qsTr("Este programa usa o Qt pela licença LGPL. As bibliotecas do Qt ficam em arquivos separados, na pasta do programa, e você pode trocá-las por outra versão compatível.") }
            Column {
                width: parent.width; spacing: 10
                Repeater {
                    model: tela.dados.licencas
                    delegate: Row {
                        id: licenca
                        required property var modelData
                        width: parent.width; spacing: 12
                        Texto { width: 190; tema: tela.tema; text: licenca.modelData.nome }
                        Texto { width: 200; tema: tela.tema; fraco: true; text: licenca.modelData.licenca; wrapMode: Text.Wrap }
                        Texto { width: parent.width - 414; tema: tela.tema; fraco: true; text: licenca.modelData.endereco }
                    }
                }
            }
        }
    }
}
