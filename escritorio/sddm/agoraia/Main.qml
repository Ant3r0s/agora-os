import QtQuick
import QtQuick.Controls.Basic as Controls
import QtQuick.Layouts

Item {
    id: root
    width: 1920
    height: 1080

    property bool signingIn: false
    property string status: ""
    readonly property color ink: "#183a31"
    readonly property color muted: "#4a6b5d"
    readonly property color accent: "#1f7a56"
    readonly property color fieldBg: "#ffffff"
    readonly property color line: "#c7dccb"

    // El fondo es el mismo del inicio (mint claro) con el átomo + "Ágora OS" a la izquierda.
    Image {
        anchors.fill: parent
        source: "login-bg.png"
        fillMode: Image.PreserveAspectCrop
    }

    Rectangle {
        id: card
        width: Math.min(root.width * 0.33, 460)
        height: form.implicitHeight + 54
        anchors.verticalCenter: parent.verticalCenter
        x: Math.min(root.width - width - 70, root.width * 0.58)
        radius: 22
        color: "#dcffffff"
        border.color: "#bcd4c2"
        border.width: 1

        ColumnLayout {
            id: form
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 27
            spacing: root.height < 700 ? 9 : 14

            RowLayout {
                spacing: 11
                Image { source: "avatar.png"; Layout.preferredWidth: 42; Layout.preferredHeight: 42 }
                Label { text: "ACCESO A ÁGORA OS"; color: root.muted; font.pixelSize: 12; font.letterSpacing: 1.4; font.bold: true }
            }
            Picker {
                id: users
                Layout.fillWidth: true
                model: userModel
                textRole: "name"
                editable: true
                currentIndex: userModel.lastIndex
                enabled: !root.signingIn
                Accessible.name: "Usuario"
                onActivated: password.forceActiveFocus()
            }
            Field {
                id: password
                Layout.fillWidth: true
                placeholderText: "Contraseña"
                echoMode: TextInput.Password
                inputMethodHints: Qt.ImhHiddenText | Qt.ImhSensitiveData | Qt.ImhNoPredictiveText
                enabled: !root.signingIn
                selectByMouse: true
                focus: true
                Accessible.name: "Contraseña"
                onAccepted: root.login()
            }
            Rectangle { Layout.fillWidth: true; height: 1; color: root.line }
            Label { text: "SESIÓN"; color: root.muted; font.pixelSize: 10; font.letterSpacing: 1.3; font.bold: true }
            Picker {
                id: sessions
                Layout.fillWidth: true
                model: sessionModel
                textRole: "name"
                currentIndex: sessionModel.lastIndex
                enabled: !root.signingIn
                Accessible.name: "Sesión"
            }
            Controls.Button {
                id: enter
                text: root.signingIn ? "Entrando…" : "Entrar"
                Layout.fillWidth: true
                Layout.preferredHeight: 46
                enabled: !root.signingIn && users.editText.trim().length > 0 && sessions.currentIndex >= 0
                onClicked: root.login()
                background: Rectangle {
                    radius: 12
                    color: enter.enabled ? (enter.down ? "#18603f" : root.accent) : "#9cbcab"
                }
                contentItem: Label { text: enter.text; color: "white"; font.bold: true; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
            }
            Label {
                text: root.status
                color: "#b23a2a"
                visible: text.length > 0
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
        }
    }

    Row {
        anchors.bottom: parent.bottom
        anchors.right: parent.right
        anchors.margins: 16
        spacing: 8
        Controls.Button { text: "Reiniciar"; visible: sddm.canReboot; onClicked: sddm.reboot() }
        Controls.Button { text: "Apagar"; visible: sddm.canPowerOff; onClicked: sddm.powerOff() }
    }

    component Label: Controls.Label { color: root.ink }
    component Field: Controls.TextField {
        color: root.ink
        padding: 12
        placeholderTextColor: "#8aa89a"
        background: Rectangle { radius: 11; color: root.fieldBg; border.color: parent.activeFocus ? root.accent : root.line }
    }
    component Picker: Controls.ComboBox {
        palette.text: root.ink
        palette.buttonText: root.ink
        palette.highlight: root.accent
        palette.window: root.fieldBg
        implicitHeight: 44
        background: Rectangle { radius: 11; color: root.fieldBg; border.color: parent.activeFocus ? root.accent : root.line }
    }

    function login() {
        const name = users.editText.trim()
        if (signingIn || !name || sessions.currentIndex < 0)
            return
        signingIn = true
        status = ""
        sddm.login(name, password.text, sessions.currentIndex)
    }
    Connections {
        target: sddm
        function onLoginFailed() {
            root.signingIn = false
            root.status = "No se pudo iniciar sesión. Revisa el usuario y la contraseña."
            password.clear()
            password.forceActiveFocus()
        }
        function onLoginSucceeded() { password.clear() }
    }
    Component.onCompleted: {
        if (users.editText.length === 0 && users.currentIndex >= 0)
            users.editText = users.currentText
        password.forceActiveFocus()
    }
}
