"""Con una ventana maximizada, la barra de Ágora sale por encima al llevar el ratón al borde de abajo.

Son dos superficies de layer-shell por pantalla: un hilo invisible en el borde, que avisa de que el ratón ha llegado,
y la barra. Van por encima de las ventanas y no piden el teclado: lo que estés escribiendo sigue donde estaba.
"""
import ctypes
import time

from PyQt6 import sip
from PyQt6.QtCore import QEasingCurve, QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, QVariantAnimation
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QRegion
from PyQt6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QMenu, QSizePolicy, QWidget

import vitral
from vitral_iconos import app_icon

DWELL, LINGER = 170, 420        # lo que hay que esperar en el borde para que salga, y lo que tarda en irse
_lib, _kept = None, []


class _Text(ctypes.Structure):
    """Un QString que apunta a memoria nuestra."""
    _fields_ = [('d', ctypes.c_void_p), ('ptr', ctypes.c_void_p), ('size', ctypes.c_ssize_t)]


def _layer():
    global _lib
    if _lib is None:
        _lib = ctypes.CDLL('libLayerShellQtInterface.so.6')
        _lib._ZN12LayerShellQt6Window3getEP7QWindow.restype = ctypes.c_void_p
    return _lib


def float_over(widget, screen, scope, anchors=2 | 4 | 8, keyboard=0):
    """Convierte ese QWidget, todavía sin enseñar, en una superficie pegada abajo y por encima de todo."""
    lib, base = _layer(), '_ZN12LayerShellQt6Window'
    widget.setScreen(screen)
    widget.winId()
    handle = widget.windowHandle()
    handle.setScreen(screen)
    layer = ctypes.c_void_p(lib._ZN12LayerShellQt6Window3getEP7QWindow(ctypes.c_void_p(sip.unwrapinstance(handle))))
    if not layer:
        raise RuntimeError('sin capa')

    def tell(name, *values):
        getattr(lib, base + name)(layer, *values)
    raw = scope.encode('utf-16-le')
    text = ctypes.create_string_buffer(raw + b'\0\0')
    name = _Text(None, ctypes.addressof(text), len(raw) // 2)
    _kept.append((text, name))
    del _kept[:-24]
    tell('8setScopeERK7QString', ctypes.byref(name))
    tell('8setLayerENS0_5LayerE', 3)                                     # Overlay
    tell('10setAnchorsE6QFlagsINS0_6AnchorEE', anchors)                  # 1 arriba, 2 abajo, 4 izquierda, 8 derecha
    tell('16setExclusiveZoneEi', -1)
    tell('24setKeyboardInteractivityENS0_21KeyboardInteractivityE', keyboard)
    tell('17setActivateOnShowEb', ctypes.c_bool(False))
    return layer


def margins(layer, left=0, top=0, right=0, bottom=0):
    box = (ctypes.c_int * 4)(left, top, right, bottom)                   # un QMargins
    _layer()._ZN12LayerShellQt6Window10setMarginsERK8QMargins(layer, ctypes.byref(box))


def _window():
    w = QWidget(flags=Qt.WindowType.FramelessWindowHint)
    w.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    w.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    return w


class Hilo(QWidget):
    """El borde de abajo. No se ve; solo nota que el ratón está ahí."""

    def __init__(self, wake):
        super().__init__(flags=Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle('nimbo-asoma')
        self.wait = QTimer(self)
        self.wait.setSingleShot(True)
        self.wait.setInterval(DWELL)
        self.wait.timeout.connect(wake)

    def enterEvent(self, _event):
        self.wait.start()

    def leaveEvent(self, _event):
        self.wait.stop()


class _Vidrio:
    """Hace de vidriera para la barra: guarda las láminas y las pinta su marco."""
    saving = False

    def __init__(self, frame):
        self.frame, self.rows = frame, {}

    def pane(self, name, rect, color=None, act=0, radius=22, *_a, **_k):
        self.rows[name] = (QRectF(rect), color, radius)
        self.frame.update()

    def drop(self, name):
        if self.rows.pop(name, None):
            self.frame.update()


class Marco(QWidget):
    """Lo que sube: la barra y, encima, la ventana que tienes maximizada."""

    def __init__(self, parent, screen):
        super().__init__(parent)
        self.compact, self.owner = screen.compact, screen
        self.glass = _Vidrio(self)
        self.bar = vitral.Muelle(self)
        self.bar.reordered.connect(screen.order_dock)
        self.bar.pointed.connect(lambda k: screen.peek(self.bar, k))
        self.head = QFrame(self)
        self.head.setObjectName('asomaVentana')
        row = QHBoxLayout(self.head)
        row.setContentsMargins(14, 3, 8, 3)
        row.setSpacing(6)
        self.icon, self.title, self.clock = QLabel(), QLabel(), QLabel()
        self.title.setObjectName('laminaTitulo')
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        self.title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.clock.setObjectName('muted')
        act = lambda fn: lambda: screen.covered() and fn(screen.covered())      # noqa: E731
        native = screen.hub.native
        self.back = vitral.small_button('Restaurar', act(lambda k: native.maximize(k, False)), 'Vuelve a su sitio y la barra se queda')
        self.other = vitral.small_button('⇄', act(lambda k: screen.pages['workspace'].send(k)), 'Pasar a la otra pantalla')
        row.addWidget(self.icon)
        row.addWidget(self.title, 1)
        row.addWidget(self.clock)
        self.ask = vitral.small_button('Pedir', act(self.ask_menu), 'Pedir algo sobre esta ventana a Claude, ChatGPT o la IA de este PC')
        row.addWidget(self.ask)
        row.addWidget(vitral.small_button('–', act(native.minimize), 'Minimizar: se queda en la barra'))
        row.addWidget(self.back)
        row.addWidget(self.other)
        row.addWidget(vitral.small_button('✕', act(native.close), 'Cerrar la ventana'))

    def ask_menu(self, key):
        menu = QMenu(self)
        vitral.ask_rows(menu, self.owner, key)
        menu.exec(self.ask.mapToGlobal(self.ask.rect().topLeft() - QPoint(0, menu.sizeHint().height() + 6)))

    def fill(self, items, meta):
        self.bar.set_items(list(items))
        self.icon.setPixmap(app_icon(meta.get('app', '')).pixmap(QSize(18, 18)))
        self.title.setText(meta.get('title') or meta.get('app', 'Ventana'))
        self.clock.setText(time.strftime('%H:%M'))
        self.other.setVisible(len(self.owner.hub.windows) > 1)
        self.arrange()

    def arrange(self):
        self.bar.place()
        high, wide = 34 if self.compact else 38, min(560, self.width() - 40)
        self.head.setGeometry((self.width() - wide) // 2, 4, wide, high)
        self.update()

    def resizeEvent(self, _event):
        self.arrange()

    def solid(self):
        """Lo que se toca: el resto deja pasar el ratón a la ventana."""
        bar = self.bar.bar()
        return [self.head.geometry(), bar.adjusted(-20, -self.bar.over, 20, 40), QRect(0, self.height() - 3, self.width(), 3), QRect(bar.x(), self.head.geometry().bottom(), bar.width(), bar.y() - self.head.geometry().bottom())]

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        night = vitral.dark()
        rows = [QRectF(self.head.geometry())]
        path = QPainterPath()
        path.addRoundedRect(rows[0], rows[0].height() / 2, rows[0].height() / 2)
        paths = [path]
        if 'barra' in self.glass.rows:
            box, _c, r = self.glass.rows['barra']
            path = QPainterPath()
            path.addRoundedRect(box, r, r)
            if 'bulto' in self.glass.rows:
                bump = QPainterPath()
                bump.addRoundedRect(self.glass.rows['bulto'][0], 17, 17)
                path = path.united(bump)
            paths.append(path)
        for path in paths:
            box = path.boundingRect()
            body = QLinearGradient(box.topLeft(), box.bottomRight())
            body.setColorAt(0, QColor(24, 58, 74, 244) if night else QColor(246, 250, 247, 246))
            body.setColorAt(1, QColor(12, 34, 48, 244) if night else QColor(222, 236, 236, 246))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(body)
            p.drawPath(path)
            p.save()
            p.setClipPath(path)
            for k, color in enumerate(('#ff8f6b', '#25c0c8', '#f5b21d', '#9b6be0')):       # las piezas de color, casi nada
                tint = QColor(color)
                tint.setAlpha(34)
                p.setBrush(tint)
                x = box.x() + box.width() * (k + .15) / 4
                p.drawPolygon([QPointF(x, box.bottom()), QPointF(x + box.height() * 1.5, box.y()), QPointF(x + box.height() * 2.6, box.bottom())])
            p.restore()
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(255, 255, 255, 120 if night else 230), 1.3))
            p.drawPath(path)


class Asoma:
    """Lo que lleva la cuenta en cada pantalla: cuándo vigilar el borde, cuándo salir y cuándo irse."""

    def __init__(self, screen):
        self.screen, self.line, self.pane, self.frame, self.shown, self.key, self.dead = screen, None, None, None, False, None, False
        self.going = QTimer()
        self.going.setInterval(LINGER)
        self.going.timeout.connect(self.check)
        self.slide = QVariantAnimation()
        self.slide.setDuration(170)
        self.slide.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.slide.valueChanged.connect(self.moved)
        self.slide.finished.connect(self.settled)

    # ---------- montar ----------
    def build(self):
        sc = self.screen.sc
        wide = sc.geometry().width()
        self.line = Hilo(self.show)
        self.line.resize(wide, 2)
        float_over(self.line, sc, 'nimbo-asoma')
        self.pane = _window()
        self.pane.setWindowTitle('nimbo-asoma')
        self.frame = Marco(self.pane, self.screen)
        high = self.frame.bar.high + self.frame.bar.over + 8 + (44 if self.screen.compact else 50)
        self.pane.resize(wide, high)
        self.frame.setGeometry(0, 0, wide, high)
        float_over(self.pane, sc, 'nimbo-asoma')
        self.pane.enterEvent = lambda _e: self.going.stop()
        self.pane.leaveEvent = lambda _e: self.going.start()

    def sync(self, key):
        """key: la ventana maximizada que tapa esta pantalla, o None."""
        if self.dead:
            return
        if key and self.line is None:
            try:
                self.build()
            except (OSError, AttributeError, RuntimeError) as error:
                self.dead = True
                print('Ágora: la barra no puede salir encima ·', str(error)[:160], flush=True)
                return
        changed, self.key = key != self.key, key
        if self.line is None:
            return
        if key:
            if not self.line.isVisible():
                self.line.show()
            if self.shown:
                self.fill()
        elif changed or self.shown:
            self.line.wait.stop()
            self.line.hide()
            self.gone()
        if changed:
            self.screen.hub.share_city()

    def fill(self):
        self.frame.fill(self.screen.dock.items, self.screen.hub.native.clients.get(self.key) or {})
        area = QRegion()
        for box in self.frame.solid():
            area = area.united(QRegion(box))
        self.pane.setMask(area)

    # ---------- salir e irse ----------
    def show(self):
        if self.dead or not self.key or self.shown and self.slide.endValue() == 0:
            return
        self.pane.setStyleSheet(self.screen.styleSheet())
        self.shown = True
        self.fill()
        self.run(self.frame.height() if not self.pane.isVisible() else self.frame.y(), 0)
        self.pane.show()
        self.going.start()                                  # por si el ratón ya se ha ido cuando aparece
        self.screen.hub.share_city()

    def run(self, a, b):
        self.slide.stop()
        self.slide.setStartValue(int(a))
        self.slide.setEndValue(int(b))
        self.moved(a)
        self.slide.start()

    def moved(self, value):
        if self.frame is not None and not sip.isdeleted(self.frame):
            self.frame.move(0, int(value))

    def busy(self):
        """Con el ratón encima, arrastrando un icono o con un menú abierto, se queda."""
        popup = QApplication.activePopupWidget()
        return popup is not None or self.pane.underMouse() or self.frame.bar.moving

    def check(self):
        if not self.shown:
            return self.going.stop()
        if not self.busy():
            self.going.stop()
            self.run(self.frame.y(), self.frame.height())
        return None

    def settled(self):
        if self.slide.endValue() != 0:
            self.gone()

    def gone(self):
        was, self.shown = self.shown, False
        self.going.stop()
        self.slide.stop()
        if self.pane is not None and not sip.isdeleted(self.pane):
            self.pane.hide()
        if was:
            self.frame.bar.point(-1, None)
            self.screen.hub.share_city()

    def close(self):
        """La pantalla se va o se rehace."""
        self.dead, self.key, self.shown = True, None, False
        self.going.stop()
        self.slide.stop()
        for w in (self.line, self.pane):
            if w is not None and not sip.isdeleted(w):
                w.hide()
                w.deleteLater()
        self.line = self.pane = self.frame = None
