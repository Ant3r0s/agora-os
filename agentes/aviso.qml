import QtQuick
import QtQuick.Window
import org.kde.layershell 1.0 as Shell
Window {
    id: win
    property string aviso: Qt.application.arguments[Qt.application.arguments.length-1]
    property bool grande: Screen.width >= 1800
    property var gaps: JSON.parse(Qt.application.arguments[Qt.application.arguments.length-2])
    property int gap: gaps[Screen.name] || (grande ? 272 : 194)
    property bool above: gap < 154
    width: above ? 218 : Math.min(grande ? 310 : 222, gap - 4)
    height: (grande ? 56 : 54) + (above ? 68 : 0)
    visible: true
    color: "transparent"
    flags: Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
    Shell.Window.anchors: Shell.Window.AnchorBottom | Shell.Window.AnchorRight
    Shell.Window.layer: Shell.Window.LayerOverlay
    Shell.Window.exclusionZone: -1
    Shell.Window.keyboardInteractivity: Shell.Window.KeyboardInteractivityNone
    Shell.Window.scope: "taller-aviso"
    Rectangle {
        id: bubble
        width: parent.width - 12; height: grande ? 48 : 46
        radius: 16; color: "#f5f8fcff"; border.color: "#b1d1dc"
        opacity: 0
        Behavior on opacity { NumberAnimation { duration: 200 } }
        Component.onCompleted: opacity = 1
        Rectangle { x: 12; anchors.verticalCenter: parent.verticalCenter; width: 8; height: 8; radius: 4; color: "#07887f" }
        Text { x: 28; y: 6; text: "Vigía  ·  Nimbo"; font.pixelSize: 12; font.bold: true; color: "#075668" }
        Text { x: 28; y: 23; width: parent.width-34; text: win.aviso; elide: Text.ElideRight; textFormat: Text.PlainText; font.pixelSize: 12; color: "#193849" }
        MouseArea { anchors.fill: parent; onClicked: Qt.quit() }
    }
    Timer { interval: 3950; running: true; onTriggered: bubble.opacity = 0 }
    Timer { interval: 4200; running: true; onTriggered: Qt.quit() }
}
