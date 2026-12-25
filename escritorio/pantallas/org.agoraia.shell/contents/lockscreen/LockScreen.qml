import QtQuick
import QtQuick.Controls.Basic as Controls
import QtQuick.Layouts
import "../comun"

// El bloqueo de Ágora. Quien comprueba la contraseña es KDE (`authenticator`): aquí solo está el vidrio.
Item {
    id: root
    // Esto lo busca el bloqueo de KDE
    property bool viewVisible: false
    property string notification
    signal clearPassword()

    property bool awake: false
    property bool checking: false
    property bool open_: false
    property string status: ""
    readonly property bool low: height < 800
    implicitWidth: 1366
    implicitHeight: 768

    function wake() {
        awake = true
        idle.restart()
        password.forceActiveFocus()
    }
    function enter() {
        if (open_)
            return Qt.quit()
        if (checking || !password.text.length)
            return
        checking = true
        status = ""
        authenticator.respond(password.text)
    }
    onAwakeChanged: awake ? authenticator.startAuthenticating() : authenticator.stopAuthenticating()
    onClearPassword: password.clear()

    Connections {
        target: authenticator
        function onFailed(kind) {
            if (kind != 0)          // la huella y similares avisan por su cuenta
                return
            root.checking = false
            root.status = "Esa no es. Prueba otra vez."
            password.clear()
            password.forceActiveFocus()
            refuse.restart()
            authenticator.startAuthenticating()
        }
        function onSucceeded() {
            authenticator.stopAuthenticating()
            root.checking = false
            if (authenticator.hadPrompt)
                Qt.quit()
            else {                  // sin haber escrito nada no se abre solo: hay que pulsar
                root.open_ = true
                root.wake()
            }
        }
        function onInfoMessageChanged() { if (authenticator.infoMessage) root.status = authenticator.infoMessage }
        function onErrorMessageChanged() { if (authenticator.errorMessage) root.status = authenticator.errorMessage }
        function onPromptForSecretChanged() { password.forceActiveFocus() }
    }
    Timer { interval: 1000; running: root.awake && !authenticator.unlocked; repeat: true; onTriggered: authenticator.startAuthenticating() }
    Timer {
        id: idle
        interval: 15000
        onTriggered: password.text.length || root.checking || root.open_ ? restart() : root.awake = false
    }

    Image { id: city; anchors.fill: parent; source: "../comun/ciudad.jpg"; fillMode: Image.PreserveAspectCrop }
    MouseArea {
        id: air
        property bool first: true
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: root.awake ? Qt.ArrowCursor : Qt.BlankCursor
        onPressed: root.wake()
        onPositionChanged: { if (!first) root.wake(); first = false }
    }

    // En reposo: la hora en el centro. Al tocar algo se aparta y sale la lámina.
    Hora {
        low: root.low
        x: root.width * .045
        y: root.height * .06
    }

    Vidrio {
        id: card
        fondo: root
        property real shake: 0
        width: Math.min(root.width - 40, 430)
        height: form.implicitHeight + (root.low ? 48 : 64)
        x: (root.width - width) / 2 + shake
        y: (root.height - height) / 2 + (root.awake ? 0 : 26)
        round: 34
        opacity: root.awake ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 220 } }
        Behavior on y { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }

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
            spacing: root.low ? 11 : 15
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
                Layout.maximumWidth: form.width
                text: kscreenlocker_userName
                textFormat: Text.PlainText
                elide: Text.ElideRight
                color: "white"
                font { family: "Adwaita Sans"; pixelSize: root.low ? 24 : 30; weight: Font.Bold }
            }
            Controls.TextField {
                id: password
                Layout.fillWidth: true
                Layout.preferredHeight: 48
                visible: !root.open_
                focus: true
                placeholderText: "Contraseña"
                placeholderTextColor: "#b4c6d0"
                echoMode: TextInput.Password
                inputMethodHints: Qt.ImhHiddenText | Qt.ImhSensitiveData | Qt.ImhNoPredictiveText
                readOnly: root.checking
                selectByMouse: true
                color: "white"
                leftPadding: 16
                font { family: "Adwaita Sans"; pixelSize: 16 }
                Accessible.name: "Contraseña"
                onTextEdited: { root.wake(); root.status = ""; seal.spark = Math.floor(Math.random() * 12); calm.restart() }
                onAccepted: root.enter()
                Keys.onPressed: event => { root.wake(); event.accepted = false }
                Keys.onEscapePressed: { clear(); root.awake = false }
                background: Rectangle {
                    radius: 15
                    color: "#80041620"
                    border.color: password.activeFocus ? "#ff8f6b" : "#59ffffff"
                    border.width: password.activeFocus ? 2 : 1
                }
                Timer { id: calm; interval: 190; onTriggered: seal.spark = -1 }
            }
            Boton {
                strong: true
                text: root.checking ? "Comprobando…" : "Entrar"
                Layout.fillWidth: true
                Layout.preferredHeight: 48
                enabled: !root.checking && (root.open_ || password.text.length > 0)
                onClicked: root.enter()
            }
            Text {
                Layout.fillWidth: true
                text: root.status
                textFormat: Text.PlainText
                color: "#ffd9a0"
                visible: text.length > 0
                wrapMode: Text.WordWrap
                horizontalAlignment: Text.AlignHCenter
                font { family: "Adwaita Sans"; pixelSize: 14; weight: Font.Medium }
            }
        }
    }

    Loader {
        id: nap
        source: "Dormir.qml"
        Connections { target: nap.item; ignoreUnknownSignals: true; function onSleeping() { root.clearPassword(); root.awake = false } }
    }
    Boton {
        text: "Suspender"
        visible: nap.status === Loader.Ready && nap.item.can
        opacity: card.opacity
        enabled: root.awake
        anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: root.low ? 18 : 32 }
        onClicked: nap.item.sleep()
    }
    Component.onCompleted: password.forceActiveFocus()
}
