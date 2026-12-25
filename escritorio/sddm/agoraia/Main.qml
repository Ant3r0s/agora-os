import QtQuick
import QtQuick.Controls.Basic as Controls
import QtQuick.Effects
import QtQuick.Layouts

// Acceso a Ágora OS Vitral: la misma ciudad del escritorio y una lámina de vidrio sobre la plaza.
// Cada tecla enciende una columna al azar: acusa el golpe sin contar cuántas letras llevas.
Item {
    id: root
    width: 1920
    height: 1080

    property bool signingIn: false
    property string status: ""
    readonly property bool low: height < 800
    readonly property color ink: "#ffffff"
    readonly property color soft: "#d3e0e8"
    readonly property color accent: "#ff8f6b"
    readonly property string face: "Adwaita Sans"

    Image {
        id: city
        anchors.fill: parent
        source: "login-bg.png"
        fillMode: Image.PreserveAspectCrop
    }

    // Hora
    Column {
        x: root.width * .045
        y: root.height * .06
        Text {
            id: clock
            color: root.ink
            font { family: root.face; pixelSize: root.low ? 64 : 92; weight: Font.DemiBold }
            style: Text.Raised; styleColor: "#40001018"
        }
        Text {
            id: day
            color: root.ink
            font { family: root.face; pixelSize: root.low ? 18 : 23; weight: Font.Medium }
            style: Text.Raised; styleColor: "#60001018"
        }
        Timer {
            interval: 1000; running: true; repeat: true; triggeredOnStart: true
            onTriggered: {
                const now = new Date()
                clock.text = now.toLocaleTimeString(Qt.locale("es_ES"), "HH:mm")
                day.text = now.toLocaleDateString(Qt.locale("es_ES"), "dddd, d 'de' MMMM")
            }
        }
    }

    component Glass: Item {
        id: glass
        property real round: 30
        Item {
            id: pane
            anchors.fill: parent
            visible: false
            layer.enabled: true
            Image {
                source: "login-blur.png"
                width: root.width; height: root.height
                fillMode: Image.PreserveAspectCrop
                x: -glass.x; y: -glass.y
            }
            Rectangle { anchors.fill: parent; color: "#0b2a38"; opacity: .60 }
        }
        Rectangle {
            id: shape
            anchors.fill: parent
            radius: glass.round
            visible: false
            layer.enabled: true
        }
        Rectangle { anchors.fill: parent; radius: glass.round; color: "#990b2a38" }
        MultiEffect {
            anchors.fill: parent
            source: pane
            maskEnabled: true
            maskSource: shape
            maskThresholdMin: .5
            maskSpreadAtMin: 1
        }
        Rectangle {
            anchors.fill: parent
            radius: glass.round
            color: "transparent"
            border.color: "#d9ffffff"
            border.width: 1.5
        }
        Rectangle {
            anchors.fill: parent
            anchors.margins: 1.5
            radius: glass.round - 1.5
            color: "transparent"
            border.color: "#40a8ecff"
            border.width: 4
        }
    }

    Glass {
        id: card
        width: Math.min(root.width - 40, 430)
        height: form.implicitHeight + (root.low ? 44 : 60)
        x: (root.width - width) / 2 + shake
        y: (root.height - height) / 2
        round: 34
        property real shake: 0

        SequentialAnimation {
            id: refuse
            NumberAnimation { target: card; property: "shake"; to: -14; duration: 60 }
            NumberAnimation { target: card; property: "shake"; to: 12; duration: 80 }
            NumberAnimation { target: card; property: "shake"; to: -6; duration: 80 }
            NumberAnimation { target: card; property: "shake"; to: 0; duration: 90 }
        }

        ColumnLayout {
            id: form
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 34 }
            spacing: root.low ? 10 : 14

            // Tu foto es el sello, vivo
            Rectangle {
                Layout.alignment: Qt.AlignHCenter
                Layout.preferredWidth: root.low ? 116 : 150
                Layout.preferredHeight: width
                radius: width / 2
                color: "#33ffffff"
                border.color: "#99ffffff"
                border.width: 1.5
                Sello { id: seal; anchors.centerIn: parent; width: parent.width * .8; height: width }
            }
            Text {
                Layout.alignment: Qt.AlignHCenter
                text: "Ágora"
                color: root.ink
                font { family: root.face; pixelSize: root.low ? 24 : 30; weight: Font.Bold }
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
            Controls.TextField {
                id: password
                Layout.fillWidth: true
                Layout.preferredHeight: 48
                placeholderText: "Contraseña"
                placeholderTextColor: "#b4c6d0"
                echoMode: TextInput.Password
                inputMethodHints: Qt.ImhHiddenText | Qt.ImhSensitiveData | Qt.ImhNoPredictiveText
                enabled: !root.signingIn
                selectByMouse: true
                focus: true
                color: root.ink
                leftPadding: 16
                font { family: root.face; pixelSize: 16 }
                Accessible.name: "Contraseña"
                onTextEdited: { seal.spark = Math.floor(Math.random() * 12); calm.restart() }
                onAccepted: root.login()
                background: Rectangle {
                    radius: 15
                    color: "#80041620"
                    border.color: password.activeFocus ? root.accent : "#59ffffff"
                    border.width: password.activeFocus ? 2 : 1
                }
                Timer { id: calm; interval: 190; onTriggered: seal.spark = -1 }
            }
            Controls.Button {
                id: enter
                text: root.signingIn ? "Entrando…" : "Entrar"
                Layout.fillWidth: true
                Layout.preferredHeight: 48
                enabled: !root.signingIn && users.editText.trim().length > 0 && sessions.currentIndex >= 0
                onClicked: root.login()
                background: Rectangle {
                    radius: 15
                    color: enter.down ? "#ee7a55" : enter.hovered ? "#ffa283" : root.accent
                    opacity: enter.enabled ? 1 : .5
                    border.color: enter.activeFocus ? "white" : "transparent"
                    border.width: 2
                }
                contentItem: Text {
                    text: enter.text
                    color: "#2b1109"
                    font { family: root.face; pixelSize: 16; weight: Font.Bold }
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
            }
            Text {
                Layout.fillWidth: true
                text: root.status.length > 0 ? root.status : (typeof keyboard !== "undefined" && keyboard.capsLock) ? "Tienes las mayúsculas activadas" : ""
                color: "#ffd9a0"
                visible: text.length > 0
                wrapMode: Text.WordWrap
                horizontalAlignment: Text.AlignHCenter
                font { family: root.face; pixelSize: 14; weight: Font.Medium }
            }
        }
    }

    // Abajo: sesión y energía
    Glass {
        width: bar.implicitWidth + 28
        height: 58
        round: 22
        x: (root.width - width) / 2
        y: root.height - height - (root.low ? 14 : 26)
        Row {
            id: bar
            anchors.centerIn: parent
            spacing: 8
            Picker {
                id: sessions
                width: 230
                model: sessionModel
                textRole: "name"
                currentIndex: sessionModel.lastIndex
                enabled: !root.signingIn
                Accessible.name: "Sesión"
            }
            Pill { text: "Suspender"; visible: sddm.canSuspend; onClicked: sddm.suspend() }
            Pill { text: "Reiniciar"; visible: sddm.canReboot; onClicked: sddm.reboot() }
            Pill { text: "Apagar"; visible: sddm.canPowerOff; onClicked: sddm.powerOff() }
        }
    }

    component Pill: Controls.Button {
        id: pill
        height: 40
        leftPadding: 16; rightPadding: 16
        background: Rectangle {
            radius: 13
            color: pill.down ? "#59ffffff" : pill.hovered ? "#40ffffff" : "#1fffffff"
            border.color: pill.activeFocus ? root.accent : "#33ffffff"
            border.width: pill.activeFocus ? 2 : 1
        }
        contentItem: Text {
            text: pill.text; color: root.ink
            font { family: root.face; pixelSize: 14; weight: Font.DemiBold }
            verticalAlignment: Text.AlignVCenter
            horizontalAlignment: Text.AlignHCenter
        }
    }
    component Picker: Controls.ComboBox {
        id: pick
        height: 40
        implicitHeight: 46
        font { family: root.face; pixelSize: 15; weight: Font.Medium }
        palette.text: root.ink
        palette.buttonText: root.ink
        palette.highlight: root.accent
        palette.highlightedText: "#2b1109"
        palette.dark: root.soft
        palette.window: "#12303e"
        palette.light: "#2a4d5d"
        palette.midlight: "#2a4d5d"
        palette.base: "#12303e"
        contentItem: Controls.TextField {
            leftPadding: 14
            text: pick.editable ? pick.editText : pick.displayText
            enabled: pick.editable
            readOnly: !pick.editable
            color: root.ink
            font: pick.font
            verticalAlignment: Text.AlignVCenter
            background: null
        }
        background: Rectangle {
            radius: 15
            color: "#66041620"
            border.color: pick.activeFocus ? root.accent : "#40ffffff"
            border.width: pick.activeFocus ? 2 : 1
        }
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
            root.status = "No ha entrado. Revisa el usuario y la contraseña."
            password.clear()
            password.forceActiveFocus()
            refuse.restart()
        }
        function onLoginSucceeded() { password.clear() }
    }
    Component.onCompleted: {
        if (users.editText.length === 0 && users.currentIndex >= 0)
            users.editText = users.currentText
        password.forceActiveFocus()
    }
}
