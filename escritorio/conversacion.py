"""La conversación de Ágora: una sesión completa de Codex o de Claude, con sus herramientas a la vista.

`Sesion` hace el trabajo y es única por canal; `ChatView` solo la muestra, así que puede haber una en cada pantalla.
"""
import difflib
import html
import threading
import time
from pathlib import Path

from PyQt6.QtCore import QObject, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QCursor, QImage
from PyQt6.QtWidgets import (QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QMenu, QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QTextBrowser,
                             QVBoxLayout, QWidget)

import nimbo_agente as agente
from nimbo_equipo import TEAM

HOME = Path.home()
MARK = {'': '◌', True: '✓', False: '✕'}


class Sesion(QObject):
    event = pyqtSignal(dict)
    changed = pyqtSignal()          # otra conversación, otro estado o cambios hechos desde fuera

    def __init__(self, hub, slot='centro'):
        super().__init__()
        self.hub, self.slot, self.turn, self.queue, self.context = hub, slot, None, [], ''
        self.live, self.last, self.plan, self.stamp = '', '', [], 0.0
        self.conv = agente.current(slot)
        self.event.connect(self.on_event)

    @property
    def busy(self):
        return self.turn is not None

    @property
    def path(self):
        return agente.STATE / (self.conv['id'] + '.jsonl')

    def mtime(self):
        try:
            return self.path.stat().st_mtime
        except OSError:
            return 0.0

    def rows(self):
        return agente.transcript(self.conv['id'])

    def send(self, text, files=(), route=None, context=''):
        text = text.strip()
        if not text and not files:
            return False
        if self.busy:
            self.queue.append((text, list(files), route, context))
            self.changed.emit()
            return True
        self.live, self.plan = '', []
        import nimbo_llaves
        import reserva
        route, words = route or self.hub.route, text or 'Mira los archivos adjuntos.'
        if route == 'local' or str(route).startswith(('claude', 'codex')) and reserva.active():      # la IA local, o sin cuota: Ágora se apaña o lo deja en cola
            turn = self.turn = reserva.Turno(self.conv, words, files, route, self.event.emit, context=context or self.context)
            turn.launch, turn.cables, turn.hands = self.hub.launch_app, self.hub.pull_named, self.hub.hands(self)
        else:
            turn = self.turn = nimbo_llaves.guard(agente.Turn(self.conv, words, files, route, self.event.emit, context=context or self.context))
        self.context = ''

        def work():
            try:
                turn.run()
            except Exception as error:
                if reserva.rescue(turn, error):
                    self.event.emit({'t': 'aviso', 'text': 'Se ha acabado la cuota de las dos IA. Lo he puesto en cola y seguirá solo desde donde estaba.'})
                else:
                    self.event.emit({'t': 'fallo', 'text': str(error)[:400]})
            self.event.emit({'t': 'libre'})
        threading.Thread(target=work, daemon=True).start()
        self.event.emit({'t': 'tu', 'text': turn.text, 'files': [str(f) for f in files]})
        return True

    def on_event(self, e):
        if e['t'] == 'texto':
            self.live += e['text']
        elif e['t'] == 'plan':
            self.plan = e['steps']
        elif e['t'] != 'fin' and self.live:
            self.last, self.live = self.live, ''
        if e['t'] == 'libre':
            self.turn = None
            self.conv, self.stamp = agente.load(self.conv['id']) or self.conv, self.mtime()
            if self.queue:
                self.send(*self.queue.pop(0))

    def stop(self):
        self.queue.clear()
        if self.turn:
            self.turn.stop()
        else:
            agente.halt(self.conv['id'])

    def look(self):
        """Lo que haya pasado desde Telegram o la voz en esta misma conversación."""
        if self.busy:
            return
        ident = agente._slots().get(self.slot)
        if ident and ident != self.conv['id']:
            self.open(ident)
        elif self.mtime() > self.stamp:
            self.stamp = self.mtime()
            self.changed.emit()

    def open(self, ident):
        if self.busy:
            return False
        conv = agente.load(ident)
        if not conv:
            return False
        agente.use(self.slot, ident)
        self.conv, self.live, self.plan, self.stamp = conv, '', [], 0.0
        self.stamp = self.mtime()
        self.changed.emit()
        return True

    def new(self):
        if self.busy:
            return False
        self.context = ''
        return self.open(agente.create(self.slot)['id'])

    def configure(self, **changes):
        if self.busy:
            raise ValueError('Espera a que termine para cambiarlo.')
        self.conv = agente.configure(self.conv['id'], **changes)
        self.changed.emit()


def button(text, action, tip='', primary=False):
    b = QPushButton(text)
    b.clicked.connect(lambda _=False: action())
    if tip:
        b.setToolTip(tip)
        b.setAccessibleName(tip)
    if primary:
        b.setObjectName('primary')
    return b


def colored(detail):
    """Cambios en verde y rojo; lo demás, tal cual."""
    rows = []
    for line in detail.splitlines()[:600]:
        tone = 'background-color:#dff3e4;' if line.startswith('+') else 'background-color:#fbe3e6;' if line.startswith('-') else ''
        rows.append(f'<div style="white-space:pre-wrap;{tone}">{html.escape(line) or "&nbsp;"}</div>')
    return '<div style="font-family:monospace;font-size:11px;">' + ''.join(rows) + '</div>'


def compact_diff(detail):
    old = [r[2:] for r in detail.splitlines() if r.startswith('- ')]
    new = [r[2:] for r in detail.splitlines() if r.startswith('+ ')]
    if not old or len(old) + len(new) > 1500:
        return detail
    return '\n'.join(r for r in difflib.ndiff(old, new) if not r.startswith('?'))


class Text(QTextBrowser):
    """Respuesta con formato que ocupa justo lo que necesita."""

    def __new__(cls, *args):
        from nimbo_visuales import RichBubble
        view = RichBubble()
        view.setOpenExternalLinks(True)
        view.setFrameShape(QFrame.Shape.NoFrame)
        view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        view.setStyleSheet('QTextBrowser{background:transparent;border:0;padding:0;font-size:13px;}')
        return view


class Fold(QFrame):
    """Una herramienta: una línea que se abre para ver la orden, los cambios y el resultado."""

    def __init__(self, row):
        super().__init__()
        self.row, self.ok, self.output, self.body = row, '', '', None
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(2)
        self.head = QPushButton()
        self.head.setCursor(Qt.CursorShape.PointingHandCursor)
        self.head.setStyleSheet('QPushButton{background:transparent;border:0;text-align:left;padding:3px 4px;color:#4b6b82;font-weight:normal;}QPushButton:hover{color:#174e77;}')
        self.head.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.head.clicked.connect(lambda _=False: self.toggle())
        self.box.addWidget(self.head)
        self.paint()

    def paint(self):
        row = self.row
        text = MARK[self.ok] + '  ' + (row['agente'] + ' · ' if row.get('agente') else '') + ' '.join(row['text'].split())
        if self.ok is False:
            self.head.setStyleSheet(self.head.styleSheet().replace('#4b6b82', '#a23f5c'))
        self.head.setText(text[:220] + ('  ▾' if self.body else ''))
        self.head.setToolTip('Ver la orden y su resultado')

    def finish(self, ok, output):
        self.ok, self.output = ok, output
        if self.body:
            self.toggle(); self.toggle()
        self.paint()

    def toggle(self):
        if self.body:
            self.body.deleteLater()
            self.body = None
        else:
            self.body = QTextBrowser()
            detail = self.row.get('detail') or ''
            if self.row.get('name') in ('Edit', 'MultiEdit'):
                detail = compact_diff(detail)
            parts = [colored(detail)] if detail.strip() else []
            if self.output.strip():
                parts.append('<hr>' + '<pre style="white-space:pre-wrap;font-size:11px;">' + html.escape(self.output) + '</pre>')
            self.body.setHtml(''.join(parts) or 'Sin más detalle.')
            self.body.setFixedHeight(min(300, max(54, int(self.body.document().size().height()) + 34, 17 * (detail.count('\n') + self.output.count('\n') + 3))))
            self.box.addWidget(self.body)
        self.paint()


class Steps(QFrame):
    """Herramientas seguidas. Al terminar se recogen en una línea."""

    def __init__(self):
        super().__init__()
        self.setStyleSheet('QFrame#steps{background:rgba(255,255,255,130);border:1px solid #dbe7ef;border-radius:9px;}')
        self.setObjectName('steps')
        box = QVBoxLayout(self)
        box.setContentsMargins(8, 3, 8, 3)
        box.setSpacing(0)
        self.head = QPushButton()
        self.head.setStyleSheet('QPushButton{background:transparent;border:0;text-align:left;padding:3px 4px;color:#35566e;}')
        self.head.clicked.connect(lambda _=False: self.show_all(not self.open))
        box.addWidget(self.head)
        self.inside = QWidget()
        self.list = QVBoxLayout(self.inside)
        self.list.setContentsMargins(0, 0, 0, 0)
        self.list.setSpacing(0)
        box.addWidget(self.inside)
        self.folds, self.open = [], True

    def add(self, fold):
        self.folds.append(fold)
        self.list.addWidget(fold)
        self.show_all(self.open)

    def show_all(self, value):
        self.open = value
        bad = sum(f.ok is False for f in self.folds)
        self.head.setVisible(len(self.folds) > 2)
        self.head.setText(('▾ ' if value else '▸ ') + f'{len(self.folds)} pasos' + (f' · {bad} con fallo' if bad else '') + ('' if value else '  ·  ' + self.folds[-1].row['text'][:90]))
        self.inside.setVisible(value or len(self.folds) <= 2)


class Changes(QFrame):
    """Archivos tocados en un turno, con vuelta atrás."""

    def __init__(self, row, conv, toast):
        super().__init__()
        self.row, self.conv, self.toast, self.back = row, conv, toast, False
        self.setObjectName('changes')
        self.setStyleSheet('QFrame#changes{background:#eef8f1;border:1px solid #b9dcc4;border-radius:9px;}')
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        line = QHBoxLayout(self)
        line.setContentsMargins(12, 5, 6, 5)
        self.label = QLabel(row['text'])
        self.label.setTextFormat(Qt.TextFormat.PlainText)
        self.label.setWordWrap(True)
        self.label.setToolTip('\n'.join(c['tipo'] + ': ' + c['path'] for c in row.get('archivos', [])))
        line.addWidget(self.label, 1)
        self.action = button('↩ Deshacer', self.undo, 'Devolver estos archivos a como estaban. No deshace lo que haya hecho una orden de terminal.')
        line.addWidget(self.action)

    def undo(self):
        import nimbo_copias
        try:
            message = nimbo_copias.undo(self.conv, self.row['turno'])
            self.back = not self.back
            self.action.setText('↪ Rehacer' if self.back else '↩ Deshacer')
        except (OSError, ValueError) as error:
            message = str(error)
        self.toast('Archivos', message)


class Question(QFrame):
    """Permiso o pregunta, dentro del hilo."""

    def __init__(self, row, done):
        super().__init__()
        self.row = row
        self.setObjectName('ask')
        self.setStyleSheet('QFrame#ask{background:#fff4d9;border:1px solid #d9a24a;border-radius:12px;}')
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        box = QVBoxLayout(self)
        box.setContentsMargins(14, 10, 14, 10)
        who = QLabel(('Ágora te pide permiso' if row['options'][0][0] == 'si' else 'Ágora te pregunta'))
        who.setStyleSheet('color:#8a6420;font-size:11px;font-weight:bold;')
        who.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        box.addWidget(who)
        title = QLabel(row['text'])
        title.setTextFormat(Qt.TextFormat.PlainText)
        title.setWordWrap(True)
        title.setStyleSheet('color:#5c4010;font-weight:bold;font-size:13px;')
        box.addWidget(title)
        if row['detail'].strip():
            detail = QTextBrowser()
            detail.setHtml(colored(compact_diff(row['detail'])))
            detail.setFixedHeight(min(240, 34 + 17 * (row['detail'].count('\n') + 1 + len(row['detail']) // 110)))
            box.addWidget(detail)
        line = QHBoxLayout()
        box.addLayout(line)
        for value, label in row['options']:
            line.addWidget(button(label, lambda v=value: done(row['id'], v), primary=value == 'si'))
        line.addStretch()


class Composer(QPlainTextEdit):
    sent = pyqtSignal()
    dropped = pyqtSignal(list)

    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        self.setTabChangesFocus(True)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setStyleSheet('QPlainTextEdit{font-size:13px;}')
        self.textChanged.connect(self.fit)
        self.fit()

    def fit(self):
        lines = sum(max(1, self.document().findBlockByNumber(i).layout().lineCount()) for i in range(min(9, self.document().blockCount())))
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded if lines > 8 else Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFixedHeight(30 + self.fontMetrics().lineSpacing() * max(1, min(8, lines)))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self.sent.emit()
        else:
            super().keyPressEvent(event)

    def canInsertFromMimeData(self, data):
        return data.hasImage() or data.hasUrls() or super().canInsertFromMimeData(data)

    def insertFromMimeData(self, data):
        files = [u.toLocalFile() for u in data.urls() if u.isLocalFile()] if data.hasUrls() else []
        if not files and data.hasImage():
            image = QImage(data.imageData())
            folder = HOME / '.cache/nimbo/adjuntos'
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            target = folder / time.strftime('imagen-%Y%m%d-%H%M%S.png')
            files = [str(target)] if image.save(str(target)) else []
        if files:
            self.dropped.emit(files)
        else:
            super().insertFromMimeData(data)


class ChatView(QWidget):
    agentOpened = pyqtSignal(dict)

    def __init__(self, sesion, toast, hint='', compact=False):
        super().__init__()
        self.s, self.toast, self.files, self.items, self.asks = sesion, toast, [], [], {}
        self.steps, self.folds, self.reply, self.follow = None, {}, None, True
        self.hint = hint or 'Pide lo que necesites: «¿cómo va la RAM?», «arregla este script», «cambia el color de Ágora»…'
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)
        top = QHBoxLayout()
        top.setSpacing(5)
        self.title = QLabel()
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        self.title.setStyleSheet('font-weight:bold;font-size:14px;color:#25483e;')
        self.title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        top.addWidget(self.title, 1)
        top.addWidget(button('＋ Nueva', self.new, 'Empezar otra conversación. Esta se guarda.'))
        top.addWidget(button('Historial', self.history, 'Volver a una conversación anterior'))
        root.addLayout(top)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        self.column = QVBoxLayout(body)
        self.column.setContentsMargins(4, 4, 12, 4)
        self.column.setSpacing(9)
        self.column.addStretch(1)
        self.scroll.setWidget(body)
        root.addWidget(self.scroll, 1)
        bar = self.scroll.verticalScrollBar()
        bar.rangeChanged.connect(lambda _, top_: bar.setValue(top_) if self.follow else None)
        bar.valueChanged.connect(lambda v: setattr(self, 'follow', v >= bar.maximum() - 30))
        self.plan = QLabel()
        self.plan.setWordWrap(True)
        self.plan.setStyleSheet('background:#eff4eb;border:1px solid #cfdfd1;border-radius:9px;padding:7px 10px;')
        root.addWidget(self.plan)
        self.status = QLabel()
        self.status.setObjectName('muted')
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        root.addWidget(self.status)
        self.chips = QHBoxLayout()
        self.chips.setSpacing(4)
        root.addLayout(self.chips)
        line = QHBoxLayout()
        self.input = Composer()
        self.input.setPlaceholderText('Escribe a Ágora… Mayúsculas + Intro para otra línea')
        self.input.sent.connect(self.send)
        self.input.dropped.connect(self.attach)
        line.addWidget(self.input, 1)
        self.go = button('Enviar', self.send, 'Enviar (Intro). Mayúsculas + Intro: otra línea', True)
        self.halt = button('■ Detener', self.s.stop, 'Detener lo que está haciendo')
        self.halt.setObjectName('danger')
        line.addWidget(self.go, alignment=Qt.AlignmentFlag.AlignBottom)
        line.addWidget(self.halt, alignment=Qt.AlignmentFlag.AlignBottom)
        root.addLayout(line)
        foot = QHBoxLayout()
        foot.setSpacing(5)
        foot.addWidget(button('📎', self.pick, 'Adjuntar archivos. También puedes arrastrarlos o pegar una imagen'))
        self.folder = button('', self.choose_folder, 'Carpeta en la que trabaja')
        foot.addWidget(self.folder)
        self.mode = QComboBox()
        for key, name in agente.MODES.items():
            self.mode.addItem(name, key)
        self.mode.setToolTip('Cuánto pregunta antes de actuar. En automático, el propio motor revisa cada acción y te pregunta lo delicado.')
        self.mode.setMinimumContentsLength(28)
        self.mode.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.mode.activated.connect(lambda _: self.set_mode())
        foot.addWidget(self.mode)
        foot.addStretch()
        self.compact = compact
        root.addLayout(foot)
        self.beat = QTimer(self)
        self.beat.setInterval(110)
        self.beat.timeout.connect(self.stream)
        self.watch = QTimer(self)
        self.watch.setInterval(500)
        self.watch.timeout.connect(self.tick)
        self.s.event.connect(self.on_event)
        self.s.changed.connect(self.reload)
        self.reload(True)

    # ----- mostrar -----
    def showEvent(self, event):
        super().showEvent(event)
        self.watch.start()
        self.s.look()
        self.input.setFocus()

    def hideEvent(self, event):
        super().hideEvent(event)
        self.watch.stop()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        for item in self.items:
            if hasattr(item, 'set_reply'):
                self.fit(item)

    def fit(self, view):
        width = max(200, self.scroll.viewport().width() - 26)
        view.document().setTextWidth(width)
        view.setFixedHeight(int(view.document().size().height()) + 8)

    def add(self, widget, align=None):
        self.column.insertWidget(self.column.count() - 1, widget, 0, align) if align else self.column.insertWidget(self.column.count() - 1, widget)
        self.items.append(widget)
        if len(self.items) > 260:
            old = self.items.pop(0)
            old.deleteLater()
        return widget

    def reload(self, first=False):
        if self.s.busy and not first:
            return self.refresh_bar()
        for item in self.items:
            item.deleteLater()
        self.items, self.asks, self.folds, self.steps, self.reply, self.follow = [], {}, {}, None, None, True
        rows = self.s.rows()
        if not rows:
            empty = self.add(QLabel(self.hint))
            empty.setObjectName('muted')
            empty.setWordWrap(True)
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for row in rows:
            self.row(row)
        if self.s.busy:
            self.on_event({'t': 'texto'})
        else:
            self.close_steps()
        self.refresh_bar()

    def row(self, row):
        kind = row.get('rol') or row['t']
        if kind == 'herramienta':
            old = self.folds.get(row.get('id'))
            if old:                       # el mismo paso, ahora con sus detalles
                old.row = row
                return old.paint()
            if self.steps is None:
                self.steps = self.add(Steps())
            fold = self.folds[row.get('id')] = Fold(row)
            return self.steps.add(fold)
        if kind == 'resultado':
            fold = self.folds.get(row.get('id'))
            return fold.finish(row.get('ok', True), row.get('text', '')) if fold else None
        if kind == 'permiso' and self.steps is not None:
            return None                   # queda guardado; en pantalla basta con el resultado del paso
        self.close_steps()
        if kind == 'tu':
            files = [Path(f).name for f in row.get('files', [])]
            label = QLabel(row['text'] + ('\n📎 ' + ', '.join(files) if files else ''))
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setWordWrap(len(row['text']) > 60)
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            label.setStyleSheet('background:#dbeadf;border:1px solid #abc6b1;border-radius:12px;padding:8px 11px;font-size:13px;')
            holder = QWidget()
            line = QHBoxLayout(holder)
            line.setContentsMargins(60, 0, 0, 0)
            long = len(row['text']) > 60 or '\n' in row['text']
            holder.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            if not long:
                line.addStretch()
            line.addWidget(label, 1 if long else 0)
            return self.add(holder)
        if kind == 'nimbo':
            view = self.add(Text())
            view.set_reply(row['text'])
            return self.fit(view)
        if kind == 'agente':
            role = TEAM.get(row.get('role'), TEAM['nuevo'])
            b = button(f"  {row.get('agente', 'Ayudante')} · {role.title.capitalize()}   {row['text'][:150]}   →", lambda r=row: self.agentOpened.emit(r), 'Entrar en su edificio')
            b.setStyleSheet(f'QPushButton{{text-align:left;border:1px solid {role.color};border-left:5px solid {role.color};background:#fafbf7;border-radius:9px;padding:7px;}}')
            b.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            return self.add(b)
        if kind == 'informe':
            fold = Fold({'text': 'Informe de ' + row.get('agente', 'un ayudante')})
            fold.finish(True, row['text'])
            return self.add(fold)
        if kind == 'cambios':
            return self.add(Changes(row, self.s.conv['id'], self.toast))
        if kind in ('aviso', 'permiso', 'fallo', 'relevo'):
            label = self.add(QLabel(row['text']))
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setWordWrap(True)
            label.setStyleSheet('color:#5d4a93;font-weight:bold;' if kind == 'relevo' else 'color:#a23f5c;' if kind != 'permiso' else 'color:#7a6a45;font-size:11px;')
        return None

    def example(self, markdown):
        view = self.add(Text())
        view.set_reply('*Ejemplo visual con datos ficticios*\n\n' + markdown)
        self.fit(view)

    def close_steps(self):
        if self.steps is not None:
            self.steps.show_all(len(self.steps.folds) <= 2)
            self.steps = None

    def on_event(self, e):
        kind = e['t']
        if kind == 'texto':
            if self.reply is None and self.s.live.strip():
                self.close_steps()
                self.reply = self.add(Text())
            if not self.beat.isActive():
                self.beat.start()
            return
        if kind in ('plan', 'fin', 'libre'):
            self.stream()
            if kind != 'plan':
                self.settle()
                self.close_steps()
            return self.refresh_bar()
        self.settle()
        if kind == 'tu' and len(self.items) == 1 and isinstance(self.items[0], QLabel):
            self.items.pop().deleteLater()
        if kind == 'fallo' and self.items and isinstance(self.items[-1], QLabel) and self.items[-1].text()[:80] == e['text'][:80]:
            return
        if kind == 'tu':
            self.follow = True
        self.row(e)
        self.refresh_bar()

    def stream(self):
        self.beat.stop()
        if self.reply is not None and self.s.live.strip():
            self.reply.set_reply(self.s.live.strip())
            self.fit(self.reply)

    def settle(self):
        """Fija el texto que se estaba escribiendo: lo siguiente va debajo."""
        self.beat.stop()
        if self.reply is not None:
            self.reply.set_reply((self.s.live or self.s.last).strip())
            self.fit(self.reply)
        self.reply = None

    def refresh_bar(self):
        conv, busy = self.s.conv, self.s.busy
        self.title.setText(conv.get('title') or 'Conversación nueva')
        self.halt.setVisible(busy)
        self.go.setText('Poner en cola' if busy else 'Enviar')
        folder = conv['cwd'].replace(str(HOME), 'Carpeta personal')
        self.folder.setText('▤ ' + (folder if len(folder) < 34 else '…' + folder[-32:]))
        self.folder.setToolTip('Carpeta en la que trabaja: ' + conv['cwd'])
        self.mode.setCurrentIndex(max(0, self.mode.findData(conv['mode'])))
        self.folder.setEnabled(not busy)
        self.mode.setEnabled(not busy)
        steps = self.s.plan
        self.plan.setVisible(bool(steps) and busy)
        if steps:
            self.plan.setText('<b>Plan</b><br>' + '<br>'.join({'hecho': '✓ ', 'en curso': '▸ ', 'fallido': '✕ '}.get(s['state'], '○ ') + html.escape(s['text'][:140]) for s in steps[:9]))
        self.tick()

    def tick(self):
        """Estado, preguntas pendientes y cambios que lleguen de fuera."""
        mine = [q for q in agente.questions() if q['conv'] == self.s.conv['id']]
        for ident in list(self.asks):
            if ident not in {q['id'] for q in mine}:
                card = self.asks.pop(ident)
                if card in self.items:
                    self.items.remove(card)
                card.deleteLater()
        for q in mine:
            if q['id'] not in self.asks:
                self.follow = True
                self.asks[q['id']] = self.add(Question(q, self.respond))
        row = next((r for r in agente.live() if r['id'] == self.s.conv['id'] and r['status'] == 'ejecutando'), None)
        waiting = f' · {len(self.s.queue)} en cola' if self.s.queue else ''
        if row:
            working = [a['name'] for a in row['agents'].values() if a['state'] == 'trabajando']
            self.status.setText(f"{'Claude' if row['route'] == 'claude' else 'Ágora' if row['route'] == 'reserva' else 'IA local' if row['route'] == 'local' else 'Codex'} · {row['last']} · {int(time.time() - row['at'])} s" + (' · con ' + ', '.join(working) if working else '') + waiting)
        else:
            self.status.setText('Preparando…' if self.s.busy else '')
        self.status.setVisible(bool(self.status.text()))
        if not self.s.busy:
            self.halt.setVisible(bool(row))
            self.s.look()

    # ----- acciones -----
    def respond(self, ident, value):
        try:
            agente.answer_question(ident, value)
        except ValueError as error:
            self.toast('Permiso', str(error))
        self.tick()

    def send(self):
        text = self.input.toPlainText()
        if self.s.send(text, self.files):
            self.input.clear()
            self.files = []
            self.show_files()
            self.refresh_bar()
        else:
            self.toast('Conversación', 'Escribe primero qué necesitas.')
            self.input.setFocus()

    def new(self):
        if self.s.busy:
            return self.toast('Conversación', 'Está trabajando. Deténla o espera a que termine.')
        if not self.s.rows():
            self.toast('Conversación', 'Ya estás en una conversación nueva.')
        else:
            self.s.new()
        self.input.setFocus()

    def history(self):
        menu = QMenu(self)
        rows = agente.listing(self.s.slot)
        for row in rows[:25]:
            action = menu.addAction(time.strftime('%d/%m %H:%M · ', time.localtime(row.get('last', row['at']))) + row['title'].replace('&', '&&'), lambda i=row['id']: self.reopen(i))
            action.setEnabled(row['id'] != self.s.conv['id'])
        if not rows:
            menu.addAction('Todavía no hay conversaciones guardadas').setEnabled(False)
        menu.exec(QCursor.pos())

    def reopen(self, ident):
        if not self.s.open(ident):
            self.toast('Conversación', 'Está trabajando. Deténla o espera a que termine.')

    def pick(self):
        paths, _ = QFileDialog.getOpenFileNames(self, 'Adjuntar archivos', self.s.conv['cwd'])
        self.attach(paths)

    def attach(self, paths):
        self.files = list(dict.fromkeys(self.files + [p for p in paths if Path(p).exists()]))[:12]
        self.show_files()

    def show_files(self):
        while self.chips.count():
            old = self.chips.takeAt(0).widget()
            if old:
                old.deleteLater()
        for path in self.files:
            self.chips.addWidget(button('✕ ' + Path(path).name[:34], lambda p=path: (self.files.remove(p), self.show_files()), 'Quitar ' + path))
        if self.files:
            self.chips.addStretch()

    def choose_folder(self):
        path = QFileDialog.getExistingDirectory(self, '¿En qué carpeta trabaja?', self.s.conv['cwd'])
        if path:
            try:
                self.s.configure(cwd=path)
            except ValueError as error:
                self.toast('Carpeta', str(error))

    def set_mode(self):
        try:
            self.s.configure(mode=self.mode.currentData())
        except ValueError as error:
            self.toast('Modo', str(error))


