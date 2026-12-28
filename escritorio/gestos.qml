// Los gestos del panel táctil: la pantalla sigue a los dedos.
// Tres dedos arriba, tus ventanas vuelan a una mesa de vidrio; abajo, el escritorio; a los lados, otro espacio; pellizcar, las zonas.
// Vive en KWin, como vistas.qml: solo él oye el panel y puede enseñar una ventana en directo.
import QtQuick
import QtQuick.Window as Qt6
import org.kde.kwin

QtObject {
    id: root
    property bool night: false
    property var known: ({})
    property var area: Qt.rect(0, 0, 1, 1)
    property var rows: []
    property real lift: 0                              // 0, cada ventana en su sitio; 1, todas en la mesa
    property bool open: false
    property bool held: false                          // hay dedos llevándolo
    property int side: 0                               // -1 izquierda, 1 derecha
    property real pushed: 0
    property real sideAt: 0
    readonly property color ink: night ? '#f6f4ee' : '#10262d'

    function screen() {
        const s = Workspace.screenAt(Workspace.cursorPos) || Workspace.activeScreen
        area = s.geometry
    }
    function gather() {
        screen()
        const out = [], all = Workspace.stackingOrder
        for (let k = 0; k < all.length; k++) {
            const w = all[k]
            if (w.normalWindow && !w.skipSwitcher && !w.deleted) out.push(w)
        }
        out.reverse()
        rows = out.slice(0, 24)
        ask.call()
    }
    function pull(what, p) {
        p = Math.max(0, Math.min(1, p))
        if (p <= 0) return
        if (what === 'arriba') {
            if (open) return
            if (!held) { gather(); held = true }
            lift = p
        } else if (what === 'abajo') {
            if (!open) return
            held = true
            lift = 1 - p
        } else if (!open) {
            if (!pushed) screen()
            side = what === 'derecha' ? 1 : -1
            sideAt = Date.now()
            pushed = p
        }
    }
    function done(what) {
        held = false
        if (what === 'arriba') { if (!open && !rows.length) gather(); open = rows.length > 0; lift = open ? 1 : 0; if (!open) tell('Utensilio', 'despeja') }
        else if (what === 'abajo') { if (open) shut(); else tell('Utensilio', 'despeja') }
        else if (what === 'zonas') { if (open) shut(); tell('Utensilio', 'zonas') }
        else { sideAt = Date.now(); pushed = 0; if (!open) tell('Utensilio', what === 'derecha' ? 'espacio:1' : 'espacio:-1') }
    }
    function drop(what) {
        held = false
        pushed = 0
        lift = open ? 1 : 0
    }
    function shut() { held = false; open = false; lift = 0 }
    function pick(w) {
        // La elegida vuelve a su sitio volando, y las demás se quedan donde estaban.
        tell('Traer', String(w.internalId))
        shut()
    }
    function tell(method, what) { act.method = method; act.arguments = [what]; act.call() }
    function hush(w) {
        if (w && !String(w.resourceClass) && ['nimbo-vista', 'nimbo-rotulo'].includes(String(w.caption))) { w.skipTaskbar = true; w.skipPager = true; w.skipSwitcher = true }
        else if (open) gather()
    }
    function left(w) { if (rows.includes(w)) { rows = rows.filter(x => x !== w); if (open && !rows.length) shut() } }
    // KWin cambia además de escritorio con los mismos dedos. En Ágora las ventanas están en todos, así que se le devuelve al suyo.
    function back(old) { if (old && Date.now() - sideAt < 900) Qt.callLater(() => { sideAt = 0; Workspace.currentDesktop = old }) }

    Behavior on lift { enabled: !root.held; NumberAnimation { duration: 210; easing.type: Easing.OutCubic } }
    Behavior on pushed { enabled: root.pushed > 0 || !root.held; NumberAnimation { duration: 90 } }

    Component.onCompleted: {
        Workspace.windowAdded.connect(hush)
        Workspace.windowRemoved.connect(left)
        Workspace.currentDesktopChanged.connect(back)
    }
    Component.onDestruction: {                         // al cambiar de versión: si no, la vieja seguiría oyendo
        Workspace.windowAdded.disconnect(hush)
        Workspace.windowRemoved.disconnect(left)
        Workspace.currentDesktopChanged.disconnect(back)
    }

    readonly property QtObject call1: DBusCall {
        id: ask
        service: 'org.nimbo.Centro'; path: '/Centro'; dbusInterface: 'org.nimbo.Centro'; method: 'Cambiar'
        onFinished: (value) => {
            if (!value || !value.length || !value[0]) return
            const m = JSON.parse(value[0])
            root.night = !!m.noche
            root.known = m.ventanas
        }
    }
    readonly property QtObject call2: DBusCall { id: act; service: 'org.nimbo.Centro'; path: '/Centro'; dbusInterface: 'org.nimbo.Centro' }

    readonly property QtObject g1: SwipeGestureHandler {
        direction: SwipeGestureHandler.Direction.Up; fingerCount: 3
        onProgressChanged: root.pull('arriba', progress); onActivated: root.done('arriba'); onCancelled: root.drop('arriba')
    }
    readonly property QtObject g2: SwipeGestureHandler {
        direction: SwipeGestureHandler.Direction.Down; fingerCount: 3
        onProgressChanged: root.pull('abajo', progress); onActivated: root.done('abajo'); onCancelled: root.drop('abajo')
    }
    // Los dedos hacia la izquierda traen lo que hay a la derecha, como al pasar una hoja.
    readonly property QtObject g3: SwipeGestureHandler {
        direction: SwipeGestureHandler.Direction.Left; fingerCount: 3
        onProgressChanged: root.pull('derecha', progress); onActivated: root.done('derecha'); onCancelled: root.drop('derecha')
    }
    readonly property QtObject g4: SwipeGestureHandler {
        direction: SwipeGestureHandler.Direction.Right; fingerCount: 3
        onProgressChanged: root.pull('izquierda', progress); onActivated: root.done('izquierda'); onCancelled: root.drop('izquierda')
    }
    readonly property QtObject g5: PinchGestureHandler {
        direction: PinchGestureHandler.Direction.Contracting; fingerCount: 3
        onActivated: root.done('zonas')
    }

    readonly property QtObject table: Qt6.Window {
        id: board
        title: 'nimbo-vista'
        flags: Qt.BypassWindowManagerHint | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
        color: 'transparent'
        visible: root.lift > .004 && root.rows.length > 0
        x: root.area.x; y: root.area.y; width: root.area.width; height: root.area.height
        readonly property int many: Math.max(1, root.rows.length)
        readonly property int across: {
            let best = 1, size = 0
            for (let c = 1; c <= many; c++) {
                const s = Math.min((width - 80) / c, (height - 110) / Math.ceil(many / c) / .66)
                if (s > size + .5) { size = s; best = c }
            }
            return best
        }
        readonly property int lines: Math.ceil(many / across)
        readonly property real cellW: Math.min((width - 80) / across, 560)
        readonly property real cellH: Math.min((height - 110) / lines, 400)

        Item {
            anchors.fill: parent
            opacity: Math.min(1, root.lift * 1.25)
            Canvas {                                   // el vidrio de la mesa, con su plomo: se pinta una vez
                id: glass
                anchors.fill: parent
                readonly property string key: root.night + ' ' + width
                onKeyChanged: requestPaint()
                onPaint: {
                    const c = getContext('2d'), W = width, H = height
                    const tones = root.night ? ['#163846', '#12303f', '#1c3a55', '#241f4a', '#0f2a36', '#1a3f48'] : ['#eaf5f4', '#dcedf0', '#f3efe2', '#d3e6f3', '#e9e4f3', '#e2f1ea']
                    c.fillStyle = tones[0]; c.fillRect(0, 0, W, H)
                    const nx = 6, ny = 4, at = (i, j) => [i / nx * W + ((i > 0 && i < nx) ? Math.sin(i * 12.9 + j * 78.2) * W * .055 : 0), j / ny * H + ((j > 0 && j < ny) ? Math.cos(i * 39.3 + j * 11.1) * H * .075 : 0)]
                    let k = 0
                    for (let i = 0; i < nx; i++) for (let j = 0; j < ny; j++) {
                        const a = at(i, j), b = at(i + 1, j), d = at(i, j + 1), e = at(i + 1, j + 1)
                        for (const t of (i + j) % 2 ? [[a, b, d], [b, e, d]] : [[a, b, e], [a, e, d]]) {
                            c.beginPath(); c.moveTo(t[0][0], t[0][1]); c.lineTo(t[1][0], t[1][1]); c.lineTo(t[2][0], t[2][1]); c.closePath()
                            c.fillStyle = tones[(k * 5 + i + j * 2) % tones.length]; c.fill()
                            c.lineWidth = 1.4; c.strokeStyle = root.night ? 'rgba(190,233,255,.13)' : 'rgba(255,255,255,.85)'; c.stroke()
                            k++
                        }
                    }
                }
            }
        }
        MouseArea { anchors.fill: parent; enabled: root.open; onClicked: root.shut() }

        Repeater {
            model: root.rows
            Item {
                id: card
                required property var modelData
                required property int index
                readonly property var info: modelData ? root.known[String(modelData.internalId)] || ({}) : ({})
                readonly property color tone: info.color || '#5ab8f0'
                readonly property bool here: modelData && !modelData.minimized && modelData.x + modelData.width > root.area.x && modelData.x < root.area.x + root.area.width && modelData.y + modelData.height > root.area.y && modelData.y < root.area.y + root.area.height
                readonly property int row: Math.floor(index / board.across)
                readonly property int inRow: Math.min(board.across, board.many - row * board.across)
                readonly property real shape: modelData && modelData.width > 0 && modelData.height > 0 ? modelData.width / modelData.height : 1.6
                // Su hueco en la mesa.
                readonly property real toW: Math.min(board.cellW - 28, (board.cellH - 58) * shape)
                readonly property real toH: toW / shape
                readonly property real toX: (board.width - inRow * board.cellW) / 2 + (index % board.across) * board.cellW + (board.cellW - toW) / 2
                readonly property real toY: 40 + (board.height - 80 - board.lines * board.cellH) / 2 + row * board.cellH + (board.cellH - 40 - toH) / 2
                readonly property real t: here ? root.lift : 1
                z: board.many - index
                opacity: here ? 1 : root.lift
                x: here ? (modelData.x - root.area.x) * (1 - t) + toX * t : toX
                y: here ? (modelData.y - root.area.y) * (1 - t) + toY * t : toY + 40 * (1 - root.lift)
                width: here ? modelData.width * (1 - t) + toW * t : toW
                height: here ? modelData.height * (1 - t) + toH * t : toH
                Rectangle {
                    anchors { fill: parent; margins: -7 }
                    radius: 16; opacity: root.lift
                    color: hand.containsMouse ? Qt.rgba(card.tone.r, card.tone.g, card.tone.b, .5) : (root.night ? '#26ffffff' : '#8cffffff')
                    border { width: hand.containsMouse ? 2.5 : 1; color: hand.containsMouse ? card.tone : (root.night ? '#40ffffff' : '#c0ffffff') }
                }
                WindowThumbnail { anchors.fill: parent; client: card.modelData }
                Rectangle {
                    anchors { horizontalCenter: parent.horizontalCenter; top: parent.bottom; topMargin: 12 }
                    height: 28; radius: 14; opacity: Math.max(0, root.lift * 2 - 1)
                    width: Math.min(board.cellW - 30, says.implicitWidth + 46)
                    color: root.night ? '#d9102b38' : '#e6ffffff'
                    border { width: 1; color: card.tone }
                    Image { x: 7; y: 4; width: 20; height: 20; sourceSize { width: 40; height: 40 } source: card.info.icono || '' }
                    Text {
                        id: says
                        x: 32; width: parent.width - 44; height: parent.height; verticalAlignment: Text.AlignVCenter
                        text: card.modelData ? card.modelData.caption : ''; textFormat: Text.PlainText; elide: Text.ElideRight
                        color: root.ink; font { pixelSize: 12; weight: Font.DemiBold }
                    }
                }
                MouseArea { id: hand; anchors { fill: parent; margins: -7 } enabled: root.open; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.pick(card.modelData) }
                Rectangle {
                    x: parent.width - 16; y: -10; width: 26; height: 26; radius: 13
                    visible: root.open && (hand.containsMouse || close.containsMouse)
                    color: close.containsMouse ? '#ee4438' : (root.night ? '#e6102b38' : '#f2ffffff')
                    border { width: 1; color: card.tone }
                    Text { anchors.centerIn: parent; text: '✕'; color: close.containsMouse ? 'white' : root.ink; font.pixelSize: 12 }
                    MouseArea { id: close; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.tell('Cerrar', String(card.modelData.internalId)) }
                }
            }
        }
    }

    // Al ir hacia un lado, un cristal asoma por ese borde y crece con los dedos.
    readonly property QtObject crystal: Qt6.Window {
        title: 'nimbo-rotulo'
        flags: Qt.BypassWindowManagerHint | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
        color: 'transparent'
        visible: root.pushed > .02
        width: 120; height: 120
        x: root.side > 0 ? root.area.x + root.area.width - 120 : root.area.x
        y: root.area.y + Math.round((root.area.height - 120) / 2)
        Rectangle {
            readonly property real p: root.pushed
            width: 76; height: 76; radius: 38; y: 22
            x: root.side > 0 ? 120 - 92 * p : 92 * p - 76
            opacity: .35 + .65 * p; scale: .6 + .4 * p
            gradient: Gradient {
                GradientStop { position: 0; color: root.pushed > .98 ? '#5ab8f0' : (root.night ? '#f21c4256' : '#f2f6faf7') }
                GradientStop { position: 1; color: root.pushed > .98 ? '#9b6be0' : (root.night ? '#f20c2230' : '#f2d6e8ee') }
            }
            border { width: 1.5; color: root.night ? '#99bfe9ff' : '#ccffffff' }
            Text { anchors.centerIn: parent; text: root.side > 0 ? '›' : '‹'; color: parent.p > .98 ? 'white' : root.ink; font { pixelSize: 44; weight: Font.DemiBold } }
        }
    }
}
