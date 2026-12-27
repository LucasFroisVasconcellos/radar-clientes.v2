import QtQuick
import QtQuick.Controls.Basic

// Texto de mais de uma linha. Cresce ate o limite e depois rola. Tab sai do campo.
TextArea {
    id: campo
    required property var tema
    property string nome: placeholderText
    property bool marcado: false
    property int limite: 2000
    implicitHeight: Math.max(tema.medida.controle, contentHeight + 14)
    leftPadding: 11; rightPadding: 11; topPadding: 7; bottomPadding: 7
    textFormat: TextEdit.PlainText
    wrapMode: TextEdit.Wrap
    color: tema.cor.texto; placeholderTextColor: tema.cor.texto2
    selectionColor: tema.cor.principal; selectedTextColor: tema.cor.sobrePrincipal
    font.pixelSize: tema.medida.corpo
    Accessible.name: nome
    KeyNavigation.priority: KeyNavigation.BeforeItem
    Keys.onTabPressed: nextItemInFocusChain(true).forceActiveFocus(Qt.TabFocusReason)
    Keys.onBacktabPressed: nextItemInFocusChain(false).forceActiveFocus(Qt.BacktabFocusReason)
    onTextChanged: if (length > limite) remove(limite, length)
    background: Rectangle { radius: campo.tema.medida.raio; color: campo.tema.escuro ? campo.tema.cor.quadro : campo.tema.cor.superficie; border.width: campo.activeFocus || campo.marcado ? 2 : 1; border.color: campo.activeFocus || campo.marcado ? campo.tema.cor.foco : campo.tema.cor.bordaCampo }
}
