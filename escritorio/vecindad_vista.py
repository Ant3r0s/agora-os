"""Láminas: quién habla con quién, tu internet y el cuentagotas."""
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QPushButton, QSizePolicy, QWidget

import colores
import vitral
import vitral_ciudad as ciudad
import vitral_vida as vida
from maravillas_vista import Lamina
from orquesta_vista import mini
from pedidos_vista import ago, label

DOWN, UP = '#58b8f0', '#ff9a5c'


def place_name(ident):
    return 'La plaza' if ident == 'plaza' else ciudad.BY_ID[ident]['lugar'] if ident in ciudad.BY_ID else ident


def many(n, one, more):
    return f'{n} {one if n == 1 else more}'


def told(row):
    """Lo que ha pasado entre dos, en palabras."""
    parts = [many(row['encargo'], 'encargo', 'encargos')] * bool(row['encargo']) + [many(row['recado'], 'recado', 'recados')] * bool(row['recado']) + [many(row['charla'], 'conversación contigo', 'conversaciones contigo')] * bool(row['charla'])
    return ', '.join(parts)


# ---------- quién habla con quién ----------
class Lazos(Lamina):
    def __init__(self, screen):
        super().__init__(screen, 'lazos', 'Quién habla con quién', '#7cc4f0', 'Mientras esto esté abierto, los hilos se ven fuertes en la ciudad. Después quedan finos; pon el ratón sobre un edificio y se encienden los suyos.')

    def now(self):
        state = self.hub.state
        return vida.network((state.get('conversaciones') or []) + (state.get('encargos') or []), self.hub.route)

    def mark(self):
        return self.now(), self.hub.ties, self.hub.cable_rows, self.hub.bridges_mark

    def paint(self):
        self.empty()
        live = self.now()
        self.head('Ahora')
        for a, b, _motor, text in live:
            if text:
                self.card(f'{place_name(a)} con {place_name(b)}', text[:180], color=ciudad.BY_ID[b if b in ciudad.BY_ID else a]['col'] if {a, b} & set(ciudad.BY_ID) else '')
        if not any(r[3] for r in live):
            self.box.addWidget(label('Nadie está trabajando con otro en este momento.'))
        import lazos
        self.head('Lo que has unido')
        for r in lazos.ultimos(8):
            one, two = (lazos.KINDS[r[k]] for k in ('ac', 'bc'))
            v = self.card(f"{r['at1'] or one[0]} · {r['bt'] or two[0]}", f"{one[0]} y {two[0].lower()}. {ago(r['at'])}" + ('. Lo unió ' + r['quien'] if r.get('quien') else ''), color=ciudad.BY_ID[lazos.HOME[r['bc']]]['col'] if lazos.HOME[r['bc']] in ciudad.BY_ID else '#ffd38a')
            self.foot(v, mini('Abrir ' + one[0].lower(), lambda r=r: lazos.abre(r['ac'], r['ar'])), mini('Abrir ' + two[0].lower(), lambda r=r: lazos.abre(r['bc'], r['br'])))
        if not lazos.ultimos(1):
            self.box.addWidget(label('Nada todavía. En la Agenda, las Notas, los Contactos, el Correo, las Fotos y la Música, «+ Unir» une lo que miras con otra cosa y levanta aquí un puente.'))
        self.head('Los últimos 60 días')
        for r in self.hub.ties[:14]:
            self.card(f"{place_name(r['de'])} y {place_name(r['a'])}", told(r) + '. ' + ago(r['at']), color=ciudad.BY_ID[r['a']]['col'])
        if not self.hub.ties:
            self.box.addWidget(label('Todavía no ha pasado nada entre ellos. Pide algo con varias partes, por ejemplo: «investiga tres cafeteras, haz una tabla y diseña una página».'))
        self.head('Cómo se hablan')
        v = self.card('Tú pides y la plaza reparte', 'La plaza llama a los especialistas que hagan falta, y pueden trabajar a la vez. Cada uno le entrega su informe.', color='#ffd38a')
        self.foot(v, mini('Hacer un pedido', self.screen.pedir.toggle))
        self.card('Entre ellos se dejan recados', 'Si uno encuentra algo que otro necesita, se lo deja sin pasar por la plaza. Verás una chispa viajar de un edificio al otro.', color='#1fbf83')
        v = self.card('Tus cables', f"Tienes {many(len(self.hub.cable_rows), 'cable puesto', 'cables puestos')}. Un cable hace que, cuando pase algo en un edificio, otro haga su parte.", color='#b78af0')
        self.foot(v, mini('Ver los cables', lambda: self.screen.open_compa('cables')))
        self.head('Qué puede hacer cada uno')
        from nimbo_equipo import TEAM
        makers = [r.place for r in TEAM.values() if r.tools == 'crear' and r.key in ciudad.BY_ID]
        readers = [r.place for r in TEAM.values() if r.tools != 'crear' and r.key in ciudad.BY_ID]
        self.card('La plaza, y cualquiera con quien hables tú', 'Archivos, órdenes, web y aplicaciones de todo el PC. Lo delicado te lo pregunta antes, salvo que elijas el modo automático. Lo de administrador lleva tu contraseña.', color='#ffd38a')
        self.card('Crean y cambian archivos', ', '.join(makers) + '.', color='#1fbf83')
        self.card('Miran y consultan', ', '.join(readers) + '. Cuando los llama la plaza no escriben archivos con sus herramientas.', color='#7cc4f0')
        self.box.addStretch()


# ---------- tu internet ----------
class Rio(QWidget):
    """Los últimos noventa segundos: lo que baja, hacia arriba en azul; lo que sube, hacia abajo en naranja."""

    def __init__(self, hub):
        super().__init__()
        self.hub = hub
        self.setMinimumHeight(170)
        self.setAccessibleName('Tráfico de los últimos noventa segundos')

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h, night = self.width(), self.height(), vitral.dark()
        rows = list(self.hub.net_log)[-90:]
        lead, ink = QColor(6, 24, 32, 150) if night else QColor(255, 255, 255, 220), QColor('#cfdcde' if night else '#3d565c')
        mid = h * .62
        top = max(1e5, max((r[0] for r in rows), default=0)), max(1e5, max((r[1] for r in rows), default=0))
        for k, (color, room, sign) in enumerate(((DOWN, mid - 20, -1), (UP, h - mid - 20, 1))):
            p.setPen(QPen(lead, 1))
            for i in range(len(rows) - 1):
                x, step = w - (len(rows) - 1 - i) * w / 89, w / 89
                a, b = (max(1.5, rows[j][k] / top[k] * room) for j in (i, i + 1))
                p.setBrush(QColor(color).lighter((96, 112, 104, 122)[(i + len(rows)) % 4]))
                p.drawPolygon(QPolygonF([QPointF(x, mid), QPointF(x, mid + sign * a), QPointF(x + step, mid + sign * b), QPointF(x + step, mid)]))
        from espacio_vista import speed
        p.setPen(ink)
        p.setFont(ciudad.font(10, 500))
        p.drawText(QRectF(0, 0, w - 2, 16), Qt.AlignmentFlag.AlignRight, 'Máximo bajando ' + speed(top[0]))
        p.drawText(QRectF(0, h - 16, w - 2, 16), Qt.AlignmentFlag.AlignRight, 'Máximo subiendo ' + speed(top[1]))
        p.end()


def users():
    """Qué programas tuyos tienen conexiones abiertas hacia fuera. Los del sistema no se dejan ver sin administrador."""
    import ipaddress

    import psutil
    table = {}
    for c in psutil.net_connections('inet'):
        if not c.raddr or not c.pid or c.status not in ('ESTABLISHED', 'NONE'):
            continue
        if ipaddress.ip_address(c.raddr.ip.split('%')[0]).is_loopback:
            continue
        try:
            who = psutil.Process(c.pid).name()
        except psutil.Error:
            continue
        table.setdefault(who, set()).add((c.raddr.ip, c.raddr.port))
    return sorted(((who, len(ends)) for who, ends in table.items()), key=lambda r: (-r[1], r[0]))[:12]


class Red(Lamina):
    def __init__(self, screen):
        super().__init__(screen, 'red', 'Tu internet', DOWN, 'Es el hilo que cuelga en la ciudad: azul cuando baja, naranja cuando sube, y tiembla más cuanto más pasa.')
        self.rows = None
        self.big = label('', 'laminaTitulo')
        self.river = Rio(self.hub)
        self.root.insertWidget(3, self.big)
        self.root.insertWidget(4, self.river)

    def update_quota(self, state):
        from espacio_vista import speed
        down, up = self.hub.net_log[-1] if self.hub.net_log else (0, 0)
        self.big.setText(f'Baja {speed(down)}   Sube {speed(up)}')
        self.river.update()
        if self.hub.counter % 4 == 0 or self.rows is None:
            self.hub.submit('red-quien', users, self.got)
        super().update_quota(state)

    def got(self, rows):
        from PyQt6 import sip
        if isinstance(rows, list) and not sip.isdeleted(self):
            self.rows = rows

    def mark(self):
        return self.rows

    def paint(self):
        self.empty()
        self.head('Quién la está usando')
        for who, n in self.rows or ():
            self.card(who, many(n, 'conexión abierta', 'conexiones abiertas'), color=DOWN)
        if not self.rows:
            self.box.addWidget(label('Mirando…' if self.rows is None else 'Ninguno de tus programas está hablando con internet.'))
        self.box.addWidget(label('Se cuentan conexiones, no cuánto gasta cada uno: eso pide permisos de administrador.', 'muted'))
        line = QHBoxLayout()
        line.addWidget(mini('Redes y wifi', lambda: self.screen.command_app(['/usr/bin/python', str(Path(__file__).with_name('ajustes.py')), 'red'], 'org.nimbo.Ajustes')))
        line.addWidget(mini('Radar de red', lambda: self.screen.page('redlog')))
        line.addStretch()
        self.box.addLayout(line)
        self.box.addStretch()


# ---------- cuentagotas ----------
class Vidrio(QPushButton):
    """Un color. Al tocarlo se copia."""

    def __init__(self, color, fn, high=46):
        super().__init__()
        self.color = color
        self.setMinimumSize(20, high)                       # sin esto, seis no caben en la lámina estrecha
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(f'{color}, {colores.name(color)}. Toca para copiarlo')
        self.setAccessibleName(f'Copiar {color}')
        self.clicked.connect(lambda: fn(color))

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r, c = QRectF(self.rect()).adjusted(2, 2, -2, -2), QColor(self.color)
        cut = [QPointF(r.left(), r.top()), QPointF(r.right(), r.top()), QPointF(r.right(), r.bottom()), QPointF(r.left(), r.bottom())]
        a, b = QPointF(r.left() + r.width() * .62, r.top()), QPointF(r.left() + r.width() * .36, r.bottom())
        p.setPen(QPen(QColor(8, 30, 42, 190), 1.6))
        p.setBrush(c.lighter(108))
        p.drawPolygon(QPolygonF([cut[0], a, b, cut[3]]))
        p.setBrush(c)
        p.drawPolygon(QPolygonF([a, cut[1], cut[2], b]))
        if self.hasFocus() or self.underMouse():
            p.setPen(QPen(QColor('#ffffff'), 2.4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(r)
        p.end()


class Colores(Lamina):
    def __init__(self, screen):
        super().__init__(screen, 'colores', 'Cuentagotas', '#ee4f9b', 'Coge un color de cualquier punto de la pantalla. Se copia solo; toca cualquier vidrio para copiar el suyo.')

    def mark(self):
        return self.hub.colors

    def copy(self, text):
        QApplication.clipboard().setText(text)
        self.toast('Copiado: ' + text)

    def strip(self, rows, high=46):
        line = QHBoxLayout()
        line.setSpacing(2)
        for c in rows:
            line.addWidget(Vidrio(c, self.copy, high))
        self.box.addLayout(line)

    def paint(self):
        self.empty()
        self.box.addWidget(mini('Coger un color', self.hub.pick_color), 0, Qt.AlignmentFlag.AlignLeft)
        if not self.hub.colors:
            self.box.addWidget(label('Aún no has cogido ninguno. También con Meta+Mayús+C.'))
            return self.box.addStretch()
        color = self.hub.colors[0]
        self.head(colores.name(color).capitalize())
        self.strip([color], 92)
        first, *rest = colores.forms(color)
        for row in ((first,), rest):                         # en dos renglones: en la lámina estrecha no caben los tres
            line = QHBoxLayout()
            for text in row:
                line.addWidget(mini(text, lambda t=text: self.copy(t), 'Copiar'))
            line.addStretch()
            self.box.addLayout(line)
        white, black = colores.contrast(color, '#ffffff'), colores.contrast(color, '#000000')
        best, value = ('blanco', white) if white >= black else ('negro', black)
        self.box.addWidget(label(f'Encima se lee mejor el texto {best}: contraste {value:.1f}'.replace('.', ',') + ('. Sirve para cualquier texto.' if value >= 4.5 else '. Solo para texto grande.')))
        self.head('De claro a oscuro')
        self.strip(colores.shades(color))
        self.head('Casan con él')
        self.strip(colores.friends(color))
        if len(self.hub.colors) > 1:
            self.head('Los de antes')
            self.strip(self.hub.colors[1:9])
        return self.box.addStretch()


SHEETS = {'lazos': Lazos, 'red': Red, 'colores': Colores}
