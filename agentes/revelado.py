"""Aparecer y ocultarse hacia la posición actual de la mascota, para cualquier ventana de Nimbo."""
import json
import time
from pathlib import Path

from PyQt6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, QRect, QTimer, Qt
from PyQt6.QtWidgets import QApplication

MASCOT_POS = Path.home() / ".local/state/nimbo/posicion.json"


def mascot_point():
    try:
        data = json.loads(MASCOT_POS.read_text())
        if time.time() - data.get("t", 0) > 6:
            return None
        return int(data["x"]), int(data["y"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def install(window, minimizable=True, center=True):
    """Añade reveal()/conceal() a una ventana ya construida. minimizable=True intercepta
    el minimizado para ocultarla hacia la mascota en vez de minimizarla de verdad.
    center=False conserva la posición y el tamaño ya fijados por la propia ventana (p. ej.
    un menú ya anclado a un sitio concreto) en vez de centrarla según el tamaño natural."""
    window.base_size = window.size()
    window.animating = False
    window.concealing = False
    window.anim = None
    fixed_target = QRect(window.geometry())
    window.setMinimumSize(1, 1)
    previous_resize = window.resizeEvent
    previous_change = window.changeEvent

    def target_rect():
        if not center:
            return fixed_target
        size = window.base_size
        point = mascot_point()
        screen = (QApplication.screenAt(QPoint(*point)) if point else None) or window.screen() or QApplication.primaryScreen()
        area = screen.availableGeometry()
        x = area.x() + (area.width() - size.width()) // 2
        y = area.y() + (area.height() - size.height()) // 2
        return QRect(x, y, size.width(), size.height())

    def animate(start, end, grow, on_finished=None):
        if window.anim is not None:
            try:
                window.anim.stop()
            except RuntimeError:
                pass
        anim = QPropertyAnimation(window, b"geometry")
        anim.setDuration(220)
        anim.setStartValue(start)
        anim.setEndValue(end)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic if grow else QEasingCurve.Type.InCubic)

        def done():
            window.anim = None
            if on_finished:
                on_finished()

        anim.finished.connect(done)
        window.anim = anim
        anim.start()

    def reveal():
        target = target_rect()
        point = mascot_point()
        hidden = not window.isVisible() or window.isMinimized()
        if point and hidden:
            window.animating = True
            small = QRect(point[0]-14, point[1]-14, 28, 28)
            window.setGeometry(small)
            window.showNormal()
            animate(small, target, grow=True, on_finished=finish_reveal)
        elif hidden:
            window.setGeometry(target)
            window.showNormal()
        window.raise_()
        window.activateWindow()

    def finish_reveal():
        QTimer.singleShot(50, lambda: setattr(window, "animating", False))

    def conceal():
        if window.concealing:
            return
        window.concealing = True
        window.animating = True
        point = mascot_point()
        if point:
            end = QRect(point[0]-14, point[1]-14, 28, 28)
            animate(QRect(window.geometry()), end, grow=False, on_finished=finish_conceal)
        else:
            finish_conceal()

    def finish_conceal():
        window.concealing = False
        window.hide()
        QTimer.singleShot(50, lambda: setattr(window, "animating", False))

    def resizeEvent(event):
        previous_resize(event)
        if not window.animating:
            window.base_size = window.size()

    def changeEvent(event):
        previous_change(event)
        if (minimizable and event.type() == event.Type.WindowStateChange
                and window.isMinimized() and not window.concealing):
            window.setWindowState(window.windowState() & ~Qt.WindowState.WindowMinimized)
            conceal()

    window.target_rect = target_rect
    window.animate = animate
    window.reveal = reveal
    window.conceal = conceal
    window.resizeEvent = resizeEvent
    window.changeEvent = changeEvent
    return window
