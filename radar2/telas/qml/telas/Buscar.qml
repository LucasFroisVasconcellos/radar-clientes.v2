import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Dialogs
import "../componentes"

// Lista com a ficha ao lado. Buscar abre o painel; os filtros valem para o que ja esta guardado.
Item {
    id: raiz
    required property var tema
    required property var ponte
    readonly property string titulo: qsTr("Buscar empresas")
    readonly property var empresas: ponte.empresas
    signal irPara(string tela)
    property bool fichaAberta: true
    readonly property bool temRamo: lista.width > 636
    readonly property bool temCidade: lista.width > 752
    readonly property var larguras: ({marca: 48, ramo: temRamo ? 132 : 0, cidade: temCidade ? 116 : 0, situacao: 140, nota: 48, etapa: 126})
    readonly property int larguraNome: lista.width - larguras.marca - larguras.ramo - larguras.cidade - larguras.situacao - larguras.nota - larguras.etapa - 12

    component Celula: Texto { tema: raiz.tema; height: parent.height; verticalAlignment: Text.AlignVCenter; rightPadding: 12; visible: width > 0 }
    component Marca: CaixaMarca { tema: raiz.tema; height: parent.height }
    function posicaoDe(modelo, valor) { return Math.max(0, modelo.findIndex(x => x.id === (valor ?? modelo[0].id))) }
    component Filtro: Escolha {
        required property string campo
        tema: raiz.tema
        currentIndex: raiz.posicaoDe(model, raiz.empresas.filtro[campo])
        onActivated: indice => { raiz.empresas.filtrar(campo, model[indice].id); currentIndex = Qt.binding(() => raiz.posicaoDe(model, raiz.empresas.filtro[campo])) }
    }
    Component.onCompleted: empresas.abrirTela("Buscar")
    PainelBusca { id: painel; tema: raiz.tema; ponte: raiz.ponte.buscar; onIrPara: tela => raiz.irPara(tela) }
    FormEmpresa { id: form; tema: raiz.tema; empresas: raiz.empresas }
    FileDialog { id: salvar; title: qsTr("Guardar a lista"); fileMode: FileDialog.SaveFile; defaultSuffix: "csv"; nameFilters: [qsTr("Planilha (*.csv)")]; onAccepted: raiz.empresas.exportar(selectedFile) }
    Shortcut { sequences: [StandardKey.Find]; onActivated: procurar.forceActiveFocus() }
    Shortcut { sequence: "Ctrl+B"; onActivated: painel.open() }

    Item {
        id: centro
        height: parent.height; width: parent.width - (ficha.visible ? ficha.width : 0)
        Cabecalho {
            id: cab
            width: parent.width; tema: raiz.tema; titulo: raiz.titulo
            acima: [
                Campo { id: procurar; objectName: "procurar"; tema: raiz.tema; icone: "lupa"; width: Math.max(110, Math.min(262, (centro.width - 300) * 0.55)); placeholderText: qsTr("Nome ou ramo"); text: raiz.empresas.filtro.texto ?? ""; onTextEdited: raiz.empresas.filtrar("texto", text) },
                Campo { objectName: "lugar"; tema: raiz.tema; icone: "lugar"; width: Math.max(90, Math.min(190, (centro.width - 300) * 0.4)); placeholderText: qsTr("Cidade ou bairro"); text: raiz.empresas.filtro.lugar ?? ""; onTextEdited: raiz.empresas.filtrar("lugar", text) }
            ]
            direita: Botao { objectName: "abrirBusca"; tema: raiz.tema; texto: qsTr("Buscar"); Accessible.name: qsTr("Buscar empresas no Google"); onAcionado: painel.open() }
            filtros: [
                Filtro { campo: "situacao"; rotulo: qsTr("Site"); model: raiz.empresas.situacoes },
                Filtro { campo: "nota_minima"; rotulo: qsTr("Nota"); model: [{id: 0, nome: qsTr("todas")}, {id: 50, nome: qsTr("50 ou mais")}, {id: 75, nome: qsTr("75 ou mais")}] },
                Filtro { campo: "etapa"; rotulo: qsTr("Etapa"); model: [{id: "", nome: qsTr("todas")}, ...raiz.empresas.etapas] }
            ]
            opcoes: [
                Botao { visible: centro.width > 700; tema: raiz.tema; tipo: "texto"; icone: "arquivo"; texto: qsTr("Exportar"); enabled: raiz.empresas.total > 0; onAcionado: salvar.open() },
                Ordem { tema: raiz.tema; atual: raiz.empresas.filtro.ordem ?? ""; opcoes: [{id: "nota", nome: qsTr("Maior nota")}, {id: "nome", nome: qsTr("Nome")}, {id: "passo", nome: qsTr("Próximo passo")}, {id: "recente", nome: qsTr("Mudou por último")}]; onEscolhida: id => raiz.empresas.filtrar("ordem", id) }
            ]
        }
        Rectangle {
            id: aviso
            readonly property string parada: raiz.ponte.buscar.parada
            readonly property bool mostra: raiz.ponte.buscar.ocupado || !!parada || !!raiz.empresas.tituloBusca
            y: cab.height; width: parent.width; height: mostra ? 40 : 0; visible: mostra; color: raiz.tema.cor.superficie
            Texto { objectName: "andamento"; x: 16; height: parent.height; width: parent.width - botoesAviso.width - 40; verticalAlignment: Text.AlignVCenter; tema: raiz.tema; forte: true; text: raiz.ponte.buscar.ocupado ? raiz.ponte.buscar.progresso : aviso.parada || qsTr("Resultado: %1").arg(raiz.empresas.tituloBusca); Accessible.role: Accessible.StaticText; Accessible.name: text; onTextChanged: function() { if (raiz.ponte.buscar.ocupado) this.Accessible.announce(this.text, Accessible.Polite) } }
            Row {
                id: botoesAviso
                anchors { right: parent.right; rightMargin: 16; verticalCenter: parent.verticalCenter } spacing: 8
                Botao { objectName: "pararBusca"; visible: raiz.ponte.buscar.ocupado; tema: raiz.tema; texto: qsTr("Parar"); onAcionado: raiz.ponte.buscar.parar() }
                Botao { objectName: "continuarBusca"; visible: !raiz.ponte.buscar.ocupado && !!aviso.parada; tema: raiz.tema; texto: qsTr("Continuar"); onAcionado: raiz.ponte.buscar.continuar() }
                Botao { objectName: "verTodas"; visible: !!raiz.empresas.tituloBusca; tema: raiz.tema; tipo: "texto"; texto: qsTr("Ver as do funil"); onAcionado: raiz.empresas.verTodas() }
            }
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: raiz.tema.cor.borda }
        }
        Rectangle {
            id: faixa
            y: cab.height + aviso.height; width: parent.width; height: 32; color: raiz.tema.cor.quadro
            Row {
                height: parent.height
                Marca { objectName: "marcarTodas"; Accessible.name: qsTr("Marcar todas"); checked: raiz.empresas.marcadas > 0 && raiz.empresas.marcadas === raiz.empresas.total; onToggled: { raiz.empresas.marcarTodas(checked); checked = Qt.binding(() => raiz.empresas.marcadas > 0 && raiz.empresas.marcadas === raiz.empresas.total) } }
                Celula { width: raiz.larguraNome; text: qsTr("Empresa"); fraco: true; forte: true }
                Celula { width: raiz.larguras.ramo; text: qsTr("Ramo"); fraco: true; forte: true }
                Celula { width: raiz.larguras.cidade; text: qsTr("Cidade"); fraco: true; forte: true }
                Celula { width: raiz.larguras.situacao; text: qsTr("Situação do site"); fraco: true; forte: true }
                Celula { width: raiz.larguras.nota; text: qsTr("Nota"); fraco: true; forte: true; horizontalAlignment: Text.AlignRight }
                Celula { width: raiz.larguras.etapa; leftPadding: 10; text: qsTr("Etapa"); fraco: true; forte: true }
            }
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: raiz.tema.cor.borda }
        }
        ListView {
            id: lista
            objectName: "listaEmpresas"
            anchors { left: parent.left; right: parent.right; top: faixa.bottom; bottom: rodape.top }
            clip: true; model: raiz.empresas.lista; activeFocusOnTab: true; boundsBehavior: Flickable.StopAtBounds
            keyNavigationEnabled: true
            ScrollBar.vertical: ScrollBar { }
            Keys.onSpacePressed: if (currentItem) raiz.empresas.marcar(currentItem.id, !currentItem.marcada)
            onCurrentItemChanged: if (activeFocus && currentItem) raiz.empresas.escolher(currentItem.id)
            delegate: Rectangle {
                id: linha
                required property int index
                required property int id
                required property string nome
                required property string ramo
                required property string cidade
                required property string situacao
                required property int nota
                required property string etapa
                required property string etapaNome
                required property string selo
                required property bool marcada
                required property bool noFunil
                readonly property bool escolhida: raiz.empresas.escolhida.id === id
                width: ListView.view.width; height: raiz.tema.medida.linha
                color: escolhida ? raiz.tema.cor.escolhido : toque.hovered ? raiz.tema.cor.passar : raiz.tema.cor.fundo
                Accessible.role: Accessible.ListItem; Accessible.name: qsTr("%1, %2, nota %3, etapa %4").arg(nome).arg(situacao).arg(nota).arg(etapaNome)
                HoverHandler { id: toque }
                TapHandler { onTapped: { lista.currentIndex = linha.index; raiz.empresas.escolher(linha.id); raiz.fichaAberta = true } }
                Row {
                    height: parent.height
                    Marca { focusPolicy: Qt.ClickFocus; Accessible.name: qsTr("Marcar %1").arg(linha.nome); checked: linha.marcada; onToggled: { raiz.empresas.marcar(linha.id, checked); checked = Qt.binding(() => linha.marcada) } }
                    Celula { width: raiz.larguraNome; text: linha.nome + (linha.selo ? "  ·  " + linha.selo : ""); forte: true }
                    Celula { width: raiz.larguras.ramo; text: linha.ramo }
                    Celula { width: raiz.larguras.cidade; text: linha.cidade }
                    Celula { width: raiz.larguras.situacao; text: linha.situacao }
                    Celula { width: raiz.larguras.nota; text: linha.nota; horizontalAlignment: Text.AlignRight }
                    Item {
                        width: raiz.larguras.etapa; height: parent.height
                        EtapaIcone { x: 10; anchors.verticalCenter: parent.verticalCenter; tema: raiz.tema; etapa: linha.etapa }
                        Celula { x: 32; width: parent.width - 32; text: linha.noFunil ? linha.etapaNome : qsTr("Fora do funil"); fraco: !linha.noFunil }
                    }
                }
                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: raiz.tema.cor.borda }
                Rectangle { visible: linha.escolhida; width: lista.activeFocus ? 4 : 2; height: parent.height; color: raiz.tema.cor.principal }
            }
            Column {
                visible: lista.count === 0 && !raiz.ponte.buscar.ocupado
                anchors.centerIn: parent; width: Math.min(360, parent.width - 40); spacing: 12
                readonly property bool filtrada: Object.keys(raiz.empresas.filtro).some(k => k !== "ordem" && k !== "busca")
                Texto { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; tema: raiz.tema; forte: true; text: parent.filtrada ? qsTr("Nenhuma empresa com esses filtros.") : raiz.empresas.tituloBusca ? qsTr("Esta busca não achou empresas.") : qsTr("Nenhuma empresa guardada ainda.") }
                Botao { objectName: "vaziaBuscar"; visible: !parent.filtrada; anchors.horizontalCenter: parent.horizontalCenter; tema: raiz.tema; texto: qsTr("Buscar empresas"); onAcionado: painel.open() }
                Botao { visible: !parent.filtrada; anchors.horizontalCenter: parent.horizontalCenter; tema: raiz.tema; tipo: "texto"; texto: qsTr("Cadastrar à mão"); onAcionado: form.abrir(null) }
            }
        }
        Rectangle {
            id: rodape
            anchors.bottom: parent.bottom; width: parent.width; height: 36; color: raiz.tema.cor.fundo
            Rectangle { width: parent.width; height: 1; color: raiz.tema.cor.borda }
            Texto { objectName: "rodape"; x: 16; height: parent.height; verticalAlignment: Text.AlignVCenter; tema: raiz.tema; fraco: true; text: raiz.empresas.marcadas ? qsTr("%1 marcadas").arg(raiz.empresas.marcadas) : raiz.empresas.total === 1 ? qsTr("1 empresa") : qsTr("%1 empresas").arg(raiz.empresas.total) }
            Botao { objectName: "guardarMarcadas"; visible: raiz.empresas.marcadas > 0; anchors { right: parent.right; rightMargin: 16; verticalCenter: parent.verticalCenter } tema: raiz.tema; tipo: "principal"; texto: qsTr("Guardar no funil"); onAcionado: raiz.empresas.guardarMarcadas() }
        }
    }
    Ficha { id: ficha; visible: raiz.fichaAberta && raiz.empresas.escolhida.id !== undefined; anchors.right: parent.right; height: parent.height; tema: raiz.tema; empresas: raiz.empresas; envio: raiz.ponte.envio; agenda: raiz.ponte.agenda; conversa: raiz.ponte.conversa; receita: raiz.ponte.receita; dados: raiz.ponte.dados; dinheiro: raiz.ponte.dinheiro; onEditar: form.abrir(raiz.empresas.escolhida); onFechar: raiz.fichaAberta = false; onIrPara: tela => raiz.irPara(tela) }
}
