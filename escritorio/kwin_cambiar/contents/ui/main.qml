// Alt+Tab de Ágora: tus ventanas en miniatura, también las minimizadas, cada una con el color de su programa.
// El teclado lo lleva KWin; esto solo es el dibujo. Los colores y los iconos se los da Ágora: si no contesta, sale igual.
import QtQuick
import QtQuick.Window
import QtQml
import org.kde.kwin as KWin
import org.kde.kirigami as Kirigami

KWin.TabBoxSwitcher {
    id: tabBox
    property bool night: false
    property var known: ({})
    onVisibleChanged: if (visible) ask.call()

    readonly property QtObject ask_: KWin.DBusCall {
        id: ask
        service: 'org.nimbo.Centro'; path: '/Centro'; dbusInterface: 'org.nimbo.Centro'; method: 'Cambiar'
        onFinished: (value) => {
            if (!value || !value.length || !value[0]) return
            const m = JSON.parse(value[0])
            tabBox.night = !!m.noche
            tabBox.known = m.ventanas
        }
    }

    Instantiator {
        active: tabBox.visible
        delegate: Window {
            id: board
            readonly property rect area: tabBox.screenGeometry
            readonly property int many: grid.count
            // Las filas que hagan falta para que las miniaturas no bajen de un tamaño que se distinga.
            readonly property int across: {
                let best = 1, size = 0
                for (let c = 1; c <= Math.max(1, many); c++) {
                    const rows = Math.ceil(many / c)
                    const s = Math.min(280, (area.width * .92 - 28) / c - 10, ((area.height * .8 - 28) / rows - 52) / .62)
                    if (s > size + .5) { size = s; best = c }
                }
                return best
            }
            readonly property real side: Math.floor(Math.max(96, Math.min(280, (area.width * .92 - 28) / across - 10, ((area.height * .8 - 28) / Math.ceil(Math.max(1, many) / across) - 52) / .62)))
            readonly property color ink: tabBox.night ? '#f6f4ee' : '#10262d'
            title: 'nimbo-vista'
            flags: Qt.BypassWindowManagerHint | Qt.FramelessWindowHint
            color: 'transparent'
            visible: true
            width: Math.ceil(across * (side + 10) + 28)
            height: Math.ceil(Math.ceil(Math.max(1, many) / across) * (side * .62 + 52) + 28)
            x: Math.round(area.x + (area.width - width) / 2)
            y: Math.round(area.y + (area.height - height) / 2)

            Rectangle {
                width: board.width; height: board.height
                radius: 26
                gradient: Gradient {
                    GradientStop { position: 0; color: tabBox.night ? '#f2183a4a' : '#f2f6faf7' }
                    GradientStop { position: 1; color: tabBox.night ? '#f20c2230' : '#f2deecec' }
                }
                border { width: 1.5; color: tabBox.night ? '#66bfe9ff' : '#99ffffff' }

                GridView {
                    id: grid
                    x: 14; y: 14
                    width: board.width - 28; height: board.height - 28
                    cellWidth: board.side + 10; cellHeight: board.side * .62 + 52
                    interactive: false
                    focus: true
                    model: tabBox.model
                    currentIndex: tabBox.currentIndex
                    onCurrentIndexChanged: tabBox.currentIndex = currentIndex

                    delegate: Item {
                        id: card
                        required property int index
                        required property string caption
                        required property var windowId
                        required property var icon
                        required property bool minimized
                        readonly property bool on: index === tabBox.currentIndex
                        readonly property var info: tabBox.known[String(windowId)] || ({})
                        readonly property color tone: info.color || '#5ab8f0'
                        width: grid.cellWidth; height: grid.cellHeight
                        Rectangle {
                            x: 5; y: 5; width: board.side; height: parent.height - 10
                            radius: 18
                            color: card.on ? Qt.rgba(card.tone.r, card.tone.g, card.tone.b, tabBox.night ? .42 : .34) : (tabBox.night ? '#14ffffff' : '#55ffffff')
                            border { width: card.on ? 2.5 : 1; color: card.on ? card.tone : (tabBox.night ? '#22ffffff' : '#66ffffff') }
                            Item {
                                x: 8; y: 8; width: parent.width - 16; height: parent.height - 48
                                KWin.WindowThumbnail {
                                    anchors.fill: parent
                                    wId: card.windowId
                                    opacity: card.minimized ? .72 : 1
                                }
                            }
                            Image {
                                id: own
                                x: 10; y: parent.height - 34; width: 24; height: 24
                                sourceSize { width: 48; height: 48 }
                                source: card.info.icono || ''
                                visible: status === Image.Ready
                            }
                            Kirigami.Icon { x: 10; y: parent.height - 34; width: 24; height: 24; source: card.icon; visible: !own.visible }
                            Text {
                                x: 42; y: parent.height - 34; width: parent.width - 52; height: 24
                                verticalAlignment: Text.AlignVCenter
                                text: card.caption; textFormat: Text.PlainText; elide: Text.ElideRight
                                color: board.ink
                                font { pixelSize: 13; weight: card.on ? Font.Bold : Font.Medium }
                            }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: tabBox.model.activate(card.index) }
                        }
                    }
                }
                Text { anchors.centerIn: parent; visible: grid.count === 0; text: 'No hay ventanas abiertas'; color: board.ink; font { pixelSize: 14; weight: Font.DemiBold } }
            }
        }
        model: 1
    }
}
