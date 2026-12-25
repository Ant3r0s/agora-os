import QtQuick

// Las columnas del sello se encienden según avanza el arranque de verdad.
Rectangle {
    id: root
    property int stage: 0
    color: "#4a3e68"

    Image {
        anchors.fill: parent
        source: "ciudad.jpg"
        fillMode: Image.PreserveAspectCrop
    }
    Rectangle { anchors.fill: parent; color: "#08202c"; opacity: .42 }
    Rectangle {
        id: plate
        width: Math.min(parent.width, parent.height) * .36
        height: width
        radius: width * .24
        anchors.centerIn: parent
        color: "#a60b2a38"
        border.color: "#b3ffffff"
        border.width: 1.5
        Sello {
            anchors.centerIn: parent
            anchors.verticalCenterOffset: -parent.height * .07
            width: parent.width * .56
            height: width
            lit: Math.max(1, Math.min(12, root.stage * 2))
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: parent.height * .08
            text: "Ágora"
            color: "white"
            font.family: "Adwaita Sans"
            font.pixelSize: parent.height * .085
            font.weight: Font.DemiBold
        }
    }
}
