import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Dialogs

// Ficha ao lado da lista. Abas combinadas: Informacoes, Site, Venda, Agendar e, em Mais, Notas, Roteiros, Objecoes e Historico.
Rectangle {
    id: ficha
    required property var tema
    required property var empresas
    required property var envio
    required property var agenda
    required property var conversa
    required property var dinheiro
    required property var receita
    required property var dados
    signal fechar()
    signal irPara(string tela)
    signal editar()
    readonly property var e: empresas.escolhida
    readonly property var extras: [qsTr("Notas"), qsTr("Roteiros"), qsTr("Objeções"), qsTr("Histórico")]
    property string extra
    // O passo que mais ajuda agora. Vazio: chamar no WhatsApp e fazer a amostra.
    readonly property string proximo: e.etapa === "convertido" ? "cobrar" : (["abordado", "follow_up", "agendado"].includes(e.etapa) && !e.passo ? "retorno" : "")
    FileDialog { id: salvarDados; title: qsTr("Guardar os dados da empresa"); fileMode: FileDialog.SaveFile; defaultSuffix: "txt"; nameFilters: [qsTr("Texto (*.txt)"), qsTr("JSON (*.json)")]; onAccepted: ficha.dados.exportar(ficha.e.id, selectedFile) }
    width: tema.medida.ficha; color: tema.cor.painel

    component Linha: Rectangle { width: parent.width; height: 1; color: ficha.tema.cor.borda }
    component Dado: Row {
        property string rotulo
        property string valor
        spacing: 0; height: 28
        Texto { width: 104; height: parent.height; verticalAlignment: Text.AlignVCenter; tema: ficha.tema; fraco: true; text: parent.rotulo }
        Texto { width: 230; height: parent.height; verticalAlignment: Text.AlignVCenter; tema: ficha.tema; text: parent.valor }
    }
    Rectangle { width: 1; height: parent.height; color: ficha.tema.cor.borda }
    Texto { id: nome; x: 20; y: 16; width: parent.width - 100; tema: ficha.tema; text: ficha.e.nome ?? ""; forte: true; font.pixelSize: ficha.tema.medida.titulo; Accessible.role: Accessible.Heading; Accessible.name: text }
    Texto { id: sub; x: 20; anchors.top: nome.bottom; anchors.topMargin: 2; width: parent.width - passos.width - 40; tema: ficha.tema; fraco: true; text: [ficha.e.ramo, ficha.e.cidade].filter(x => x).join(qsTr(" em ")) }
    Row {
        anchors { right: parent.right; rightMargin: 12 } y: 12; spacing: 0
        Botao { tema: ficha.tema; tipo: "texto"; icone: "ajustes"; Accessible.name: qsTr("Editar a ficha"); onAcionado: ficha.editar() }
        Botao { tema: ficha.tema; tipo: "texto"; icone: "fechar"; Accessible.name: qsTr("Fechar a ficha"); onAcionado: ficha.fechar() }
    }
    Row {
        id: passos
        anchors { right: parent.right; rightMargin: 12 } y: 44; spacing: 0
        Texto { objectName: "posicao"; height: 32; verticalAlignment: Text.AlignVCenter; tema: ficha.tema; fraco: true; text: ficha.e.posicao ?? "" }
        Botao { objectName: "anterior"; rotation: 180; enabled: !!ficha.e.anterior; tema: ficha.tema; tipo: "texto"; icone: "direita"; Accessible.name: qsTr("Empresa anterior"); onAcionado: ficha.empresas.escolher(ficha.e.anterior) }
        Botao { objectName: "proxima"; enabled: !!ficha.e.proxima; tema: ficha.tema; tipo: "texto"; icone: "direita"; Accessible.name: qsTr("Próxima empresa"); onAcionado: ficha.empresas.escolher(ficha.e.proxima) }
    }
    Row {
        id: acoes
        x: 20; y: 80; spacing: 8
        Botao { objectName: "proximoPasso"; visible: ficha.proximo !== ""; width: (ficha.width - 48) / 2; tema: ficha.tema; tipo: "principal"; icone: ficha.proximo === "cobrar" ? "recibo" : "agenda"; texto: ficha.proximo === "cobrar" ? qsTr("Cobrar") : qsTr("Marcar retorno"); onAcionado: ficha.proximo === "cobrar" ? ficha.dinheiro.nova(ficha.e.id, "") : ficha.agenda.novo(ficha.e.id) }
        Botao { width: (ficha.width - 48) / 2; tema: ficha.tema; tipo: ficha.proximo ? "secundario" : "principal"; icone: "conversa"; objectName: "abrirWhatsapp"; enabled: !!ficha.e.telefone && ficha.e.etapa !== "nao_contatar"; texto: qsTr("Abrir WhatsApp"); onAcionado: ficha.empresas.abrirWhatsapp() }
        Botao { visible: ficha.proximo === ""; width: (ficha.width - 48) / 2; tema: ficha.tema; icone: ficha.e.noFunil ? "janela" : "mais"; enabled: ficha.e.etapa !== "nao_contatar"; objectName: "criarAmostra"; texto: ficha.e.noFunil ? (ficha.e.temAmostra ? qsTr("Abrir amostra") : qsTr("Criar amostra")) : qsTr("Guardar no funil"); onAcionado: ficha.e.noFunil ? ficha.empresas.amostra(ficha.e.id) : ficha.empresas.guardar(ficha.e.id) }
    }
    Abas { id: abas; x: 20; y: 122; tema: ficha.tema; nomes: [qsTr("Informações"), qsTr("Site"), qsTr("Venda"), qsTr("Agendar"), ficha.extra || qsTr("Mais")]; onAtualChanged: if (atual === 4) mais.open() }
    Icone { anchors { left: abas.right; leftMargin: 4; verticalCenter: abas.verticalCenter } tamanho: 13; nome: "baixo"; cor: ficha.tema.cor.texto2 }
    Popup {
        id: mais
        x: ficha.width - width - 16; y: 158; width: 170; padding: 4; focus: true
        onClosed: if (!ficha.extra) abas.atual = 0
        background: Rectangle { radius: ficha.tema.medida.raio; color: ficha.tema.cor.painel; border.color: ficha.tema.cor.borda }
        contentItem: Column {
            Repeater {
                model: ficha.extras
                delegate: Botao { required property string modelData; width: 162; tema: ficha.tema; tipo: "texto"; texto: modelData; onAcionado: { ficha.extra = modelData; mais.close() } }
            }
        }
    }
    Linha { y: 157 }
    Flickable {
        id: rolo
        anchors { left: parent.left; right: parent.right; top: parent.top; topMargin: 158; bottom: parent.bottom }
        clip: true; contentHeight: Array.from(contentItem.children).reduce((fim, i) => i.visible ? Math.max(fim, i.y + i.height) : fim, 0) + 24; boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { }
        Connections { target: abas; function onAtualChanged() { rolo.contentY = 0 } }
        Column {
            id: corpo
            visible: abas.atual === 0
            x: 20; width: parent.width - 40; topPadding: 14; spacing: 14
            Column {
                spacing: 0
                Row {
                    height: 32
                    Texto { width: 104; height: 32; verticalAlignment: Text.AlignVCenter; tema: ficha.tema; fraco: true; text: qsTr("Etapa") }
                    Escolha { width: corpo.width - 104; tema: ficha.tema; etapas: true; model: ficha.empresas.etapas; Accessible.name: qsTr("Etapa"); currentIndex: ficha.empresas.etapas.findIndex(x => x.id === ficha.e.etapa); objectName: "ficha-etapa"; onActivated: { ficha.empresas.mudarEtapa(ficha.e.id, currentValue); currentIndex = Qt.binding(() => ficha.empresas.etapas.findIndex(x => x.id === ficha.e.etapa)) } }
                }
                Dado { rotulo: qsTr("Próximo passo"); valor: ficha.e.passo || qsTr("Nenhum") }
                Dado { visible: !!ficha.e.motivo; rotulo: qsTr("Motivo"); valor: ficha.e.motivo ?? "" }
                Botao { objectName: "respondeu"; visible: !!ficha.e.abordada && !ficha.e.respondeu && ["abordado", "follow_up"].includes(ficha.e.etapa); tema: ficha.tema; icone: "certo"; texto: qsTr("A pessoa respondeu"); onAcionado: ficha.empresas.respondeu() }
                Dado { visible: !!ficha.e.respondeu; rotulo: qsTr("Resposta"); valor: qsTr("Já respondeu") }
                Dado { rotulo: qsTr("Valor"); valor: ficha.e.valor || (ficha.e.proposta ? qsTr("Proposta de %1").arg(ficha.e.proposta) : qsTr("Sem proposta")) }
            }
            Linha { }
            Column {
                width: parent.width; spacing: 8
                Item {
                    width: parent.width; height: 18
                    Texto { tema: ficha.tema; forte: true; text: qsTr("Por que a nota é %1").arg(ficha.e.nota ?? 0) }
                    Texto { anchors.right: parent.right; tema: ficha.tema; fraco: true; text: qsTr("de 100") }
                }
                Repeater {
                    model: ficha.e.porque ?? []
                    delegate: Item {
                        id: motivo
                        required property var modelData
                        width: corpo.width; height: 20
                        Icone { nome: motivo.modelData.icone; cor: ficha.tema.cor.texto2; anchors.verticalCenter: parent.verticalCenter }
                        Texto { x: 24; tema: ficha.tema; text: motivo.modelData.texto; anchors.verticalCenter: parent.verticalCenter }
                        Texto { anchors { right: parent.right; verticalCenter: parent.verticalCenter } tema: ficha.tema; fraco: true; text: "+" + motivo.modelData.pontos }
                    }
                }
            }
            Linha { }
            Column {
                Texto { tema: ficha.tema; forte: true; text: qsTr("Contato"); bottomPadding: 6 }
                Dado { rotulo: qsTr("Telefone"); valor: ficha.e.telefone ?? "" }
                Dado { rotulo: qsTr("Endereço"); valor: ficha.e.endereco ?? "" }
                Dado { rotulo: qsTr("Ramo"); valor: ficha.e.ramo ?? "" }
                Dado { visible: !!valor; rotulo: qsTr("CNPJ"); valor: ficha.e.cnpj ?? "" }
                Texto { objectName: "origens"; visible: !!text; width: parent.width; topPadding: 6; wrapMode: Text.Wrap; tema: ficha.tema; fraco: true; text: ficha.e.origens ?? "" }
                Row {
                    spacing: 8; topPadding: 6
                    Botao { visible: !!ficha.e.site; tema: ficha.tema; texto: qsTr("Abrir o site"); onAcionado: ficha.empresas.abrirFora("site") }
                    Botao { objectName: "conferirGoogle"; visible: !!ficha.e.semResposta; enabled: !ficha.receita.procurando; tema: ficha.tema; texto: qsTr("Conferir no Google (%1)").arg(ficha.receita.custo); onAcionado: ficha.receita.conferirGoogle(ficha.e.id) }
                    Botao { visible: !!ficha.e.temMapa; tema: ficha.tema; texto: qsTr("Ver no mapa"); onAcionado: ficha.empresas.abrirFora("mapa") }
                }
            }
            Linha { }
            Column {
                width: parent.width; spacing: 4
                Texto { tema: ficha.tema; forte: true; text: qsTr("Dono") }
                Row {
                    visible: !!ficha.e.dono; width: parent.width; spacing: 8
                    Texto { objectName: "dono"; width: Math.min(implicitWidth, parent.width - (selo.visible ? selo.width + 8 : 0)); tema: ficha.tema; text: ficha.e.dono ?? ""; wrapMode: Text.Wrap }
                    Texto { id: selo; objectName: "seloDono"; tema: ficha.tema; fraco: true; forte: true; text: ({confirmado: qsTr("confirmado"), provavel: qsTr("provável"), informado: qsTr("você digitou")})[ficha.e.donoCerteza] ?? "" }
                }
                Texto { visible: !!text; width: parent.width; wrapMode: Text.Wrap; tema: ficha.tema; fraco: true; text: ficha.e.donoFonte ?? "" }
                Texto { visible: !ficha.e.dono; width: parent.width; wrapMode: Text.Wrap; tema: ficha.tema; fraco: true; text: qsTr("Compara telefone, endereço e nome com a base da Receita.") }
                Row {
                    spacing: 8; topPadding: 2
                    Botao { objectName: "procurarDono"; visible: ficha.e.donoCerteza !== "informado"; enabled: !ficha.receita.procurando; tema: ficha.tema; texto: ficha.receita.procurando ? qsTr("Procurando") : ficha.e.dono ? qsTr("Procurar de novo") : qsTr("Descobrir o dono"); onAcionado: ficha.receita.procurarDono(ficha.e.id) }
                    Botao { objectName: "digitarDono"; tema: ficha.tema; tipo: "texto"; texto: ficha.e.dono ? qsTr("Mudar o nome") : qsTr("Digitar"); onAcionado: ficha.receita.escolherDono(ficha.e.id, [], "") }
                }
            }
            Linha { }
            Column {
                Texto { tema: ficha.tema; forte: true; text: qsTr("Últimos registros"); bottomPadding: 6 }
                Repeater {
                    model: (ficha.e.registros ?? []).slice(0, 4)
                    delegate: Row {
                        id: registro
                        required property var modelData
                        height: 26
                        Texto { width: 72; tema: ficha.tema; fraco: true; text: registro.modelData.dia }
                        Texto { tema: ficha.tema; text: registro.modelData.texto }
                    }
                }
            }
            Linha { }
            Column {
                width: parent.width; spacing: 8
                Texto { tema: ficha.tema; forte: true; text: qsTr("Nota rápida") }
                Campo { objectName: "notaRapida"; width: parent.width; tema: ficha.tema; icone: "arquivo"; maximumLength: 4000; placeholderText: qsTr("Escreva e aperte Enter"); nome: qsTr("Nota rápida"); onAccepted: if (ficha.empresas.criarNota(text)) text = "" }
            }
            Linha { }
            Row {
                spacing: 8
                Botao { objectName: "exportarDados"; tema: ficha.tema; icone: "arquivo"; texto: qsTr("Exportar os dados"); onAcionado: salvarDados.open() }
                Botao { objectName: "excluirEmpresa"; tema: ficha.tema; tipo: "texto"; texto: qsTr("Excluir"); onAcionado: ficha.dados.excluir(ficha.e.id) }
            }
        }
        // ---- Site
        Column {
            visible: abas.atual === 1
            x: 20; width: parent.width - 40; topPadding: 14; spacing: 12
            onVisibleChanged: if (visible) parent.parent.contentY = 0
            Dado { rotulo: qsTr("Situação"); valor: ficha.e.situacao ?? "" }
            Botao { visible: ficha.proximo !== ""; tema: ficha.tema; icone: "janela"; objectName: "amostraNoSite"; texto: ficha.e.temAmostra ? qsTr("Abrir amostra") : qsTr("Criar amostra"); onAcionado: ficha.empresas.amostra(ficha.e.id) }
            Repeater { model: ficha.e.analise ?? []; delegate: Dado { required property var modelData; rotulo: modelData.nome; valor: modelData.valor } }
            Texto { visible: !!ficha.e.motivoAnalise; width: parent.width; wrapMode: Text.Wrap; tema: ficha.tema; fraco: true; text: ficha.e.analisadoEm ? qsTr("Conferido %1: %2.").arg(ficha.e.analisadoEm).arg(ficha.e.motivoAnalise) : "" }
            Texto { width: parent.width; wrapMode: Text.Wrap; tema: ficha.tema; text: ficha.e.dica ?? "" }
            Botao { objectName: "conferirSite"; visible: !!ficha.e.site; enabled: !ficha.empresas.conferindo; tema: ficha.tema; texto: ficha.empresas.conferindo ? qsTr("Conferindo") : qsTr("Conferir o site de novo"); onAcionado: ficha.empresas.conferirSite() }
        }
        // ---- Venda
        Column {
            id: venda
            readonly property var lista: visible && ficha.e.id ? (ficha.e.proposta, ficha.envio.propostas(ficha.e.id)) : []
            visible: abas.atual === 2
            x: 20; width: parent.width - 40; topPadding: 14; spacing: 12
            Botao { objectName: "novaProposta"; enabled: ficha.e.etapa !== "nao_contatar"; tema: ficha.tema; icone: "mais"; texto: qsTr("Fazer uma proposta"); onAcionado: ficha.envio.novaProposta(ficha.e.id) }
            Texto { visible: !venda.lista.length; tema: ficha.tema; fraco: true; text: qsTr("Nenhuma proposta ainda.") }
            Repeater {
                model: venda.lista
                delegate: Item {
                    id: feita
                    required property var modelData
                    width: venda.width; height: 44
                    Texto { y: 4; tema: ficha.tema; forte: true; text: feita.modelData.total }
                    Texto { y: 22; tema: ficha.tema; fraco: true; text: qsTr("Feita %1. %2.").arg(feita.modelData.dia).arg(feita.modelData.validade) }
                    Botao { objectName: "proposta-" + feita.modelData.id; anchors { right: parent.right; verticalCenter: parent.verticalCenter } tema: ficha.tema; texto: qsTr("Enviar"); Accessible.name: qsTr("Enviar a proposta de %1").arg(feita.modelData.total); onAcionado: ficha.envio.verProposta(feita.modelData.id) }
                }
            }
        }
        // ---- Venda: cobrancas, logo abaixo das propostas
        Column {
            visible: abas.atual === 2
            x: 20; y: venda.y + venda.height; width: parent.width - 40; topPadding: 20; spacing: 8
            Texto { tema: ficha.tema; forte: true; text: qsTr("Cobranças"); Accessible.role: Accessible.Heading; Accessible.name: text }
            Botao { objectName: "cobrarEmpresa"; tema: ficha.tema; icone: "mais"; texto: qsTr("Criar cobrança"); onAcionado: ficha.dinheiro.nova(ficha.e.id, "") }
            Repeater {
                model: abas.atual === 2 && ficha.e.id ? (ficha.dinheiro.linhas, ficha.dinheiro.daEmpresa(ficha.e.id)) : []
                delegate: LinhaLista { required property var modelData; tema: ficha.tema; um: modelData.valor; dois: modelData.detalhe; tres: modelData.quando; alerta: modelData.alerta; onClicked: ficha.dinheiro.abrir(modelData.id) }
            }
        }
        // ---- Agendar
        Column {
            visible: abas.atual === 3
            x: 20; width: parent.width - 40; topPadding: 14; spacing: 12
            Botao { objectName: "marcarReuniao"; enabled: ficha.e.etapa !== "nao_contatar"; tema: ficha.tema; icone: "agenda"; texto: qsTr("Marcar reunião ou ligação"); onAcionado: ficha.empresas.perguntar("agendado", ficha.e.id) }
            Botao { objectName: "outroCompromisso"; enabled: ficha.e.etapa !== "nao_contatar"; tema: ficha.tema; tipo: "texto"; texto: qsTr("Outro compromisso, sem mudar a etapa"); onAcionado: ficha.agenda.novo(ficha.e.id) }
            Texto { visible: !marcados.count; tema: ficha.tema; fraco: true; text: qsTr("Nada marcado.") }
            Repeater {
                id: marcados
                model: abas.atual === 3 && ficha.e.id ? (ficha.agenda.grupos, ficha.agenda.daEmpresa(ficha.e.id)) : []
                delegate: LinhaCompromisso { required property var modelData; c: modelData; naFicha: true; tema: ficha.tema; agenda: ficha.agenda }
            }
        }
        // ---- Notas
        Column {
            visible: abas.atual === 4 && ficha.extra === qsTr("Notas")
            x: 20; width: parent.width - 40; topPadding: 14; spacing: 14
            Campo { width: parent.width; tema: ficha.tema; icone: "arquivo"; maximumLength: 4000; placeholderText: qsTr("Escreva e aperte Enter"); nome: qsTr("Nova nota"); onAccepted: if (ficha.empresas.criarNota(text)) text = "" }
            Texto { visible: !(ficha.e.notas ?? []).length; tema: ficha.tema; fraco: true; text: qsTr("Nenhuma nota ainda.") }
            Repeater {
                model: ficha.e.notas ?? []
                delegate: Column {
                    id: nota
                    required property var modelData
                    property bool mexendo: false
                    width: parent.width; spacing: 4
                    Texto { tema: ficha.tema; fraco: true; text: nota.modelData.dia + (nota.modelData.editada ? qsTr(", editada") : "") }
                    Texto { visible: !nota.mexendo; width: parent.width; wrapMode: Text.Wrap; tema: ficha.tema; text: nota.modelData.texto }
                    Campo { id: edicao; visible: nota.mexendo; width: parent.width; tema: ficha.tema; maximumLength: 4000; nome: qsTr("Editar a nota"); onAccepted: if (ficha.empresas.editarNota(nota.modelData.id, text)) nota.mexendo = false; Keys.onEscapePressed: nota.mexendo = false }
                    Row {
                        Botao { tema: ficha.tema; tipo: "texto"; texto: nota.mexendo ? qsTr("Guardar") : qsTr("Editar"); onAcionado: { if (nota.mexendo) edicao.accepted(); else { edicao.text = nota.modelData.texto; nota.mexendo = true; edicao.forceActiveFocus() } } }
                        Botao { tema: ficha.tema; tipo: "texto"; texto: qsTr("Apagar"); onAcionado: ficha.empresas.apagarNota(nota.modelData.id) }
                    }
                }
            }
        }
        // ---- Historico
        Column {
            visible: abas.atual === 4 && ficha.extra === qsTr("Histórico")
            x: 20; width: parent.width - 40; topPadding: 14; spacing: 4
            Repeater {
                model: ficha.e.registros ?? []
                delegate: Row {
                    id: passado
                    required property var modelData
                    height: 26
                    Texto { width: 72; tema: ficha.tema; fraco: true; text: passado.modelData.dia }
                    Texto { width: ficha.width - 112; tema: ficha.tema; text: passado.modelData.texto }
                }
            }
        }
        // ---- Roteiros e objecoes, com os dados da empresa
        Loader { x: 20; y: 14; width: parent.width - 40; active: abas.atual === 4 && ficha.extra === qsTr("Roteiros"); sourceComponent: Roteiro { tema: ficha.tema; conversa: ficha.conversa; envio: ficha.envio; empresa: ficha.e.id ?? 0 } }
        Loader { x: 20; y: 14; width: parent.width - 40; active: abas.atual === 4 && ficha.extra === qsTr("Objeções"); sourceComponent: Objecoes { tema: ficha.tema; conversa: ficha.conversa; empresa: ficha.e.id ?? 0 } }
    }
}
