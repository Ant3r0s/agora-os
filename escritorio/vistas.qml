// Lo que sale por encima de las ventanas: la vista previa de la barra y el nombre de cada botón.
// Vive en KWin porque solo él puede enseñar una ventana en directo, también minimizada. Lo que toca se lo cuenta Ágora (vistas.py).
import QtQuick
import QtQuick.Window as Qt6
import org.kde.kwin

QtObject {                                             // sin dibujo propio: con un Item, Qt esperaría a que él tuviera ventana
    id: root
    property var now: ({ clase: 'nada' })
    property var tag: ({ clase: 'nada' })
    property int seen: 0
    property bool night: false
    readonly property color ink: night ? '#f6f4ee' : '#10262d'

    function find(id) {
        const all = Workspace.windows
        for (let k = 0; k < all.length; k++)
            if (String(all[k].internalId) === id) return all[k]
        return null
    }
    function heard(text) {
        if (!text) return
        const m = JSON.parse(text)
        seen = m.n
        night = !!m.noche
        if (m.clase === 'rotulo') tag = m
        else tag = { clase: 'nada' }
        now = m.clase === 'vista' ? m : { clase: 'nada' }
    }
    function order(name, id) { act.method = name; act.arguments = [id]; act.call(); now = { clase: 'nada' } }

    readonly property QtObject part1: DBusCall {
        id: ask
        service: 'org.nimbo.Centro'; path: '/Centro'; dbusInterface: 'org.nimbo.Centro'; method: 'Vista'
        arguments: [root.seen]
        onFinished: (value) => { Qt.callLater(() => ask.call()); root.heard(value && value.length ? value[0] : '') }
        onFailed: { root.now = { clase: 'nada' }; root.tag = { clase: 'nada' } }          // Ágora se ha ido: al volver, coloca la pieza otra vez
    }
    readonly property QtObject part2: DBusCall { id: mouse; service: 'org.nimbo.Centro'; path: '/Centro'; dbusInterface: 'org.nimbo.Centro'; method: 'VistaRaton' }
    readonly property QtObject part3: DBusCall { id: act; service: 'org.nimbo.Centro'; path: '/Centro'; dbusInterface: 'org.nimbo.Centro' }
    // Para KWin son ventanas como otra cualquiera: sin esto, Ágora tomaría la vista por una aplicación recién abierta.
    function hush(w) {
        if (w && !String(w.resourceClass) && ['nimbo-vista', 'nimbo-rotulo'].includes(String(w.caption))) { w.skipTaskbar = true; w.skipPager = true; w.skipSwitcher = true }
    }
    Component.onCompleted: ask.call()
    // Connections y no connect(): al cambiar de versión se suelta sola
    readonly property QtObject ears: Connections { target: Workspace; function onWindowAdded(w) { root.hush(w) } }

    readonly property QtObject part4: Qt6.Window {
        id: board
        title: 'nimbo-vista'
        flags: Qt.BypassWindowManagerHint | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
        color: 'transparent'
        // Los tamaños se calculan aquí: lo que coloca solo QML no se mide hasta que la ventana ya se ve.
        readonly property int many: (root.now.filas || []).length
        readonly property real side: root.now.lado || 230
        readonly property real tall: 28 + Math.round(side * .62)
        visible: root.now.clase === 'vista' && many > 0
        width: many * (side + 8) + 12
        height: tall + 20
        x: root.now.caja ? Math.round(Math.max(root.now.caja[0] + 6, Math.min(root.now.x - width / 2, root.now.caja[0] + root.now.caja[2] - width - 6))) : 0
        y: root.now.caja ? Math.round(root.now.y - height) : 0
        Rectangle {
            width: board.width; height: board.height
            radius: 20
            gradient: Gradient {
                GradientStop { position: 0; color: root.night ? '#f2183a4a' : '#f4f6faf7' }
                GradientStop { position: 1; color: root.night ? '#f20c2230' : '#f4deecec' }
            }
            border { width: 1.5; color: root.now.color || '#8ad3d8' }
            HoverHandler { onHoveredChanged: { mouse.arguments = [hovered]; mouse.call() } }
            Item {
                x: 10; y: 10
                Repeater {
                    model: root.now.filas || []
                    Item {
                        id: card
                        required property var modelData
                        required property int index
                        readonly property var win: root.find(modelData.id)
                        readonly property real shape: win && win.width > 0 && win.height > 0 ? win.width / win.height : 1.6
                        x: index * (board.side + 8)
                        width: board.side; height: board.tall
                        Rectangle { anchors.fill: parent; radius: 12; color: hand.containsMouse ? (root.night ? '#33ffffff' : '#99ffffff') : (root.night ? '#14ffffff' : '#55ffffff') }
                        Text {
                            x: 10; y: 6; width: parent.width - 42
                            text: card.modelData.titulo; textFormat: Text.PlainText; elide: Text.ElideRight
                            color: root.ink; font { pixelSize: 12; weight: Font.DemiBold }
                        }
                        Item {
                            x: 6; y: 28; width: parent.width - 12; height: parent.height - 34
                            clip: true
                            WindowThumbnail {
                                anchors.centerIn: parent
                                width: Math.min(parent.width, parent.height * card.shape); height: width / card.shape
                                wId: card.win ? card.win.internalId : ''
                                opacity: card.modelData.baja ? .72 : 1
                            }
                            Rectangle {
                                visible: card.modelData.baja
                                anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 6 }
                                width: low.width + 18; height: 20; radius: 10; color: root.night ? '#dd0c2230' : '#eeffffff'
                                Text { id: low; anchors.centerIn: parent; text: 'Minimizada'; color: root.ink; font.pixelSize: 11 }
                            }
                        }
                        MouseArea { id: hand; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.order('Traer', card.modelData.id) }
                        Rectangle {
                            x: parent.width - 28; y: 4; width: 22; height: 22; radius: 11
                            color: shut.containsMouse ? '#ee4438' : 'transparent'
                            Text { anchors.centerIn: parent; text: '✕'; color: shut.containsMouse ? 'white' : root.ink; font.pixelSize: 12 }
                            MouseArea { id: shut; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.order('Cerrar', card.modelData.id) }
                        }
                    }
                }
            }
        }
    }

    readonly property QtObject part5: Qt6.Window {
        id: plate
        title: 'nimbo-rotulo'
        flags: Qt.BypassWindowManagerHint | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
        color: 'transparent'
        visible: root.tag.clase === 'rotulo'
        width: said.width + 24
        height: said.height + 14
        x: root.tag.caja ? Math.round(Math.max(root.tag.caja[0] + 4, Math.min(root.tag.x - width / 2, root.tag.caja[0] + root.tag.caja[2] - width - 4))) : 0
        y: root.tag.caja ? Math.round(root.tag.y) : 0
        Rectangle {
            width: plate.width; height: plate.height
            radius: 12
            color: root.night ? '#f40c2230' : '#f8ffffff'
            border { width: 1.2; color: '#8ad3d8' }
            Text {
                id: said
                anchors.centerIn: parent
                width: Math.min(implicitWidth, 320)
                text: root.tag.texto || ''; textFormat: Text.PlainText; wrapMode: Text.Wrap
                color: root.ink; font { pixelSize: 12; weight: Font.Medium }
            }
        }
    }
}
