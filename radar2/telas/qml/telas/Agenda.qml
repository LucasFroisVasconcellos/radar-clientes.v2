import QtQuick
import "../componentes"

// Dia, semana e retornos. O que venceu fica em cima ate ser feito, adiado ou cancelado.
Item {
    id: raiz
    required property var tema
    required property var ponte
    readonly property string titulo: qsTr("Agenda")
    readonly property var agenda: ponte.agenda
    readonly property var modelo: agenda.modeloGrupos
    readonly property var visoes: ["dia", "semana", "retornos"]
    signal irPara(string tela)
    Component.onCompleted: { agenda.andar(0) }
    function abrirFicha(id) { ponte.empresas.abrirTela("Buscar"); ponte.empresas.escolher(id); irPara("Buscar") }

    Cabecalho {
        id: cab
        width: parent.width; tema: raiz.tema; titulo: raiz.titulo
        direita: Botao { objectName: "novoCompromisso"; tema: raiz.tema; tipo: "principal"; icone: "mais"; texto: qsTr("Novo compromisso"); onAcionado: raiz.agenda.novo(0) }
        filtros: Abas { objectName: "abasAgenda"; tema: raiz.tema; nomes: [qsTr("Dia"), qsTr("Semana"), qsTr("Retornos")]; atual: raiz.visoes.indexOf(raiz.agenda.visao); onAtualChanged: raiz.agenda.ver(raiz.visoes[atual]) }
        opcoes: [
            Texto { objectName: "periodo"; height: 32; verticalAlignment: Text.AlignVCenter; tema: raiz.tema; text: raiz.agenda.periodo },
            Botao { visible: raiz.agenda.visao !== "retornos"; tema: raiz.tema; tipo: "texto"; icone: "direita"; rotation: 180; Accessible.name: qsTr("Voltar no tempo"); onAcionado: raiz.agenda.andar(-1) },
            Botao { visible: raiz.agenda.visao !== "retornos"; tema: raiz.tema; tipo: "texto"; texto: qsTr("Hoje"); onAcionado: raiz.agenda.andar(0) },
            Botao { objectName: "avancar"; visible: raiz.agenda.visao !== "retornos"; tema: raiz.tema; tipo: "texto"; icone: "direita"; Accessible.name: qsTr("Avançar no tempo"); onAcionado: raiz.agenda.andar(1) }
        ]
    }
    ListaFoco {
        objectName: "listaAgenda"
        anchors { left: parent.left; top: cab.bottom; bottom: parent.bottom; leftMargin: 16 }
        width: Math.min(900, parent.width - 32)
        header: Column {
            width: ListView.view.width; topPadding: 20; bottomPadding: raiz.agenda.google.erro ? 16 : 0
            Row {
                visible: !!raiz.agenda.google.erro; spacing: 12
                Texto { height: 32; verticalAlignment: Text.AlignVCenter; tema: raiz.tema; color: raiz.tema.cor.perigo; text: raiz.agenda.google.erro }
                Botao { tema: raiz.tema; texto: raiz.agenda.google.vencido ? qsTr("Entrar de novo") : qsTr("Tentar de novo"); onAcionado: raiz.agenda.google.vencido ? raiz.agenda.entrar() : raiz.agenda.tentarDeNovo() }
            }
            Texto { visible: !raiz.modelo.quantas; width: parent.width; wrapMode: Text.Wrap; tema: raiz.tema; fraco: true; text: raiz.agenda.visao === "retornos" ? qsTr("Ninguém para retornar. Quando você marca uma empresa como Abordado, os lembretes de 2, 7 e 14 dias aparecem aqui.") : qsTr("Nada marcado.") }
        }
        model: raiz.modelo
        section.property: "grupo"
        section.delegate: Texto { required property string section; tema: raiz.tema; forte: true; topPadding: 14; bottomPadding: 6; text: section; Accessible.role: Accessible.Heading; Accessible.name: text }
        delegate: LinhaCompromisso { required property var modelData; width: ListView.view.width - 12; c: modelData; tema: raiz.tema; agenda: raiz.agenda; onAbrir: id => raiz.abrirFicha(id) }
    }
}
