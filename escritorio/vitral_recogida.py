"""Las dos barras de arriba, recogidas: se extienden al tocarlas y se recogen solas al rato o al tocar fuera."""
from PyQt6.QtCore import QEasingCurve, QEvent, QObject, QPoint, QPropertyAnimation, QRect, Qt, QTimer
from PyQt6.QtWidgets import QApplication

FREE, STAY = 16777215, 6                                 # segundos sin el ratón encima


class Recogida(QObject):
    """`bar` es la barra entera; `inner`, lo que se esconde."""

    def __init__(self, bar, inner):
        super().__init__(bar)
        self.bar, self.inner, self.open, self.away = bar, inner, False, 0
        inner.hide()
        self.clock = QTimer(self, interval=500)
        self.clock.timeout.connect(self.look)
        self.move = QPropertyAnimation(inner, b'maximumWidth', self)
        self.move.setDuration(190)
        self.move.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.move.finished.connect(self.done)

    def toggle(self, on=None):
        on = not self.open if on is None else on
        if on == self.open:
            self.away = 0
            return
        self.open, self.away = on, 0
        wide = self.inner.width() if self.inner.isVisible() else 0
        app = QApplication.instance()
        if on:
            self.inner.setMaximumWidth(wide)
            self.inner.show()
            self.clock.start()
            app.installEventFilter(self)
        else:
            self.clock.stop()
            app.removeEventFilter(self)
        self.move.stop()
        self.move.setStartValue(wide)
        self.move.setEndValue(self.inner.layout().sizeHint().width() if on else 0)
        self.move.start()

    def done(self):
        if not self.open:
            self.inner.hide()
        self.inner.setMaximumWidth(FREE)

    def busy(self):
        return self.bar.underMouse() or QApplication.activePopupWidget() is not None

    def look(self):
        self.away = 0 if self.busy() else self.away + .5
        if self.away >= STAY:
            self.toggle(False)

    def eventFilter(self, _obj, event):
        kind = event.type()
        if kind == QEvent.Type.MouseButtonPress and QApplication.activePopupWidget() is None:
            here = QRect(self.bar.mapToGlobal(QPoint(0, 0)), self.bar.size())
            if not here.contains(event.globalPosition().toPoint()):
                QTimer.singleShot(0, lambda: self.toggle(False))
        elif kind == QEvent.Type.ApplicationStateChange and QApplication.applicationState() != Qt.ApplicationState.ApplicationActive:
            QTimer.singleShot(200, lambda: self.busy() or self.toggle(False))     # has tocado la ventana de otro programa
        return False
