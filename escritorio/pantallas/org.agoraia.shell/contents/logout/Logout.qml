import QtQuick
import QtQuick.Controls.Basic as Controls
import "../comun"

// Lo que sale con el botón de encendido o Ctrl+Alt+Supr. Las órdenes las da KDE: aquí solo se eligen.
Item {
    id: root
    signal logoutRequested()
    signal haltRequested()
    signal haltUpdateRequested()
    signal suspendRequested(int spdMethod)
    signal rebootRequested()
    signal rebootRequested2(int opt)
    signal rebootUpdateRequested()
    signal cancelRequested()
    signal lockScreenRequested()
    signal cancelSoftwareUpdateRequested()

    readonly property bool all: sdtype === ShutdownType.ShutdownTypeDefault
    readonly property bool update: typeof softwareUpdatePending !== "undefined" && softwareUpdatePending
    readonly property string what: sdtype === ShutdownType.ShutdownTypeReboot ? "reiniciar" : sdtype === ShutdownType.ShutdownTypeHalt ? "apagar" : "cerrar la sesión"
    property int quedan: 30
    implicitWidth: 1366
    implicitHeight: 768

    function halt() { update ? haltUpdateRequested() : haltRequested() }
    function reboot() { update ? rebootUpdateRequested() : rebootRequested() }
    function go() { sdtype === ShutdownType.ShutdownTypeReboot ? reboot() : sdtype === ShutdownType.ShutdownTypeHalt ? halt() : logoutRequested() }

    Timer { interval: 1000; repeat: true; running: !root.all; onTriggered: if (--root.quedan <= 0) { stop(); root.go() } }
    Controls.Action { shortcut: "Escape"; onTriggered: root.cancelRequested() }

    Image { anchors.fill: parent; source: "../comun/ciudad.jpg"; fillMode: Image.PreserveAspectCrop }
    Rectangle { anchors.fill: parent; color: "#08202c"; opacity: .45 }
    MouseArea { anchors.fill: parent; onClicked: root.cancelRequested() }

    Vidrio {
        id: card
        fondo: root
        width: Math.max(420, row.implicitWidth + 68)
        height: inside.implicitHeight + 64
        x: (root.width - width) / 2
        y: (root.height - height) / 2
        round: 34
        MouseArea { anchors.fill: parent }
        Column {
            id: inside
            anchors.centerIn: parent
            spacing: 18
            Sello { anchors.horizontalCenter: parent.horizontalCenter; width: 92; height: 92; lit: root.all ? 12 : Math.ceil(root.quedan / 30 * 12) }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                horizontalAlignment: Text.AlignHCenter
                text: root.all ? "¿Qué hacemos?" : "Voy a " + root.what + " en " + root.quedan + " s"
                color: "white"
                font { family: "Adwaita Sans"; pixelSize: 24; weight: Font.Bold }
            }
            Row {
                id: row
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 9
                Boton { text: "Bloquear"; visible: root.all; onClicked: root.lockScreenRequested() }
                Boton { text: "Suspender"; visible: root.all && (typeof spdMethods === "undefined" || spdMethods.SuspendState); onClicked: root.suspendRequested(2) }
                Boton { text: "Cerrar sesión"; visible: root.all && (typeof canLogout === "undefined" || canLogout); onClicked: root.logoutRequested() }
                Boton { text: "Reiniciar"; visible: root.all; onClicked: root.reboot() }
                Boton { text: "Apagar"; visible: root.all; strong: true; onClicked: root.halt() }
                Boton { text: "Ahora"; visible: !root.all; strong: true; onClicked: root.go() }
                Boton { id: no; text: "Cancelar"; onClicked: root.cancelRequested() }
            }
        }
    }
    Component.onCompleted: no.forceActiveFocus()
}
