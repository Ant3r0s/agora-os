"""Efectos dinámicos de ratón para Ágora OS: tarjetas, botones y la barra lateral se elevan al pasar por encima.

Un único filtro de eventos global (instalado sobre la QApplication) atiende a cualquier tarjeta
(por objectName), a cualquier botón y a la barra lateral, también a los que se crean después.
Anima una sombra para dar sensación de profundidad y de cristal flotante, sin tocar el layout
ni repintar toda la pantalla. Los botones se elevan más sutil que las tarjetas.
"""
from PyQt6.QtCore import QAbstractAnimation, QEvent, QObject, QPropertyAnimation, QEasingCurve
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QGraphicsDropShadowEffect, QWidget, QPushButton, QToolButton

# Tarjetas / superficies de cristal que se elevan con fuerza.
CARDS = {'card', 'habitatTile', 'habitatGlass', 'habitatPanel', 'habitatRail'}


class _Hover(QObject):
    def eventFilter(self, obj, event):
        kind = event.type()
        if kind == QEvent.Type.Enter or kind == QEvent.Type.Leave:
            up = kind == QEvent.Type.Enter
            if isinstance(obj, (QPushButton, QToolButton)) and obj.isEnabled():
                self._lift(obj, up, blur=15.0, drop=5.0, alpha=120)
            elif isinstance(obj, QWidget) and obj.objectName() in CARDS:
                self._lift(obj, up, blur=26.0, drop=8.0, alpha=150)
        return False

    @staticmethod
    def _lift(widget, raise_up, blur, drop, alpha):
        effect = widget.graphicsEffect()
        if not isinstance(effect, QGraphicsDropShadowEffect):
            effect = QGraphicsDropShadowEffect(widget)
            effect.setColor(QColor(0, 0, 0, alpha))
            effect.setXOffset(0)
            effect.setBlurRadius(0)
            effect.setYOffset(1)
            widget.setGraphicsEffect(effect)
        blur_anim = QPropertyAnimation(effect, b'blurRadius', widget)
        blur_anim.setDuration(150)
        blur_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        blur_anim.setEndValue(blur if raise_up else 0.0)
        drop_anim = QPropertyAnimation(effect, b'yOffset', widget)
        drop_anim.setDuration(150)
        drop_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        drop_anim.setEndValue(drop if raise_up else 1.0)
        if not raise_up:
            # Al salir, retira el efecto del todo: si se queda pegado, Qt oscurece
            # las superficies translúcidas (tarjetas de cristal) en reposo.
            def _clear(w=widget):
                if not w.underMouse():
                    w.setGraphicsEffect(None)
            drop_anim.finished.connect(_clear)
        for animation in (blur_anim, drop_anim):
            animation.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)


_filter = None


def install(app):
    """Engancha el efecto a la aplicación. Idempotente."""
    global _filter
    if _filter is None:
        _filter = _Hover(app)
        app.installEventFilter(_filter)
    return _filter
