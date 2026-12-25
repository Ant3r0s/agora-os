import QtQuick
import org.kde.plasma.private.sessions

// Aparte a propósito: si Plasma cambia esto, falta el botón de suspender, pero se puede seguir entrando.
Item {
    readonly property bool can: session.canSuspend
    signal sleeping()
    function sleep() { session.suspend() }
    SessionManagement { id: session; onAboutToSuspend: sleeping() }
}
