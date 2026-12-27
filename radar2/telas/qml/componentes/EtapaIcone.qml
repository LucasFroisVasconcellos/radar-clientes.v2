import QtQuick
import QtQuick.Shapes

// Circulo que enche conforme a etapa. Sempre ao lado do nome: a forma nao fala sozinha.
Item {
    id: marca
    required property var tema
    property string etapa
    readonly property real parte: ({base: 0, abordado: 0.25, agendado: 0.5, follow_up: 0.75, convertido: 1})[etapa] ?? 0
    readonly property color cor: etapa === "convertido" ? tema.cor.sucesso : tema.cor.texto2
    implicitWidth: 14; implicitHeight: 14
    Shape {
        width: 14; height: 14
        preferredRendererType: Shape.CurveRenderer
        ShapePath { strokeColor: marca.cor; strokeWidth: 1.6; fillColor: "transparent"; PathAngleArc { centerX: 7; centerY: 7; radiusX: 6; radiusY: 6; startAngle: 0; sweepAngle: 360 } }
        ShapePath {
            strokeColor: "transparent"; strokeWidth: 0; fillColor: marca.parte ? marca.cor : "transparent"
            startX: 7; startY: 7
            PathAngleArc { moveToStart: false; centerX: 7; centerY: 7; radiusX: 3.8; radiusY: 3.8; startAngle: -90; sweepAngle: 360 * marca.parte }
        }
        ShapePath { strokeColor: marca.etapa === "perdido" || marca.etapa === "nao_contatar" ? marca.cor : "transparent"; strokeWidth: 1.6; startX: 4.5; startY: 7; PathLine { x: 9.5; y: 7 } }
    }
}
