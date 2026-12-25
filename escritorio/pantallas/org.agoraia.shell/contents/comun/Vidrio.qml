import QtQuick
import QtQuick.Effects

// Una lámina de vidrio: deja ver la ciudad borrosa que tiene detrás. `fondo` es la pantalla entera.
Item {
    id: glass
    property Item fondo
    property real round: 30
    Item {
        id: pane
        anchors.fill: parent
        visible: false
        layer.enabled: true
        Image {
            source: "borrosa.jpg"
            width: glass.fondo ? glass.fondo.width : 0
            height: glass.fondo ? glass.fondo.height : 0
            fillMode: Image.PreserveAspectCrop
            x: -glass.x; y: -glass.y
        }
        Rectangle { anchors.fill: parent; color: "#0b2a38"; opacity: .60 }
    }
    Rectangle { id: shape; anchors.fill: parent; radius: glass.round; visible: false; layer.enabled: true }
    Rectangle { anchors.fill: parent; radius: glass.round; color: "#990b2a38" }
    MultiEffect {
        anchors.fill: parent
        source: pane
        maskEnabled: true
        maskSource: shape
        maskThresholdMin: .5
        maskSpreadAtMin: 1
    }
    Rectangle { anchors.fill: parent; radius: glass.round; color: "transparent"; border.color: "#d9ffffff"; border.width: 1.5 }
    Rectangle { anchors.fill: parent; anchors.margins: 1.5; radius: glass.round - 1.5; color: "transparent"; border.color: "#40a8ecff"; border.width: 4 }
}
