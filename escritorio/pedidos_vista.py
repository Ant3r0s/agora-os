"""Las piezas de «pedir»: ejemplos de cada edificio, dónde se guarda y la plaza con todo lo pedido."""
import time
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget

import pedidos
import vitral
import vitral_ciudad as ciudad
from conversacion import ChatView


def clear(box):
    while box.count():
        old = box.takeAt(0).widget()
        if old:
            old.hide()                                   # sin soltarlo: puede ser el botón que se está pulsando
            old.deleteLater()


def label(text, name='muted', wrap=True):
    w = QLabel(text)
    w.setObjectName(name)
    w.setTextFormat(Qt.TextFormat.PlainText)
    w.setWordWrap(wrap)
    return w


class Teja(QPushButton):
    """Un botón cuyo texto baja de línea y nunca ensancha la lámina."""

    def __init__(self, text, fn, tip='', note='', color=''):
        super().__init__()
        self.full = []
        self.setObjectName('teja')
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setAccessibleName(text + ('. ' + note if note else ''))
        self.setToolTip(tip)
        if color:
            self.setStyleSheet(f'QPushButton#teja{{border-left:4px solid {color};}}')
        v = QVBoxLayout(self)
        v.setContentsMargins(11, 6, 9, 6)
        v.setSpacing(0)
        self.rows = [label(text, 'tejaTexto')] + ([label(note)] if note else [])
        for w in self.rows:
            w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            v.addWidget(w)
        self.clicked.connect(lambda _=False: fn())

    def short(self):
        """En una sola línea: si no cabe, con puntos suspensivos."""
        self.full = [w.text() for w in self.rows]
        for w in self.rows:
            w.setWordWrap(False)
            w.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setFixedHeight(self.layout().sizeHint().height())
        return self

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.full:
            for w, text in zip(self.rows, self.full):
                w.setText(w.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, self.width() - 22))
            return
        self.setFixedHeight(self.layout().heightForWidth(self.width()))


class Ejemplos(QWidget):
    """Qué le puedes pedir a este edificio. Tocar uno lo deja escrito; no lo envía."""

    def __init__(self, key, use, color):
        super().__init__()
        self.rows, self.at, self.use, self.color = pedidos.examples(key), 0, use, color
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(5)
        top = QHBoxLayout()
        self.head = vitral.small_button('', lambda: self.fold(self.body.isVisibleTo(self)), 'Enseñar u ocultar los ejemplos')
        top.addWidget(self.head)
        top.addStretch()
        self.more = vitral.small_button('Otros ejemplos', self.turn, 'Ver otras cosas que puedes pedir')
        self.more.setVisible(len(self.rows) > 3)
        top.addWidget(self.more)
        v.addLayout(top)
        self.body = QWidget()
        self.box = QVBoxLayout(self.body)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(5)
        v.addWidget(self.body)
        self.turn(0)
        self.fold(False)

    def turn(self, step=3):
        self.at = (self.at + step) % max(1, len(self.rows))
        clear(self.box)
        for text in self.rows[self.at:self.at + 3]:
            self.box.addWidget(Teja(text, lambda t=text: self.use(t), 'Ponerlo en el mensaje. Puedes cambiarlo antes de enviar', color=self.color))

    def fold(self, away=True):
        self.body.setVisible(not away)
        self.more.setVisible(not away and len(self.rows) > 3)
        self.head.setText('Ejemplos ▸' if away else 'Qué puedes pedirle ▾')


class Destino(QWidget):
    """Dónde se guarda lo que salga de una petición: recomendaciones, otra carpeta o nada."""

    def __init__(self, toast, team=(), columns=2, session=None):
        super().__init__()
        self.session = session
        self.toast, self.team, self.columns, self.text, self.folder, self.touched, self.rows = toast, list(team), columns, '', None, False, None
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(5)
        top = QHBoxLayout()
        top.setSpacing(4)
        self.head = vitral.small_button('', lambda: self.fold(self.body.isVisibleTo(self)), '')
        self.head.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.head.setStyleSheet('text-align:left;')
        top.addWidget(self.head, 1)
        top.addWidget(vitral.small_button('Otra…', self.other, 'Elegir cualquier carpeta'))
        self.none = vitral.small_button('Sin archivos', lambda: self.choose(None), 'Que conteste en la conversación, sin crear archivos')
        self.none.setCheckable(True)
        top.addWidget(self.none)
        v.addLayout(top)
        self.body = QWidget()
        self.grid = QGridLayout(self.body)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(5)
        for c in range(columns):
            self.grid.setColumnStretch(c, 1)
        v.addWidget(self.body)
        self.wait = QTimer(self)
        self.wait.setSingleShot(True)
        self.wait.setInterval(350)
        self.wait.timeout.connect(self.suggest)
        self.suggest()

    def about(self, text, team=None):
        """Lo que se está escribiendo afina las recomendaciones, sin cambiar lo que ya se eligió a mano."""
        self.text = text
        if team is not None:
            self.team = list(team)
        self.wait.start()

    def suggest(self):
        self.wait.stop()
        try:
            rows = pedidos.recommend(self.text, self.team)
            at = Path(self.session.conv['cwd']) if self.session else pedidos.HOME
            if at != pedidos.HOME and 'Especialistas' not in at.parts and at.is_dir():      # ya elegida: es la buena mientras no digas otra cosa
                rows = [(at, 'Donde trabaja ahora'), *(x for x in rows if x[0] != at)][:4]
        except OSError as error:
            return self.toast('Carpetas', str(error))
        if not self.touched:
            self.folder = rows[0][0] if rows else None
        if rows != self.rows:
            self.rows = rows
            self.paint()
        else:
            self.mark()

    def paint(self):
        clear(self.grid)
        self.tiles = []
        for k, (path, why) in enumerate(self.rows):
            tile = Teja(pedidos.name_of(path), lambda p=path: self.choose(p), pedidos.name_of(path) + '\n' + pedidos.short(path) + ('' if path.exists() else '\nSe creará al enviar'), why).short()
            tile.setCheckable(True)
            tile.path = path
            self.tiles.append(tile)
            self.grid.addWidget(tile, k // self.columns, k % self.columns, Qt.AlignmentFlag.AlignTop)
        self.mark()

    def mark(self):
        for tile in self.tiles:
            tile.setChecked(tile.path == self.folder)
        self.none.setChecked(self.folder is None)
        where = 'Sin archivos: solo contesta' if self.folder is None else 'Se guarda en ' + pedidos.name_of(self.folder)
        self.head.setText(where + (' ▾' if self.body.isVisibleTo(self) else ' ▸'))
        self.head.setToolTip('' if self.folder is None else pedidos.short(self.folder))

    def choose(self, folder):
        self.folder, self.touched = Path(folder) if folder else None, True
        self.mark()

    def other(self):
        start = self.folder if self.folder and self.folder.is_dir() else pedidos.bases()['documentos']
        path = QFileDialog.getExistingDirectory(self, '¿Dónde lo guardo?', str(start))
        if path:
            self.choose(path)

    def fold(self, away=True):
        self.body.setVisible(not away)
        self.mark()

    def reset(self):
        self.touched, self.text = False, ''
        self.suggest()

    def prepare(self, session, text, team=(), part='', shared=False, note=True):
        """Justo antes de enviar: deja lista la carpeta y devuelve lo que se le dice a la IA. None: no se pudo."""
        self.text = text
        if self.wait.isActive():
            self.suggest()
        if self.folder is not None and self.touched:
            try:
                pedidos.settle(session, self.folder / part if part else self.folder)
            except (OSError, ValueError) as error:
                self.toast('No puedo guardar ahí', str(error))
                return None
        if note:
            pedidos.record(session.conv['id'], text, self.folder, team or self.team)
        return pedidos.orders(self.folder, shared, part)


class Charla(ChatView):
    """La conversación con un especialista o una IA, con la carpeta a la vista."""

    def __init__(self, sesion, toast, hint='', compact=False, team=()):
        super().__init__(sesion, toast, hint, compact)
        self.place = Destino(toast, team, session=sesion)
        root = self.layout()
        root.insertWidget(root.count() - 2, self.place)
        self.folder.hide()                               # lo mismo, dicho dos veces
        self.input.textChanged.connect(lambda: self.place.about(self.input.toPlainText()))

    def use(self, text):
        self.input.setPlainText(text)
        cursor = self.input.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.input.setTextCursor(cursor)
        self.input.setFocus()

    def dispatch(self, text, files):
        """Manda el mensaje. Quien necesite añadir algo (una ventana unida, el motor) lo cambia."""
        orders = self.orders(text)
        return orders is not None and self.s.send(text, files, context=orders)

    def orders(self, text):
        """Dónde guardar, y lo que la conversación tuviera pendiente de contar."""
        orders = self.place.prepare(self.s, text)
        return None if orders is None else '\n'.join(filter(None, (self.s.context, orders)))

    def send(self):
        text = self.input.toPlainText().strip()
        if not text and not self.files:
            self.toast('Conversación', 'Escribe primero qué necesitas.')
            return self.input.setFocus()
        if not self.dispatch(text, list(self.files)):
            return self.input.setFocus()
        self.input.clear()
        self.files = []
        self.show_files()
        self.place.fold()
        self.refresh_bar()
        return self.sent_one()

    def sent_one(self):
        """Ya se ha enviado."""


def ago(at):
    t, now = time.localtime(at), time.localtime()
    clock = time.strftime('%H:%M', t)
    if t[:3] == now[:3]:
        return 'Hoy, ' + clock
    if t[:3] == time.localtime(time.time() - 86400)[:3]:
        return 'Ayer, ' + clock
    return time.strftime('%d/%m, ', t) + clock


def color_of(row):
    known = [k for k in row['team'] if k in ciudad.BY_ID]
    if known:
        return ciudad.BY_ID[known[0]]['col']
    return ciudad.CLAUDE if any(m.startswith('claude') for m in row['motor']) else ciudad.LOCAL if 'local' in row['motor'] else ciudad.GPT if 'codex' in row['motor'] else '#ffd38a'


SOURCES = {'telegram': 'Telegram', 'telegram-codex': 'Telegram', 'encargo': 'Encargos', 'centro': 'Ágora', 'voz': 'Por voz'}


class Pedidos(QFrame):
    """La plaza por dentro: todo lo que has pedido, quién lo hizo y dónde está."""
    PAGE = 25

    def __init__(self, screen):
        super().__init__(screen)
        from vitral_escritorio import _Quiet
        self.screen, self.key, self.name, self.color, self.session = screen, 'pedidos', 'Tus pedidos', ciudad.PLAZA['col'], _Quiet()
        self.seen, self.only, self.many = None, 'todo', self.PAGE
        self.setObjectName('lamina')
        v = QVBoxLayout(self)
        v.setContentsMargins(16, 10, 16, 12)
        v.setSpacing(8)
        row = QHBoxLayout()
        title = QLabel(self.name)
        title.setObjectName('laminaTitulo')
        row.addWidget(title, 1)
        row.addWidget(vitral.small_button('Cerrar ✕', lambda: screen.close_compa('pedidos'), 'Cerrar (Esc)'))
        v.addLayout(row)
        self.input = QLineEdit()
        self.input.setPlaceholderText('Buscar por lo que pediste, un edificio o un archivo')
        self.input.setAccessibleName('Buscar en tus pedidos')
        self.input.setClearButtonEnabled(True)
        self.input.textChanged.connect(lambda _: self.paint())
        v.addWidget(self.input)
        line = QHBoxLayout()
        line.setSpacing(4)
        self.kinds = {}
        for key, text in (('todo', 'Todo'), ('marcha', 'En marcha'), ('archivos', 'Con archivos'), ('fallo', 'Sin terminar')):
            b = vitral.small_button(text, lambda k=key: self.filter(k))
            b.setCheckable(True)
            self.kinds[key] = b
            line.addWidget(b)
        line.addStretch()
        v.addLayout(line)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        self.box = QVBoxLayout(inner)
        self.box.setContentsMargins(0, 0, 6, 0)
        self.box.setSpacing(8)
        area.setWidget(inner)
        v.addWidget(area, 1)
        self.setFixedWidth(360 if screen.compact else 470)
        self.filter('todo')

    def filter(self, key):
        self.only, self.many = key, self.PAGE
        for k, b in self.kinds.items():
            b.setChecked(k == key)
        self.paint()

    def update_quota(self, _state):
        """Cada segundo: solo se repinta si hay algo nuevo."""
        mark = repr([(r['id'], r['busy'], r['fail'], r['answer'][:40], r['files'], r['team'], r.get('wait')) for r in self.screen.hub.pedidos])
        if mark != self.seen:
            self.seen = mark
            self.paint()

    def rows(self):
        find = pedidos.plain(self.input.text()).split()
        keep = {'todo': lambda r: True, 'marcha': lambda r: r['busy'], 'archivos': lambda r: r['files'], 'fallo': lambda r: r['fail']}[self.only]
        words = lambda r: pedidos.plain(' '.join([r['text'], self.who(r), r['folder'], *(Path(f).name for f in r['files'])]))
        return [r for r in self.screen.hub.pedidos if keep(r) and all(w in words(r) for w in find)]

    @staticmethod
    def who(r):
        places = [ciudad.BY_ID[k]['lugar'] for k in r['team'] if k in ciudad.BY_ID]
        minds = list(dict.fromkeys('Claude' if m.startswith('claude') else {'local': 'IA local', 'openrouter': 'IA gratuita', 'reserva': 'Ágora'}.get(m, 'ChatGPT') for m in r['motor'] if m))
        return ', '.join(places[:4] + ([f'{len(places) - 4} más'] if len(places) > 4 else []) or [SOURCES.get(r['slot'], '')]) + (' · ' + ' y '.join(minds) if minds else '')

    def paint(self):
        clear(self.box)
        while self.box.count():
            self.box.takeAt(0)
        rows = self.rows()
        if not rows:
            self.box.addWidget(label({'todo': 'Aún no has pedido nada. Toca un edificio, o el botón Pedir de la barra, y lo que pidas quedará aquí.', 'marcha': 'Ahora mismo no hay nada en marcha.',
                                      'archivos': 'Todavía no hay pedidos con archivos.', 'fallo': 'Todo lo que has pedido terminó.'}[self.only] if not self.input.text() else 'No hay pedidos con esas palabras.'))
        for r in rows[:self.many]:
            self.box.addWidget(self.card(r))
        if len(rows) > self.many:
            self.box.addWidget(vitral.small_button(f'Ver más antiguos ({len(rows) - self.many})', self.further))
        self.box.addStretch()

    def further(self):
        self.many += self.PAGE
        self.paint()

    def card(self, r):
        card = QFrame()
        card.setObjectName('pedido')
        card.setStyleSheet(f'QFrame#pedido{{border-left:5px solid {color_of(r)};}}')
        v = QVBoxLayout(card)
        v.setContentsMargins(12, 9, 10, 9)
        v.setSpacing(4)
        text = ' '.join(r['text'].split())
        name = label(text if len(text) < 150 else text[:148] + '…', 'pedidoTexto')
        name.setToolTip(r['text'][:900])
        v.addWidget(name)
        v.addWidget(label(' · '.join(filter(None, (ago(r['at']), self.who(r).strip(' ·'))))))
        state = r['wait'] if r.get('wait') else 'En marcha' if r['busy'] else 'No terminó: ' + r['fail'][:110] if r['fail'] else ''
        if state:
            v.addWidget(label(state, 'pedidoAviso' if r['fail'] and not r['busy'] else 'pedidoVivo'))
        for f in r['files'][:3]:
            v.addWidget(Teja(Path(f).name, lambda p=f: self.open(p), pedidos.short(f), 'en ' + Path(f).parent.name))
        if len(r['files']) > 3:
            v.addWidget(label(f"y {len(r['files']) - 3} archivos más"))
        foot = QHBoxLayout()
        foot.setSpacing(3)
        folder = r['folder'] or (str(Path(r['files'][0]).parent) if r['files'] else '')
        if folder and Path(folder).is_dir():
            foot.addWidget(vitral.small_button('Carpeta', lambda: self.open(folder), pedidos.short(folder)))
        if r['slot'] == 'encargo' or r['slot'] == 'centro' or r['slot'] in ciudad.BY_ID or r['slot'] in ('vidrio-claude', 'vidrio-gpt', 'vidrio-local'):
            foot.addWidget(vitral.small_button('Conversación' if r['conv'] else 'Encargo', lambda: self.follow(r)))
        foot.addWidget(vitral.small_button('Repetir', lambda: self.again(r), 'Dejarlo escrito en Pedir, para cambiarlo o enviarlo'))
        foot.addStretch()
        v.addLayout(foot)
        return card

    def open(self, path):
        if not Path(path).exists():
            return self.screen.toast('Tus pedidos', 'Ya no está ahí: ' + pedidos.short(path))
        return QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def follow(self, r):
        s, slot = self.screen, r['slot']
        if slot == 'encargo':
            return s.page('advanced')
        session = s.hub.sesion(slot)
        if session.conv['id'] != r['conv'] and not session.open(r['conv']):
            return s.toast('Tus pedidos', 'Esa conversación está ocupada con otra cosa. Espera a que termine.')
        return s.page('chat') if slot == 'centro' else s.open_compa(slot[7:] if slot.startswith('vidrio-') else slot)

    def again(self, r):
        box = self.screen.pedir
        if not box.isVisible():
            box.toggle()
        box.input.setText(' '.join(r['text'].split()))
        box.input.setFocus()
