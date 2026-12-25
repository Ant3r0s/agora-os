import QtQuick

Column {
    id: when
    property bool low: false
    Text {
        id: clock
        color: "white"
        font { family: "Adwaita Sans"; pixelSize: when.low ? 64 : 92; weight: Font.DemiBold }
        style: Text.Raised; styleColor: "#40001018"
    }
    Text {
        id: day
        color: "white"
        font { family: "Adwaita Sans"; pixelSize: when.low ? 18 : 23; weight: Font.Medium }
        style: Text.Raised; styleColor: "#60001018"
    }
    Timer {
        interval: 1000; running: when.visible; repeat: true; triggeredOnStart: true
        onTriggered: {
            const now = new Date()
            clock.text = now.toLocaleTimeString(Qt.locale("es_ES"), "HH:mm")
            day.text = now.toLocaleDateString(Qt.locale("es_ES"), "dddd, d 'de' MMMM")
        }
    }
}
