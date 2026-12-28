#!/usr/bin/env python3
"""«¿Le dejas ver tu pantalla?», en vidrio. Lo abre portal_pantalla.py: recibe la petición por la entrada y contesta una línea."""
import json
import sys



def kde_front():
    """La ventana de KDE, si le toca preguntar a ella: delante, que sin esto se queda detrás de lo que tengas abierto."""
    import time
    from pathlib import Path

    sys.path.append(str(Path.home() / '.local/share/taller'))
    from bridge import run
    for wait in (.5, .8, 1.5, 2.5):
        time.sleep(wait)
        if run("let n=0;for(const w of workspace.windowList())if((w.normalWindow||w.dialog)&&/xdg-desktop-portal-kde|org\\.freedesktop\\.impl\\.portal\\.desktop\\.kde/.test(String(w.desktopFileName)+' '+String(w.resourceClass)+' '+String(w.resourceName))){w.keepAbove=true;workspace.activeWindow=w;n++;}return [n];")[0]:
            return


if __name__ == '__main__' and '--delante' in sys.argv:
    kde_front()
    sys.exit()
ORDER = json.loads(sys.stdin.readline() or '{}') if __name__ == '__main__' else {}


def windows():
    """[{clave, titulo, app}] de lo que hay abierto."""
    try:
        from gi.repository import Gio
        got = Gio.bus_get_sync(Gio.BusType.SESSION).call_sync('org.nimbo.Centro', '/Centro', 'org.nimbo.Centro', 'Ventanas', None, None, 0, 2500, None).unpack()[0]
        return [r for r in json.loads(got) if r.get('app') and r.get('titulo')]
    except Exception:
        return []


def still(saved, spots, open_):
    """¿Sigue estando todo lo que permitiste la otra vez? Si no, se vuelve a preguntar."""
    if not saved or not (saved['pantallas'] or saved['ventanas']):
        return False
    have = {(r['app'], r['titulo']) for r in open_}
    return all(o in spots or o in ('Workspace', 'Region', 'Virtual') for o in saved['pantallas']) and all(tuple(w) in have for w in saved['ventanas'])


from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, pyqtSignal  # noqa: E402
from PyQt6.QtGui import QColor, QGuiApplication, QPainter, QPainterPath, QPen  # noqa: E402
from PyQt6.QtWidgets import QApplication, QCheckBox, QHBoxLayout, QListWidget, QListWidgetItem, QVBoxLayout, QWidget  # noqa: E402

import casa  # noqa: E402
import vitral  # noqa: E402
import vitral_ciudad as ciudad  # noqa: E402
import vitral_iconos as iconos  # noqa: E402
from casa import button, label  # noqa: E402
from vitral_piezas import ink, plate  # noqa: E402

COLORS = ('#25c0c8', '#f5b21d', '#ee4f9b', '#9b6be0')


def named(screen):
    return 'El portátil' if screen.name().startswith(('eDP', 'LVDS', 'DSI')) else 'La pantalla HDMI' if screen.name().startswith('HDMI') else f'Pantalla {QGuiApplication.screens().index(screen) + 1}' if len(QGuiApplication.screens()) > 1 else 'Tu pantalla'


class Mapa(QWidget):
    """Tus pantallas, puestas como están en la mesa. Se tocan para elegirlas."""
    changed = pyqtSignal()

    def __init__(self, screens, many):
        super().__init__()
        self.screens, self.many, self.on, self.at = screens, many, set(), 0
        self.setMinimumHeight(190)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setAccessibleName('Pantallas: ' + ', '.join(named(s) for s in screens) + '. Flechas para moverte y espacio para elegir')

    def boxes(self):
        rects = [QRectF(s.geometry()) for s in self.screens]
        whole = QRectF()
        for r in rects:
            whole = whole.united(r)
        k = min((self.width() - 12) / whole.width(), (self.height() - 12) / whole.height())
        off = QPointF((self.width() - whole.width() * k) / 2, (self.height() - whole.height() * k) / 2)
        return [QRectF((r.x() - whole.x()) * k + off.x(), (r.y() - whole.y()) * k + off.y(), r.width() * k, r.height() * k).adjusted(4, 4, -4, -4) for r in rects]

    def toggle(self, k):
        self.on = (self.on ^ {k}) if self.many else (set() if self.on == {k} else {k})
        self.at = k
        self.update()
        self.changed.emit()

    def mousePressEvent(self, event):
        k = next((k for k, r in enumerate(self.boxes()) if r.contains(event.position())), None)
        if k is not None:
            self.toggle(k)

    def keyPressEvent(self, event):
        key = event.key()
        if key in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            self.at = (self.at + (1 if key == Qt.Key.Key_Right else -1)) % len(self.screens)
            self.update()
        elif key == Qt.Key.Key_Space:
            self.toggle(self.at)
        else:
            super().keyPressEvent(event)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for k, (s, r) in enumerate(zip(self.screens, self.boxes())):
            on, color = k in self.on, COLORS[k % len(COLORS)]
            plate(p, r, color, 11 + 20 * k, 2.4 if on else .9, on, 14)
            path = QPainterPath()
            path.addRoundedRect(r, 14, 14)
            if on or self.hasFocus() and k == self.at:
                p.setPen(QPen(QColor('#ff8f6b'), 3 if on else 1.5))
                p.drawPath(path)
            p.setPen(ink())
            p.setFont(ciudad.font(15, 700))
            p.drawText(r.adjusted(8, 0, -8, -10), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, named(s))
            p.setFont(ciudad.font(11, 500))
            p.drawText(r.adjusted(8, 26, -8, 26), Qt.AlignmentFlag.AlignCenter, 'La verá entera' if on else f'{s.geometry().width()} × {s.geometry().height()}')
            if on:
                c = QPointF(r.right() - 18, r.y() + 18)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor('#1fbf83'))
                p.drawEllipse(c, 10, 10)
                p.setPen(QPen(QColor('white'), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                p.drawPolyline([c + QPointF(-4.2, .2), c + QPointF(-1, 3.4), c + QPointF(4.4, -3.2)])


class Ventana(casa.Ventana):
    """done({'que': 'si'|'no'|'otra', ...})"""
    least = (420, 360)

    def __init__(self, shell, order, open_, done):
        screens = QGuiApplication.screens() if order.get('tipos', 1) & 1 else []
        self.open_ = open_ if order.get('tipos', 1) & 2 else []
        super().__init__(shell, 'Compartir pantalla', (600, 190 + (210 if screens else 0) + (30 + min(170, 46 * len(self.open_)) if self.open_ else 0)))
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.done, self.answered, self.many = done, False, bool(order.get('varias'))
        name, icon = who(order.get('app', ''))
        box = QVBoxLayout(self)
        box.setContentsMargins(20, 16, 20, 16)
        box.setSpacing(11)
        head = QHBoxLayout()
        head.setSpacing(14)
        face = label()
        face.setPixmap(icon.pixmap(QSize(52, 52), self.devicePixelRatioF()))
        head.addWidget(face)
        words = QVBoxLayout()
        words.setSpacing(1)
        words.addWidget(label(f'{name} quiere ver tu pantalla', 'laminaTitulo', True))
        words.addWidget(label('Elige qué le enseñas' + (', una cosa o varias.' if self.many else '.') + ' Lo demás no lo ve.', 'muted', True))
        head.addLayout(words, 1)
        box.addLayout(head)
        self.map = Mapa(screens, self.many) if screens else None
        if self.map:
            self.map.changed.connect(lambda: self.picked(self.map))
            box.addWidget(self.map, 3)
        self.view = None
        if self.open_:
            box.addWidget(label('O solo una ventana' if screens else 'Tus ventanas', 'eyebrow'))
            self.view = QListWidget()
            self.view.setAccessibleName('Ventanas abiertas')
            self.view.setSelectionMode(QListWidget.SelectionMode.MultiSelection if self.many else QListWidget.SelectionMode.SingleSelection)
            self.view.setIconSize(QSize(26, 26))
            self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            self.view.setStyleSheet('QListWidget{background:transparent;border:0;outline:0;}QListWidget::item{padding:6px 8px;border-radius:12px;}')
            for r in self.open_:
                item = QListWidgetItem(iconos.app_icon(r['app']), r['titulo'])
                item.setToolTip(r['titulo'])
                self.view.addItem(item)
            self.view.setFixedHeight(min(170, 46 * len(self.open_) + 6))
            self.view.itemSelectionChanged.connect(lambda: self.picked(self.view))
            box.addWidget(self.view)
        self.keep = QCheckBox('No volver a preguntármelo para ' + (name if name != 'Un programa' else 'este programa'))
        self.keep.setVisible(bool(order.get('recordar')))
        box.addWidget(self.keep)
        foot = QHBoxLayout()
        foot.addWidget(button('Una zona u otra cosa…', lambda: self.answer({'que': 'otra'}), 'Abre la ventana de siempre, con la zona y la pantalla virtual'))
        foot.addStretch()
        self.b_no = button('No compartir', self.close, 'Esc', '')
        self.b_go = button('Compartir', self.accept, '', 'primary')
        self.b_go.setEnabled(False)
        foot.addWidget(self.b_no)
        foot.addWidget(self.b_go)
        box.addLayout(foot)
        self.keys([('Escape', self.close)])
        QTimer.singleShot(0, (self.map or self.view or self.b_no).setFocus)      # nada elegido: un Intro sin mirar no comparte nada

    def picked(self, by):
        if not self.many and self.map and self.view:     # una sola cosa: lo de un lado suelta lo del otro
            if by is self.map and self.map.on:
                self.view.blockSignals(True)
                self.view.clearSelection()
                self.view.blockSignals(False)
            elif by is self.view and self.view.selectedItems():
                self.map.on = set()
                self.map.update()
        self.b_go.setEnabled(bool(self.map and self.map.on or self.view and self.view.selectedItems()))

    def accept(self):
        spots = [corner(self.map.screens[k]) for k in sorted(self.map.on)] if self.map else []
        rows = [self.open_[self.view.row(i)] for i in self.view.selectedItems()] if self.view else []
        if spots or rows:
            self.answer({'que': 'si', 'pantallas': spots, 'ventanas': [[r['app'], r['titulo']] for r in rows], 'recuerda': self.keep.isVisible() and self.keep.isChecked()})

    def answer(self, what):
        if not self.answered:
            self.answered = True
            self.done(what)
        self.close()

    def leaving(self):
        if not self.answered:
            self.answered = True
            self.done({'que': 'no'})
        return True


def corner(screen):
    """Como la llama KDE: su esquina de arriba a la izquierda."""
    return f'{screen.geometry().x()}x{screen.geometry().y()}'


def who(app):
    """(nombre, icono) de quien lo pide."""
    import conque
    app = app.removesuffix('.desktop')
    info = conque.info(app) if app else None
    return (info.get_display_name(), iconos.app_icon(app)) if info else ('Un programa', ciudad.icon('apps'))


def main():
    import elegir
    app = QApplication(sys.argv[:1])
    app.setDesktopFileName(elegir.APP)
    app.setQuitOnLastWindowClosed(True)
    vitral.install(app)
    open_, told = windows(), []

    def say(what):
        told.append(what)
        print(json.dumps(what), flush=True)
    if still(ORDER.get('guardado'), {corner(s) for s in app.screens()}, open_):
        return say({'que': 'guardado'})

    import conque
    shell = conque._Suelta()
    shell.windows = []
    w = Ventana(shell, ORDER, open_, say)
    tied = elegir.tie(w, ORDER.get('ventana', ''))
    w.show()
    w.raise_()
    if not tied:
        for ms in (250, 1500):
            QTimer.singleShot(ms, elegir.front)
    app.exec()
    return None


if __name__ == '__main__':
    main()
