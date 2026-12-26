#!/usr/bin/env python3
"""Compartir cerca: pasa archivos o un texto a otro móvil u ordenador de tu red, sin nube. En el otro lado vale LocalSend, que es gratis.

    cerca.py                 la abre: mientras está abierta, los demás te ven y te pueden mandar cosas
    cerca.py ARCHIVO…        la abre con eso preparado
"""
import contextlib
import sys
import time
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QApplication, QFileDialog, QHBoxLayout, QPushButton, QSizePolicy, QVBoxLayout, QWidget

import casa
import cerca_motor as motor
import vitral
import vitral_ciudad as ciudad
from archivos_piezas import behind
from casa import button, label
from piezas_vida import Rio, empty
from vitral_piezas import Placa, column, ink, plate, soft

APP = 'org.nimbo.Cerca'
SEA, GOLD, CORAL, GREEN, LILA = '#25c0c8', '#f5b21d', '#ff8f6b', '#1fbf83', '#9b6be0'
HUES = (SEA, CORAL, GOLD, LILA, GREEN, '#5a8df0')


class Equipo(QPushButton):
    """Un equipo cercano: se pulsa, o se le suelta algo encima."""
    dropped = pyqtSignal(list)

    def __init__(self, who):
        super().__init__()
        self.who, self.hot = who, False
        self.color = HUES[sum(map(ord, who['huella'][:12])) % len(HUES)]
        self.setFixedSize(168, 132)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAcceptDrops(True)
        self.setAccessibleName(f"{who['nombre']}, {who['clase']}")
        self.setToolTip(f"{who['nombre']} ({who['modelo'] or who['clase']}), {who['ip']}")

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.hot = True
            self.update()

    def dragLeaveEvent(self, _event):
        self.hot = False
        self.update()

    def dropEvent(self, event):
        self.hot = False
        self.update()
        self.dropped.emit([u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()])

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        hot = self.hot or self.underMouse() or self.hasFocus()
        plate(p, QRectF(self.rect()).adjusted(1, 1, -1, -1), self.color, sum(map(ord, self.who['nombre'])), 1.0, hot)
        gem(p, QPointF(self.width() / 2, 46), 25, self.color, self.who['clase'] == 'Móvil')
        p.setPen(ink())
        p.setFont(ciudad.font(13, 650))
        p.drawText(QRectF(10, 82, self.width() - 20, 20), Qt.AlignmentFlag.AlignCenter, p.fontMetrics().elidedText(self.who['nombre'], Qt.TextElideMode.ElideRight, self.width() - 22))
        p.setPen(soft())
        p.setFont(ciudad.font(11, 500))
        p.drawText(QRectF(10, 102, self.width() - 20, 18), Qt.AlignmentFlag.AlignCenter, 'Suéltalo aquí' if self.hot else self.who['clase'])


def gem(p, at, r, color, phone):
    """Un móvil o una pantalla, tallados."""
    w, h = (r * .62, r) if phone else (r * 1.15, r * .74)
    corners = [QPointF(at.x() + x * w, at.y() + y * h) for x, y in ((-1, -1), (.2, -1), (1, -1), (1, .3), (1, 1), (-.3, 1), (-1, 1), (-1, -.2))]
    p.setPen(QPen(QColor(255, 255, 255, 130), 1))
    middle = QPointF(at.x() - w * .1, at.y() + h * .1)
    for k, one in enumerate(corners):
        c = QColor(color).lighter((150, 112, 128, 96, 88, 118, 100, 138)[k])
        p.setBrush(c)
        p.drawPolygon(QPolygonF([one, corners[(k + 1) % 8], middle]))
    if not phone:
        p.setPen(QPen(QColor(color).lighter(130), 3))
        p.drawLine(QPointF(at.x() - w * .5, at.y() + h + 5), QPointF(at.x() + w * .5, at.y() + h + 5))


class Marcha(QPushButton):
    """Cuánto lleva, en esquirlas. No se pulsa: solo se mira."""

    def __init__(self):
        super().__init__()
        self.part = 0.0
        self.setEnabled(False)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def sizeHint(self):
        return QSize(200, 18)

    def put(self, part):
        if abs(part - self.part) > .004 or part >= 1:
            self.part = part
            self.setAccessibleName(f'{part * 100:.0f} por ciento')
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        n, h = max(10, self.width() // 24), self.height()
        step = self.width() / n
        p.setPen(QPen(QColor(255, 255, 255, 60 if vitral.dark() else 190), 1))
        for k in range(n):
            for j, tri in enumerate((((0, 0), (1, 0), (0, 1)), ((1, 0), (1, 1), (0, 1)))):
                c = QColor(HUES[k * 6 // n]).lighter((114, 96)[j])
                c.setAlpha(235 if (k + .5) / n <= self.part else 34)
                p.setBrush(c)
                p.drawPolygon(QPolygonF([QPointF((k + x) * step, y * h) for x, y in tri]))


class Ventana(casa.Ventana):
    least = (430, 460)
    heard = pyqtSignal(str, object)
    gone = pyqtSignal(int, int, str)

    def __init__(self, shell):
        super().__init__(shell, 'Compartir cerca', (780, 640))
        self.post, self.paths, self.text, self.busy, self.halt, self.told, self.hunting = None, [], '', None, False, 0.0, False
        self.setAcceptDrops(True)
        box = QVBoxLayout(self)
        box.setContentsMargins(20, 16, 20, 16)
        box.setSpacing(12)
        top = QHBoxLayout()
        said = QVBoxLayout()
        said.setSpacing(1)
        self.me = label('', 'laminaTitulo')
        self.state_ = label('', 'muted', True)
        said.addWidget(self.me)
        said.addWidget(self.state_)
        top.addLayout(said, 1)
        top.addWidget(button('Cambiar nombre', self.rename, 'El nombre con el que te ven'), 0, Qt.AlignmentFlag.AlignTop)
        box.addLayout(top)
        area, self.box = column()
        box.addWidget(area, 1)
        # lo que está pasando: alguien quiere mandarte algo, o un envío en marcha
        self.now = Placa('', CORAL, 9, pad=(18, 13, 18, 14))
        self.box.addWidget(self.now)
        self.now.hide()
        what = Placa('', GOLD, 21, pad=(18, 13, 18, 14))
        self.what = label('', 'laminaTitulo', True)
        self.hint = label('', 'muted', True)
        what.box.addWidget(self.what)
        what.box.addWidget(self.hint)
        row = QHBoxLayout()
        row.addWidget(button('Elegir archivos…', self.pick, 'Ctrl+O'))
        row.addWidget(button('Una carpeta…', self.pick_folder))
        row.addWidget(button('Un texto…', self.write, 'Un enlace, una dirección, una nota'))
        row.addStretch()
        self.none = button('Quitar', lambda: self.take([]))
        row.addWidget(self.none)
        what.box.addLayout(row)
        self.box.addWidget(what)
        head = QHBoxLayout()
        self.who = label('', 'laminaTitulo')
        head.addWidget(self.who, 1)
        self.seek = button('Buscar otra vez', self.look, 'F5')
        head.addWidget(self.seek)
        self.box.addLayout(head)
        self.people = Rio(gap=10)
        self.box.addLayout(self.people)
        self.help = label('', 'muted', True)
        self.box.addWidget(self.help)
        self.wall = Placa('', '#5a8df0', 33, pad=(18, 13, 18, 14))
        self.wall.box.addWidget(label('Para que también puedan mandarte cosas', 'laminaTitulo', True))
        self.wall.box.addWidget(label('Mandar ya funciona. Para recibir hay que abrir una puerta en el cortafuegos, solo para tu red. Se abre una terminal con la orden y la contraseña la escribes tú.', 'muted', True))
        row = QHBoxLayout()
        row.addWidget(button('Abrir la puerta', self.unlock, '', 'primary'))
        row.addStretch()
        self.wall.box.addLayout(row)
        self.box.addWidget(self.wall)
        self.wall.hide()
        self.box.addStretch()
        self.keys((('Ctrl+O', self.pick), ('F5', self.look), ('Ctrl+V', self.paste), ('Ctrl+W', self.close)))
        self.heard.connect(self.hear)
        self.gone.connect(self.step)
        self.take([])
        self.show_people([])
        QTimer.singleShot(0, self.begin)

    # ---------- abrir la puerta ----------
    def begin(self):
        def work():
            post = motor.Puesto(lambda what, data: casa.alive(self) and self.heard.emit(what, data))
            post.open()
            return post, motor.wall()

        def done(got):
            if isinstance(got, Exception):
                self.state_.setText(str(got) if isinstance(got, ValueError) else 'No he podido abrir el sitio de compartir.')
                self.seek.setEnabled(False)
                return
            self.post, order = got
            self.order = order
            self.wall.setVisible(bool(order))
            self.named()
            self.look()
        behind(self, work, done)

    order, inside = '', None

    def named(self):
        self.me.setText(f'Te ven como «{motor.alias()}»')
        self.state_.setText('Mientras esta ventana esté abierta. Al cerrarla, nadie te ve ni te puede mandar nada.')

    def rename(self):
        said = casa.ask(self, 'Tu nombre', 'Así te verán los demás en su lista.', [('n', 'Nombre', motor.alias(), False)])
        if said[0] == 'si' and said[1]['n'].strip():
            motor.alias(said[1]['n'])
            self.named()

    def unlock(self):
        import ajustes
        ajustes.Ventana.install(self.order)
        self.say('Cuando termine, pídele al otro que te mande algo: si llega, esta nota desaparece sola.', seconds=12)

    # ---------- buscar ----------
    def look(self):
        if not self.post or self.hunting:
            return
        self.hunting = True
        self.seek.setEnabled(False)
        self.seek.setText('Buscando…')

        def done(got):
            self.hunting = False
            self.seek.setEnabled(True)
            self.seek.setText('Buscar otra vez')
            if isinstance(got, Exception):
                return self.help.setText(str(got) if isinstance(got, ValueError) else 'No he podido buscar.')
            return self.show_people(self.post.seen())
        behind(self, self.post.look, done)

    def show_people(self, rows):
        empty(self.people)
        for who in rows:
            b = Equipo(who)
            b.clicked.connect(lambda _=False, w=who: self.send(w))
            b.dropped.connect(lambda paths, w=who: (self.take(paths), self.send(w)))
            self.people.addWidget(b)
        self.who.setText('¿A quién?' if rows else 'Todavía no veo a nadie')
        self.help.setText('' if rows else 'En el otro móvil u ordenador abre LocalSend, que es gratis, y ponlo en la misma wifi. Los de invitados no suelen verse entre ellos.')
        self.help.setVisible(not rows)

    # ---------- qué se manda ----------
    def take(self, paths, text=''):
        self.paths, self.text = [p for p in paths if Path(p).exists()], text
        n = len(self.paths)
        if text:
            self.what.setText('Un texto')
            self.hint.setText(' '.join(text.split())[:160])
        elif n:
            self.what.setText(Path(self.paths[0]).name if n == 1 else f'{n} cosas')
            self.hint.setText('Ahora toca a quién se lo mandas.' if n == 1 else ', '.join(Path(p).name for p in self.paths[:4]) + (f' y {n - 4} más' if n > 4 else '') + '. Toca a quién se lo mandas.')
        else:
            self.what.setText('¿Qué quieres mandar?')
            self.hint.setText('Suelta aquí archivos o carpetas, o pega un texto con Ctrl + V.')
        self.none.setVisible(bool(n or text))

    def pick(self):
        self.take(QFileDialog.getOpenFileNames(self, 'Qué quieres mandar', str(casa.HOME))[0] or self.paths)

    def pick_folder(self):
        at = QFileDialog.getExistingDirectory(self, 'Qué carpeta quieres mandar', str(casa.HOME))
        self.take([at] if at else self.paths)

    def write(self):
        said = casa.ask(self, 'Mandar un texto', 'Un enlace, una dirección, una nota.', [('t', 'Texto', '', False)])
        if said[0] == 'si' and said[1]['t'].strip():
            self.take([], said[1]['t'])

    def paste(self):
        data = QApplication.clipboard().mimeData()
        files = [u.toLocalFile() for u in data.urls() if u.isLocalFile()] if data.hasUrls() else []
        if files:
            self.take(files)
        elif data.hasText() and data.text().strip():
            self.take([], data.text()[:20000])

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        self.take([u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()])

    # ---------- mandar ----------
    def send(self, who, pin=''):
        if self.busy:
            return self.say('Espera a que termine lo de ahora.')
        if not self.paths and not self.text:
            return self.say('Elige antes qué quieres mandar.')
        self.busy, self.halt, paths, text = who, False, list(self.paths), self.text
        self.going(f"Esperando a que {who['nombre']} lo acepte", 'Tiene que decir que sí en su pantalla.', self.stop)

        def done(got):
            self.busy = None
            self.now.hide()
            if isinstance(got, ValueError) and str(got) == 'PIN':
                said = casa.ask(self, 'Pide un PIN', f"{who['nombre']} solo acepta cosas con su PIN. Lo verás en su pantalla.", [('p', 'PIN', '', True)])
                return self.send(who, said[1]['p']) if said[0] == 'si' and said[1]['p'] else None
            if isinstance(got, Exception):
                return self.say(str(got) if isinstance(got, ValueError) else 'No ha salido bien. Prueba otra vez.', seconds=12)
            self.say(f"{who['nombre']} ya lo tiene.", seconds=10)
            return self.take([])
        behind(self, lambda: self.post.send(who, paths, text, pin, lambda: self.halt, lambda *a: casa.alive(self) and self.tick(*a)), done)
        return None

    def tick(self, gone, total, name):
        """Llega desde el hilo que manda: no más de diez veces por segundo."""
        if gone >= total or time.monotonic() - self.told > .1:
            self.told = time.monotonic()
            self.gone.emit(gone >> 10, max(1, total >> 10), name)

    def stop(self):
        self.halt = True
        if self.post:
            self.post.stop()

    def going(self, title, detail, stop, rows=()):
        """La placa de lo que está pasando."""
        if self.inside:
            self.inside.hide()
            self.inside.deleteLater()
        self.inside = QWidget()
        box = QVBoxLayout(self.inside)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(7)
        self.title, self.bar, self.detail = label(title, 'laminaTitulo', True), Marcha(), label(detail, 'muted', True)
        for w in (self.title, self.detail, self.bar):
            box.addWidget(w)
        self.bar.hide()
        row = QHBoxLayout()
        row.addStretch()
        for b in rows or [button('Parar', stop)]:
            row.addWidget(b)
        box.addLayout(row)
        self.now.box.addWidget(self.inside)
        self.now.show()

    def step(self, gone, total, name):
        if not self.now.isVisible():
            return
        if self.busy:
            self.title.setText(f"Mandando a {self.busy['nombre']}")
        self.bar.show()
        self.bar.put(gone / total)
        self.detail.setText(f'{Path(name).name}: {motor.size(gone * 1024)} de {motor.size(total * 1024)}')

    # ---------- lo que llega ----------
    def hear(self, what, data):
        if what == 'equipos':
            self.show_people(data)
            self.wall.setVisible(bool(self.order) and not (motor.CONF / 'abierto').exists())
        elif what == 'pide':
            self.asked(data)
        elif what == 'avance':
            if data['van'] >= data['total'] or time.monotonic() - self.told > .1:
                self.told = time.monotonic()
                self.step(data['van'] >> 10, max(1, data['total'] >> 10), data['quien']['nombre'])
                self.detail.setText(f"{motor.size(data['van'])} de {motor.size(data['total'])}")
        elif what == 'tarde':
            self.now.hide()
            self.say(f"{data['quien']['nombre']} ya no espera. Pídele que lo mande otra vez.")
        elif what in ('llegado', 'parado'):
            self.now.hide()
            got = data['puestos']
            if what == 'parado':
                self.say(data['por'] + (f' Han llegado {len(got)}.' if got else ''), seconds=12)
            else:
                self.say(f"Ha llegado {Path(got[0]).name}." if len(got) == 1 else f'Han llegado {len(got)} archivos.', 'Enseñar', lambda: casa.show_in_folder(got[0]), seconds=30)

    def asked(self, ask):
        """Alguien quiere mandarte algo. Nada se guarda sin que digas que sí."""
        self.wall.hide()
        who, files = ask['quien'], list(ask['archivos'].values())
        if ask['texto']:
            text = ask['texto']

            def copy():
                self.post.reply(True)
                QApplication.clipboard().setText(text)
                self.now.hide()
                self.say('Copiado. Pégalo donde quieras.')
            self.going(f"{who['nombre']} te manda un texto", text[:600], None, [button('No, gracias', self.no), button('Copiarlo', copy, '', 'primary')])
        else:
            names = ', '.join(Path(f['nombre']).name for f in files[:3]) + (f' y {len(files) - 3} más' if len(files) > 3 else '')
            free = motor.room(motor.folder())
            tight = ask['total'] > free - (1 << 29)
            self.going(f"{who['nombre']} quiere mandarte {'un archivo' if len(files) == 1 else f'{len(files)} archivos'}",
                       f"{names}. Son {motor.size(ask['total'])}" + (f' y solo quedan {motor.size(free)}: no caben.' if tight else ' y van a Descargas.'), None,
                       [button('No, gracias', self.no), *([] if tight else [button('Aceptar', self.yes, '', 'primary')])])
        self.shell.nudge(self, f"{who['nombre']} quiere mandarte algo")

    def yes(self):
        self.going('Recibiendo', 'Va a Descargas.', self.stop)
        self.post.reply(True)

    def no(self):
        self.now.hide()
        self.post.reply(False)

    # ---------- la casa ----------
    def on_view(self):
        return {'titulo': 'Compartir cerca', 'texto': 'Equipos a la vista: ' + (', '.join(p['nombre'] for p in self.post.seen()) if self.post else '')}

    def leaving(self):
        busy = self.busy or self.post and self.post.now
        if busy and casa.ask(self, '¿Cerrar y parar el envío?', 'Lo que falte por pasar se queda sin pasar.', buttons=(('no', 'Seguir', 'primary'), ('si', 'Parar y cerrar', ''))) != 'si':
            return False
        self.halt = True
        if self.post:
            self.post.close()
        return True


class Programa(casa.Programa):
    app_id, key, name = APP, 'cerca', 'Cerca'

    def open(self, what=()):
        w = self.windows[0] if self.windows else self.add(Ventana(self))
        if what:
            w.take(what)
        w.activateWindow()
        return w

    def nudge(self, window, text):
        """Si estás a otra cosa, un aviso arriba."""
        if not window.isActiveWindow():
            with contextlib.suppress(OSError):
                casa.run(['notify-send', '-a', 'Compartir cerca', '-i', APP, '-h', 'string:desktop-entry:' + APP, '--', text, 'Ábrela para decir que sí o que no.'])


if __name__ == '__main__':
    sys.exit(casa.start(Programa))
