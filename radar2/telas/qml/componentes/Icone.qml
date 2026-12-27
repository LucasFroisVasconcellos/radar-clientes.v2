import QtQuick
import QtQuick.Shapes

// Icones de linha, 24 x 24, desenhados para este app. Nome novo = uma linha aqui.
Item {
    id: icone
    property string nome
    property color cor
    property int tamanho: 16
    implicitWidth: tamanho; implicitHeight: tamanho
    readonly property var desenhos: ({
        casa: "M3 11 L12 3 L21 11 M5 9.5 V21 H19 V9.5 M10 21 V14 H14 V21", lupa: "M4 11 A7 7 0 1 0 18 11 A7 7 0 1 0 4 11 M16 16 L21 21",
        relogio: "M3 12 A9 9 0 1 0 21 12 A9 9 0 1 0 3 12 M12 7 V12 L15.5 14", colunas: "M3 4 H21 V9 H15 V16 H9 V20 H3 Z M9 4 V16 M15 4 V9",
        agenda: "M4 5 H20 V21 H4 Z M4 10 H20 M8 2.5 V6.5 M16 2.5 V6.5", janela: "M3 4 H21 V20 H3 Z M3 9 H21 M6 6.5 H8", recibo: "M5 3 H19 V21 L16.5 19 L14 21 L12 19 L10 21 L7.5 19 L5 21 Z M9 8 H15 M9 12 H15",
        bandeira: "M5 22 V3 M5 4 H19 L16 9 L19 14 H5", pessoas: "M3 20 C3 15 15 15 15 20 M5.5 8 A3.5 3.5 0 1 0 12.5 8 A3.5 3.5 0 1 0 5.5 8 M19 8 V14 M16 11 H22", arquivo: "M6 2.5 H14 L19 7.5 V21.5 H6 Z M14 2.5 V7.5 H19 M9 12 H16 M9 16 H16",
        ajustes: "M3 7 H13 M18 7 H21 M15.5 4.5 V9.5 M3 17 H6 M11 17 H21 M8.5 14.5 V19.5", baixo: "M6 9 L12 15 L18 9", direita: "M9 6 L15 12 L9 18", mais: "M12 5 V19 M5 12 H19", ordem: "M4 6 H20 M7 12 H17 M10 18 H14",
        fechar: "M6 6 L18 18 M18 6 L6 18", conversa: "M4 4 H20 V16 H11 L7 20 V16 H4 Z", certo: "M3 12 A9 9 0 1 0 21 12 A9 9 0 1 0 3 12 M8 12 L11 15 L16.5 9.5", alerta: "M12 4 L22 20 H2 Z M12 10 V14.5 M12 17 V17.4",
        lugar: "M12 22 C5 15 5 11.5 5 9.5 A7 7 0 0 1 19 9.5 C19 11.5 19 15 12 22 M9.7 9.5 A2.3 2.3 0 1 0 14.3 9.5 A2.3 2.3 0 1 0 9.7 9.5", sol: "M8 12 A4 4 0 1 0 16 12 A4 4 0 1 0 8 12 M12 2.5 V5 M12 19 V21.5 M2.5 12 H5 M19 12 H21.5 M5.5 5.5 L7.2 7.2 M16.8 16.8 L18.5 18.5 M5.5 18.5 L7.2 16.8 M16.8 7.2 L18.5 5.5",
        lua: "M20 14 A8.5 8.5 0 1 1 10 4 A7 7 0 0 0 20 14 Z"})
    Shape {
        width: 24; height: 24; scale: icone.tamanho / 24; transformOrigin: Item.TopLeft
        preferredRendererType: Shape.CurveRenderer
        ShapePath { strokeColor: icone.cor; strokeWidth: 2; fillColor: "transparent"; capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin; PathSvg { path: icone.desenhos[icone.nome] ?? "" } }
    }
}
