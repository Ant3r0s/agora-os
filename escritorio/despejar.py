"""La pantalla que no usas se queda limpia: la barra baja y las dos esquinas se van. Vuelven en cuanto llevas allí el ratón.

KWin (espacios.js) dice en qué pantalla está el ratón. La que lo tiene no se despeja nunca.
"""
import json
import time
from pathlib import Path

from PyQt6.QtCore import QAbstractAnimation, QPoint, QVariantAnimation

CONF, WAITS = Path.home() / '.config/nimbo/despejar.json', (15, 30, 60, 120)


def settings(**changes):
    now = {'activo': True, 'segundos': 30}
    try:
        now |= {k: v for k, v in json.loads(CONF.read_text()).items() if k in now and type(v) is type(now[k])}
    except (OSError, ValueError, AttributeError):
        pass
    now['segundos'] = min(600, max(5, now['segundos']))
    if changes:
        from nimbo_permisos import _atomic
        now |= changes
        CONF.parent.mkdir(parents=True, exist_ok=True)
        _atomic(CONF, now)
    return now


class Vigia:
    """Uno para todo Ágora: cuándo se usó cada pantalla."""

    def __init__(self, hub):
        self.hub, self.here, self.used = hub, '', {}

    def tread(self, name):
        """El ratón está en esa pantalla."""
        self.here = name
        self.use(name)

    def use(self, name):
        self.used[name] = time.monotonic()
        for w in self.hub.windows:
            if w.output_name == name:
                w.clear_out(False)

    def look(self):
        """Una vez por segundo."""
        rows, now, conf = self.hub.windows, time.monotonic(), None
        if len(rows) < 2 or self.hub.locked:             # al enchufar la otra o desbloquear se empieza a contar de cero
            self.used.clear()
            self.here = self.here if len(rows) > 1 else ''
        for w in rows:
            if len(rows) < 2 or self.hub.locked or not self.here:
                w.clear_out(False)
                continue
            if w.output_name == self.here:
                continue
            conf = conf or settings()
            if not conf['activo']:
                w.clear_out(False)
            elif now - self.used.setdefault(w.output_name, now) >= conf['segundos'] and w.can_clear():
                w.clear_out(True)


class Despeja:
    """Lo que hace cada pantalla: apartar la barra y las esquinas con su cristal, y traerlas."""
    cleared, leaving, away, aside = False, None, 0.0, None      # ya se han ido · animación en marcha · de 0 (en su sitio) a 1 (fuera) · su sitio

    def can_clear(self):
        """Nada a medias: ni un menú, ni un icono en la mano, ni la caja de pedir. Con una ventana encima ya no se ven."""
        from PyQt6.QtWidgets import QApplication
        native = self.hub.native
        front = native.clients.get(native.geometry.get(self.output_name, (None,))[0]) or {}
        return not (self.cleared or front.get('fullscreen') or QApplication.activePopupWidget() or self.dock.moving or self.pedir.isVisible() or self.covered())

    def clear_out(self, on):
        going = self.leaving is not None and self.leaving.endValue() == 1.0
        if on == (going if self.leaving is not None else self.cleared):
            return
        if self.leaving is not None:
            self.leaving.stop()
        else:
            if on:
                self.aside = {w: w.pos() for w in (self.pill, self.system_strip)}
            self.root.setEnabled(False)                  # mientras se mueven, el reloj no las devuelve a su sitio cada segundo
        self.cleared = False
        if not on:
            self.shift(self.away)
            for w in (self.pill, self.system_strip, self.dock):
                w.show()
        if self.glass.saving or not self.isVisible():
            self.leaving = None
            self.shift(1.0 if on else 0.0)
            return self.settled(on)
        move = self.leaving = QVariantAnimation(self)
        move.setStartValue(float(self.away))
        move.setEndValue(1.0 if on else 0.0)
        far = abs(self.away - (1.0 if on else 0.0))
        move.setDuration(max(80, round((620 if on else 340) * far)))
        from PyQt6.QtCore import QEasingCurve
        move.setEasingCurve(QEasingCurve.Type.InOutCubic if on else QEasingCurve.Type.OutCubic)
        move.valueChanged.connect(self.shift)
        move.finished.connect(lambda: self.leaving is move and self.settled(on))
        move.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)
        return None

    def shift(self, t):
        """La barra, hacia abajo; Ágora y la hora, cada una hacia su esquina. El cristal va pegado a ellas."""
        self.away = t
        for w, side in ((self.pill, -1), (self.system_strip, 1)):
            home = self.aside[w]
            far = home.x() + w.width() if side < 0 else self.width() - home.x()
            w.move(home + QPoint(round(side * (far + 40) * t), -round((home.y() + w.height() + 40) * t)))
        self.dock.sunk = round((self.dock.high + self.dock.over + 40) * t)
        self.dock.place()
        self.sync_glass()
        for name in ('cab', 'est', 'barra', 'bulto'):
            pane = self.glass.panes.get(name)
            if pane is not None:
                pane.now, pane.vel = list(pane.goal), [0.0] * 4
        self.glass.wake()

    def settled(self, on):
        self.leaving, self.cleared = None, on
        if on:
            for w in (self.pill, self.system_strip, self.dock):
                rule = w.sizePolicy()
                rule.setRetainSizeWhenHidden(True)       # su hueco se queda: el resto de la pantalla no se mueve
                w.setSizePolicy(rule)
                w.hide()
        self.root.setEnabled(True)
        self.root.activate()
        self.dock.place()
        self.sync_glass()
