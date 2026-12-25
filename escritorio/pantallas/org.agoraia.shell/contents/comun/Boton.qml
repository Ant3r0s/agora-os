import QtQuick
import QtQuick.Controls.Basic as Controls

Controls.Button {
    id: pill
    property bool strong: false
    height: 44
    implicitHeight: 44
    leftPadding: 18; rightPadding: 18
    Keys.onReturnPressed: clicked()
    Keys.onEnterPressed: clicked()
    background: Rectangle {
        radius: 14
        color: pill.strong ? (pill.down ? "#ee7a55" : pill.hovered ? "#ffa283" : "#ff8f6b") : pill.down ? "#59ffffff" : pill.hovered ? "#40ffffff" : "#1fffffff"
        opacity: pill.enabled ? 1 : .5
        border.color: pill.activeFocus ? (pill.strong ? "white" : "#ff8f6b") : "#33ffffff"
        border.width: pill.activeFocus ? 2 : 1
    }
    contentItem: Text {
        text: pill.text
        color: pill.strong ? "#2b1109" : "white"
        font { family: "Adwaita Sans"; pixelSize: 15; weight: Font.DemiBold }
        verticalAlignment: Text.AlignVCenter
        horizontalAlignment: Text.AlignHCenter
    }
}
