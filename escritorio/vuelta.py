"""¿Seguimos donde lo dejaste? Al encender, las ventanas de la última vez en pequeño, cada una en su pantalla, y un botón para volver a ponerlas.

Nada se abre solo. La foto se hace cada pocos minutos con lo que ya cuentan los programas y se queda en este PC.
"""
import time

from PyQt6 import sip
from PyQt6.QtCore import QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QWidget

import mosaico
import nimbo_mesas as mesas
import nimbo_seguir as seguir
import vitral
import vitral_ciudad as ciudad
from vitral_iconos import app_icon
from vitral_piezas import button, label, plate, soft

HUES = ('#25c0c8', '#ff8f6b', '#f5b21d', '#9b6be0', '#1fbf83', '#5a8df0')
EVERY = 150                                              # segundos entre fotos


def offered():
    from vitral_escritorio import settings
    return settings().value('seguir', True, type=bool)


def offer(on):
    from vitral_escritorio import settings
    settings().setValue('seguir', bool(on))


# ---------- la foto ----------
class Fotografo:
    """Fotografía lo abierto cuando lleva un rato quieto. Mientras se monta algo, o con la sesión bloqueada, no."""

    def __init__(self, hub):
        self.hub, self.before, self.next = hub, None, time.monotonic() + 90

    def mark(self):
        n = self.hub.native
        return sorted((k, m.get('screen'), m.get('space')) for k, m in n.clients.items())

    def beat(self):
        """Lo llama Centro cada medio minuto."""
        now, hub = self.mark(), self.hub
        still, self.before = now == self.before, now
        if not still or time.monotonic() < self.next or not offered() or hub.locked or getattr(hub, 'sleeping', False) or getattr(hub, 'mounting', None):
            return
        self.next = time.monotonic() + EVERY
        import mesas_vista
        mesas_vista.photo(hub, seguir.keep_photo)


# ---------- volver a ponerlo ----------
def told():
    """Qué se abriría, en una frase, o ''."""
    from mesas_vista import app_label
    old = seguir.before()
    return mesas.told(old['foto'], app_label) if old else ''


def back(hub, tell):
    """Monta lo de la última vez. Lo que ya esté abierto no se duplica y no se cierra nada."""
    import mesas_vista
    old = seguir.before()
    if not old:
        return tell('No tengo guardado nada de la última vez.')
    return mesas_vista.mount_row(hub, {'id': 'ayer', 'nombre': 'Lo de la última vez', **old['foto']}, tell)


def rooms(foto):
    """[(pantalla, espacio, {clave: (x, y, w, h) de 0 a 1}, [apps que quedan detrás])]"""
    out, rows = [], {f'v{k}': r for k, r in enumerate(foto.get('ventanas') or [])}
    for place in sorted({(r['pantalla'], r['espacio']) for r in rows.values()}):
        here = [k for k, r in rows.items() if (r['pantalla'], r['espacio']) == place]
        slot = f'{place[0]}|{place[1]}'
        front = (foto.get('delante') or {}).get(slot)
        tree = mosaico.only((foto.get('reparto') or {}).get(slot), here) or (front if front in here else here[-1])
        shown = {tree: (0, 0, 1000, 1000)} if isinstance(tree, str) else mosaico.rects(tree, (0, 0, 1000, 1000), 0)
        out.append((*place, {k: tuple(v / 1000 for v in r) for k, r in shown.items()}, [k for k in here if k not in shown]))
    return out


class Mapita(QWidget):
    """Una pantalla en pequeño, con sus ventanas de vidrio."""

    def __init__(self, foto, room, name):
        super().__init__()
        self.rows, self.room, self.name = foto['ventanas'], room, name
        self.setFixedSize(168, 124)
        apps = [self.rows[int(k[1:])]['app'] for k in (*room[2], *room[3])]
        from mesas_vista import app_label
        self.setAccessibleName(f"{name}: {', '.join(app_label(a) or a for a in apps)}")
        self.setToolTip(self.accessibleName())

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        box = QRectF(1, 1, self.width() - 2, 94)
        plate(p, box, '#7cc4f0', 5, .25, radius=10)
        inner = box.adjusted(5, 5, -5, -5)
        for key, (x, y, w, h) in self.room[2].items():
            k = int(key[1:])
            r = QRectF(inner.x() + x * inner.width(), inner.y() + y * inner.height(), w * inner.width(), h * inner.height()).adjusted(1.5, 1.5, -1.5, -1.5)
            plate(p, r, HUES[k % 6], k * 17 + 3, 1.1, radius=7)
            side = round(max(14, min(30, r.width() - 8, r.height() - 8)))
            app_icon(self.rows[k]['app']).paint(p, round(r.center().x() - side / 2), round(r.center().y() - side / 2), side, side)
        for n, key in enumerate(self.room[3][:5]):       # las que quedan detrás asoman por la esquina
            app_icon(self.rows[int(key[1:])]['app']).paint(p, round(inner.right() - 20 - n * 17), round(inner.bottom() - 20), 18, 18)
        p.setPen(soft())
        p.setFont(ciudad.font(11, 500))
        p.drawText(QRectF(0, 100, self.width(), 20), Qt.AlignmentFlag.AlignCenter, self.name)


class Vuelta(QFrame):
    """La tarjeta de al encender. Se va sola a los dos minutos, o al abrir cualquier cosa."""

    def __init__(self, screen):
        super().__init__(screen)
        from utilidades_vista import resume, resume_rows
        self.screen_, card, old = screen, seguir.card(), seguir.before()
        self.setObjectName('vuelta')
        night = vitral.dark()
        self.setStyleSheet('#vuelta{background:%s;border:1px solid %s;border-radius:22px;}' % (('rgba(16,48,63,244)', 'rgba(255,255,255,70)') if night else ('rgba(244,250,250,246)', 'rgba(16,60,75,60)')))
        box = QVBoxLayout(self)
        box.setContentsMargins(22, 16, 22, 16)
        box.setSpacing(10)
        box.addWidget(label('¿Seguimos donde lo dejaste?', 'laminaTitulo', False))
        self.maps = []
        if old:
            found = rooms(old['foto'])
            many = len({r[0] for r in found}) > 1
            line = QHBoxLayout()
            line.setSpacing(10)
            for r in found[:3 if screen.compact else 5]:
                place = ('Portátil' if r[0].startswith('eDP') else 'Pantalla HDMI' if r[0].startswith('HDMI') else r[0]) if many else ''
                m = Mapita(old['foto'], r, ', '.join(x for x in (place, f'espacio {r[1] + 1}' if r[1] or not many else '') if x))
                self.maps.append(m)
                line.addWidget(m)
            line.addStretch()
            box.addLayout(line)
            box.addWidget(label(told() + '.', 'muted'))
        talks = [r for r in resume_rows(card) if r[0] != 'Aplicación' or not old]
        picked = [r for r in talks if r[0] == 'Aplicación'][:3] + [r for r in talks if r[0] == 'Conversación'][:2] + [r for r in talks if r[0] == 'Archivo'][:1]
        for kind, name, what in picked:
            b = button(f'{kind}: {name[:44]}', lambda w=what: (self.leave(), resume(screen, w)))
            b.setObjectName('mini')
            b.setStyleSheet('text-align:left;')
            box.addWidget(b)
        foot = QHBoxLayout()
        no = button('Empezar de cero', self.leave)
        no.setObjectName('mini')
        foot.addWidget(no)
        foot.addStretch()
        if old:
            self.go = button('Ponerlo todo como estaba', self.put, True)
            foot.addWidget(self.go)
        box.addLayout(foot)
        self.adjustSize()
        self.move((screen.width() - self.width()) // 2, max(20, (screen.height() - self.height()) // 2 - 20))
        self.life = QTimer(self, singleShot=True, interval=120000)
        self.life.timeout.connect(self.leave)
        if old or picked:
            self.show()
            self.raise_()
            self.life.start()
            screen.stack.currentChanged.connect(self.leave)

    def put(self):
        screen = self.screen_
        self.leave()
        back(screen.hub, lambda text: screen.toast('Seguir donde lo dejaste', text))

    def leave(self, *_):
        if not sip.isdeleted(self):
            self.life.stop()
            self.hide()
