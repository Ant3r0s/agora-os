"""El hueco entre las ventanas, la barra y las dos esquinas: cuanto más se acerca una ventana, más pequeñas se hacen.

Se guarda por pantalla, de 0 (como siempre) a 1 (lo más pequeñas que pueden ser). Sin ventanas a la vista, todo vuelve a su tamaño.
"""
import json
from pathlib import Path

CONF = Path.home() / '.config/nimbo/hueco.json'
STEPS = ((0.0, 'Como siempre'), (.5, 'Más pequeños'), (1.0, 'Lo más pequeños'))
_kept, _stamp = {}, None


def _read():
    """Ajustes es otro programa: si el archivo ha cambiado, se vuelve a leer."""
    global _kept, _stamp
    try:
        stamp = CONF.stat().st_mtime_ns
        if stamp != _stamp:
            _stamp, rows = stamp, json.loads(CONF.read_text())
            _kept = {str(k): (_part(v[0]), _part(v[1])) for k, v in rows.items()}
    except FileNotFoundError:
        if _stamp is not None:
            _kept, _stamp = {}, None
    except (OSError, ValueError, TypeError, AttributeError, KeyError, IndexError):
        pass
    return _kept


def _part(value):
    return min(1.0, max(0.0, float(value)))


def of(name):
    """(arriba, abajo) de esa pantalla."""
    rows = _read()
    return rows.get(name, rows.get('*', (0.0, 0.0)))


def hold(name, top, low):
    """Mientras se arrastra: vale ya, sin escribir en el disco."""
    _read()[name] = _part(top), _part(low)


def save():
    global _stamp
    from nimbo_permisos import _atomic
    CONF.parent.mkdir(parents=True, exist_ok=True)
    _atomic(CONF, {k: list(v) for k, v in _kept.items()})
    _stamp = CONF.stat().st_mtime_ns


def everywhere(value):
    """Lo mismo en todas las pantallas."""
    _read()
    _kept.clear()
    _kept['*'] = _part(value), _part(value)
    save()


def blend(a, b, t):
    return round(a + (b - a) * t)


def split(value, span, snap=7):
    """Lo que se ha llevado un borde, en puntos: (cuánto encogen la barra o las esquinas, cuánto se aparta la ventana)."""
    if abs(value) < snap:                                # se nota al pasar por su sitio de siempre
        return 0.0, 0
    if value < 0:
        return 0.0, round(-value)
    return (1.0 if value > span - 4 else value / span), 0


def spans(compact):
    """Los puntos que se ganan arriba y abajo con todo en pequeño."""
    top, low = (gaps(compact, t) for t in (0, 1))
    return top[0] - low[0], top[1] - low[1]


def gaps(compact, t):
    """(lo de arriba, lo de abajo) que no es para las ventanas."""
    margin, high, space = corner(compact, t)
    return margin + high + space, sum(bar(compact, t)[1:3]) + blend(10, 4, t)


def corner(compact, t):
    """(margen de arriba, alto de las esquinas, aire hasta la ventana)"""
    return blend(7 if compact else 10, 3, t), blend(36 if compact else 40, 22 if compact else 24, t), blend(12, 4, t)


def bar(compact, t):
    """(lado del icono, alto de la barra, sitio encima, lo que se separa del borde)"""
    a, b = ((36, 56, 20, 8), (20, 28, 4, 3)) if compact else ((44, 66, 26, 8), (24, 32, 5, 3))
    return tuple(blend(x, y, t) for x, y in zip(a, b))


class Hueco:
    """Lo que hace cada pantalla de Ágora."""
    slim = (0.0, 0.0)

    def near(self):
        view = self.pages.get('workspace')
        if view is None or self.city_mode or self.here() != 'workspace' or not view.shown():
            return 0.0, 0.0
        return of(self.output_name)

    def snug(self):
        """Pone la barra y las esquinas al tamaño que toca. Dice si ha cambiado algo."""
        want = self.near()
        if want == self.slim or not hasattr(self, 'orb'):
            return False
        before, self.slim = self.slim, want
        if before[0] != want[0]:
            self.shrink_corners(want[0])
        if before[1] != want[1]:
            self.dock.shrink(want[1])
        self.fit()
        self.root.activate()                             # ya: la ventana se coloca con las medidas nuevas
        return True

    def shrink_corners(self, t):
        high = corner(self.compact, t)[1]
        for w in (self.pill, self.system_strip):
            w.setFixedHeight(high)
        edge = self.system_strip.layout().contentsMargins()
        self.system_strip.layout().setContentsMargins(edge.left(), blend(3, 1, t), edge.right(), blend(3, 1, t))
        self.pill.layout().setContentsMargins(8, blend(2, 0, t), 10, blend(2, 0, t))
        self.seal.setFixedSize(min(32, high), min(32, high))
        self.piensa.setFixedHeight(min(28 if self.compact else 32, high - 4))
        level = round(t * 3)                             # la letra, a saltos: cambiar la hoja de estilo cuesta
        if level == getattr(self, 'letter', 0):
            return
        self.letter = level
        side = blend(8, 6, level / 3)
        small = f'padding:{blend(4, 0, level / 3)}px {side}px;font-size:{blend(12, 11, level / 3)}px;'
        self.pill.setStyleSheet(level and f'QLabel#marca{{font-size:{blend(16, 12, level / 3)}px;}}QPushButton#mini{{{small}}}QTabBar::tab{{padding:{blend(4, 1, level / 3)}px 8px;margin-top:0;margin-bottom:0;}}' or '')
        self.system_strip.setStyleSheet(level and f'QFrame#systembar QPushButton{{{small}}}' or '')
