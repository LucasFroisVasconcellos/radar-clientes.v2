import QtQuick
import QtQuick.Controls.Basic

// Escolher a empresa, o modelo e o visual. O site nasce pronto para editar.
Janelinha {
    id: novo
    objectName: "novoSite"
    required property var editor
    required property var empresas
    signal irPara(string tela)
    property var alvo: ({})
    property var achadas: []
    readonly property bool tem: !!alvo.id
    title: tem ? qsTr("Novo site para %1").arg(alvo.nome) : qsTr("Novo site")
    primeiro: tem ? modelo : procura.campo
    function abrir(empresa) { alvo = empresa ? editor.novoSite(empresa) : {}; procura.texto = ""; achadas = editor.procurarEmpresas(""); descricao.text = ""; arrumar(); open() }
    function arrumar() { modelo.currentIndex = 1; proprio.currentIndex = 0; visual.currentIndex = 0; provedor.currentIndex = editor.provedores.findIndex(p => p.id === alvo.provedor) }
    function escolher(empresa) { alvo = editor.novoSite(empresa); arrumar(); modelo.forceActiveFocus() }
    Connections { target: novo.editor; function onPedirNovo(empresa) { novo.abrir(empresa) } }
    FormEmpresa { id: form; objectName: "formNovoSite"; tema: novo.tema; empresas: novo.empresas; onClosed: if (form.fez) novo.escolher(novo.empresas.escolhida.id) }

    component Rotulo: Texto { tema: novo.tema; fraco: true }
    Column {
        visible: !novo.tem; width: parent.width; spacing: 10
        CampoNome { id: procura; objectName: "novo-procura"; width: parent.width; tema: novo.tema; rotulo: qsTr("De qual empresa?"); onMexido: novo.achadas = novo.editor.procurarEmpresas(texto); onEnviado: if (novo.achadas.length) novo.escolher(novo.achadas[0].id) }
        Column {
            width: parent.width
            Repeater {
                model: novo.achadas
                delegate: AbstractButton {
                    id: linha
                    required property var modelData
                    required property int index
                    objectName: "achada-" + index
                    width: parent.width; height: 32
                    Accessible.role: Accessible.Button; Accessible.name: modelData.nome + ", " + modelData.onde
                    onClicked: novo.escolher(modelData.id)
                    background: Rectangle { radius: novo.tema.medida.raio; color: linha.hovered ? novo.tema.cor.passar : "transparent"; border.width: linha.visualFocus ? 2 : 0; border.color: novo.tema.cor.foco }
                    contentItem: Item {
                        Texto { id: nome; x: 8; height: parent.height; verticalAlignment: Text.AlignVCenter; width: Math.min(implicitWidth, 260); tema: novo.tema; forte: true; text: linha.modelData.nome }
                        Texto { anchors { left: nome.right; leftMargin: 10; right: parent.right; rightMargin: 8 } height: parent.height; verticalAlignment: Text.AlignVCenter; tema: novo.tema; fraco: true; text: linha.modelData.onde }
                    }
                }
            }
            Texto { visible: novo.achadas.length === 0; tema: novo.tema; fraco: true; text: qsTr("Nenhuma empresa com esse nome.") }
        }
    }
    Column {
        visible: novo.tem; width: parent.width; spacing: 12
        Texto { visible: !!novo.alvo.jaTem; width: parent.width; wrapMode: Text.Wrap; tema: novo.tema; text: qsTr("Esta empresa já tem um site. Um novo não apaga o outro.") }
        Row {
            width: parent.width; spacing: 12
            Column {
                width: (parent.width - 12) / 2; spacing: 4
                Rotulo { text: qsTr("Modelo") }
                Escolha { id: modelo; objectName: "novo-modelo"; width: parent.width; implicitHeight: novo.tema.medida.controle; tema: novo.tema; enabled: proprio.currentIndex <= 0; model: novo.editor.modelos; Accessible.name: qsTr("Modelo: %1").arg(displayText) }
            }
            Column {
                width: (parent.width - 12) / 2; spacing: 4
                Rotulo { text: qsTr("Visual") }
                Escolha { id: visual; objectName: "novo-visual"; width: parent.width; implicitHeight: novo.tema.medida.controle; tema: novo.tema; enabled: proprio.currentIndex <= 0; model: novo.alvo.visual && novo.alvo.visual !== "geral" ? [{id: novo.alvo.visual, nome: qsTr("Próprio de %1").arg(novo.alvo.visualNome.toLowerCase())}, {id: "geral", nome: qsTr("Geral")}] : [{id: "geral", nome: qsTr("Geral")}]; Accessible.name: qsTr("Visual: %1").arg(displayText) }
            }
        }
        Rotulo { width: parent.width; wrapMode: Text.Wrap; text: proprio.currentIndex > 0 ? qsTr("Usa as seções, as cores e as letras do seu modelo.") : novo.editor.modelos[Math.max(0, modelo.currentIndex)].resumo + "." }
        Column {
            visible: novo.editor.modelosProprios.length > 0; width: parent.width; spacing: 4
            Rotulo { text: qsTr("Ou começar de um modelo seu") }
            Escolha { id: proprio; objectName: "novo-proprio"; width: parent.width; implicitHeight: novo.tema.medida.controle; tema: novo.tema; model: [{id: 0, nome: qsTr("Não")}, ...novo.editor.modelosProprios]; Accessible.name: qsTr("Modelo seu: %1").arg(displayText) }
        }
        Column {
            width: parent.width; spacing: 4
            Rotulo { text: qsTr("Sobre a empresa, com as suas palavras (opcional)") }
            CampoLongo { id: descricao; objectName: "novo-descricao"; width: parent.width; height: 66; tema: novo.tema; limite: 1500; nome: qsTr("Sobre a empresa"); placeholderText: qsTr("O que ela faz e para quem. Entra na seção Sobre.") }
        }
        Column {
            width: parent.width; spacing: 4
            Rotulo { text: qsTr("Quem gera as imagens") }
            Escolha { id: provedor; objectName: "novo-provedor"; width: parent.width; implicitHeight: novo.tema.medida.controle; tema: novo.tema; model: novo.editor.provedores; Accessible.name: qsTr("Quem gera as imagens: %1").arg(displayText) }
        }
    }
    botoes: [
        Botao { objectName: "novo-criar"; visible: novo.tem; tema: novo.tema; tipo: "principal"; texto: qsTr("Criar site"); onAcionado: if (novo.editor.criar({empresa: novo.alvo.id, modelo: modelo.currentValue, visual: visual.currentValue, provedor: provedor.currentValue, proprio: proprio.currentIndex > 0 ? proprio.currentValue : 0, descricao: descricao.text})) novo.close() },
        Botao { visible: !novo.tem; tema: novo.tema; texto: qsTr("Cadastrar empresa"); onAcionado: form.abrir(null) },
        Botao { visible: !novo.tem; tema: novo.tema; texto: qsTr("Usar link do Google"); onAcionado: { novo.close(); novo.irPara("Buscar") } },
        Botao { tema: novo.tema; tipo: "texto"; texto: qsTr("Cancelar"); onAcionado: novo.close() }
    ]
}
