"""Efectos dinámicos de ratón para AgoraIA: las tarjetas de cristal se elevan al pasar por encima.

Un único filtro de eventos global (instalado sobre la QApplication) atiende a cualquier tarjeta
con los objectName de LIFT, también a las que se crean después. Anima una sombra para dar
sensación de profundidad y de cristal flotante, sin tocar el layout ni repintar toda la pantalla.
"""
from PyQt6.QtCore import QAbstractAnimation, QEvent, QObject, QPropertyAnimation, QEasingCurve
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QGraphicsDropShadowEffect, QWidget

LIFT = {'habitatTile', 'habitatGlass', 'card'}


class _Hover(QObject):
    def eventFilter(self, obj, event):
        kind = event.type()
        if kind == QEvent.Type.Enter or kind == QEvent.Type.Leave:
            if isinstance(obj, QWidget) and obj.objectName() in LIFT:
                self._lift(obj, kind == QEvent.Type.Enter)
        return False

    @staticmethod
    def _lift(widget, raise_up):
        effect = widget.graphicsEffect()
        if not isinstance(effect, QGraphicsDropShadowEffect):
            effect = QGraphicsDropShadowEffect(widget)
            effect.setColor(QColor(0, 0, 0, 150))
            effect.setXOffset(0)
            effect.setBlurRadius(0)
            effect.setYOffset(1)
            widget.setGraphicsEffect(effect)
        blur = QPropertyAnimation(effect, b'blurRadius', widget)
        blur.setDuration(150)
        blur.setEasingCurve(QEasingCurve.Type.OutCubic)
        blur.setEndValue(26.0 if raise_up else 0.0)
        drop = QPropertyAnimation(effect, b'yOffset', widget)
        drop.setDuration(150)
        drop.setEasingCurve(QEasingCurve.Type.OutCubic)
        drop.setEndValue(8.0 if raise_up else 1.0)
        for animation in (blur, drop):
            animation.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)


_filter = None


def install(app):
    """Engancha el efecto a la aplicación. Idempotente."""
    global _filter
    if _filter is None:
        _filter = _Hover(app)
        app.installEventFilter(_filter)
    return _filter
