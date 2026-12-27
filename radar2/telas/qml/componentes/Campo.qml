import QtQuick
import QtQuick.Controls.Basic

TextField {
    id: campo
    required property var tema
    property string icone
    property string nome: placeholderText
    property bool marcado: false
    implicitHeight: tema.medida.controle
    leftPadding: icone ? 36 : 11; rightPadding: 11
    color: tema.cor.texto; placeholderTextColor: tema.cor.texto2
    selectionColor: tema.cor.principal; selectedTextColor: tema.cor.sobrePrincipal
    font.pixelSize: tema.medida.corpo
    Accessible.name: nome
    background: Rectangle { radius: campo.tema.medida.raio; color: campo.tema.escuro ? campo.tema.cor.quadro : campo.tema.cor.superficie; border.width: campo.activeFocus || campo.marcado ? 2 : 1; border.color: campo.activeFocus || campo.marcado ? campo.tema.cor.foco : campo.tema.cor.bordaCampo }
    Icone { visible: campo.icone; x: 11; anchors.verticalCenter: parent.verticalCenter; nome: campo.icone; cor: campo.tema.cor.texto2 }
}
