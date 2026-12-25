import QtQuick

// El sello de Ágora: doce columnas alrededor de la plaza. `lit` = cuántas están encendidas.
Item {
    id: seal
    property int lit: 12
    property int spark: -1
    readonly property var tones: ["#4f7fd6", "#f08a24", "#5a8df0", "#7cc043", "#ee4f9b", "#29a3e0",
                                  "#d6457c", "#12b5c9", "#17b39b", "#c79a5b", "#6fa1c9", "#c4c21f"]
    Repeater {
        model: 12
        Rectangle {
            required property int index
            readonly property real turn: index / 12 * Math.PI * 2 - Math.PI / 2
            readonly property bool on: index < seal.lit
            width: seal.width * .125
            height: width
            radius: width / 2
            x: seal.width / 2 + Math.cos(turn) * seal.width * .42 - width / 2
            y: seal.height / 2 + Math.sin(turn) * seal.height * .42 - height / 2
            color: on ? seal.tones[index] : "#33ffffff"
            border.color: on ? "#ccffffff" : "#55ffffff"
            border.width: 1
            scale: seal.spark === index ? 1.45 : 1
            Behavior on color { ColorAnimation { duration: 260 } }
            Behavior on scale { NumberAnimation { duration: 170; easing.type: Easing.OutBack } }
        }
    }
    Rectangle {
        anchors.centerIn: parent
        width: seal.width * .42
        height: width
        radius: width / 2
        border.color: "#ccffffff"
        border.width: 1
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "#ff8f6b" }
            GradientStop { position: .499; color: "#ff8f6b" }
            GradientStop { position: .501; color: "#ffd38a" }
            GradientStop { position: 1; color: "#ffd38a" }
        }
    }
}
