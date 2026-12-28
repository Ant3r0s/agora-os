"""«¿Con qué lo abro?»: elegir programa, en vidrio. Lo usan Archivos y los demás programas a través del portal (elegir.py)."""
from gi.repository import Gio
from PyQt6.QtCore import QSize, Qt, QTimer
from PyQt6.QtWidgets import QCheckBox, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout

import casa
from casa import button, label
from vitral_iconos import app_icon


def plain(text):
    import unicodedata
    return ''.join(c for c in unicodedata.normalize('NFKD', text.casefold()) if not unicodedata.combining(c))


def info(ident):
    try:
        return Gio.DesktopAppInfo.new(ident.removesuffix('.desktop') + '.desktop')
    except TypeError:
        return None


def everyone():
    """Todos los que se pueden usar para abrir algo."""
    return sorted({a.get_id().removesuffix('.desktop') for a in Gio.AppInfo.get_all() if a.get_id() and a.should_show() and (a.supports_files() or a.supports_uris())})


class _Suelta:
    """Para abrirla desde un programa que no es de los pequeños (Archivos)."""
    app_id, name, last = 'org.nimbo.Archivos', 'Archivos', None

    class tono:
        rows = []

    def closing(self, window):
        window.deleteLater()


def pop(parent, what, choices, done, **more):
    w = parent.asking = Ventana(_Suelta(), what, choices, done, **more)
    w.setParent(parent, w.windowFlags())
    w.setWindowModality(Qt.WindowModality.WindowModal)
    w.show()
    return w


class Ventana(casa.Ventana):
    """done(programa sin .desktop, ¿siempre?) o done(None, False). always: enseñar la casilla de «siempre»."""
    least = (360, 340)

    def __init__(self, shell, what, choices, done, last='', always=False):
        super().__init__(shell, 'Abrir con', (440, 520))
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.choices, self.done, self.last, self.answered = list(choices), done, last.removesuffix('.desktop'), False
        box = QVBoxLayout(self)
        box.setContentsMargins(16, 12, 16, 14)
        box.setSpacing(9)
        head = QHBoxLayout()
        head.addWidget(label('¿Con qué lo abro?', 'laminaTitulo'), 1)
        head.addWidget(button('✕', self.close, 'Cancelar'))
        box.addLayout(head)
        if what:
            said = label('', 'muted')
            said.setText(said.fontMetrics().elidedText(what, Qt.TextElideMode.ElideMiddle, 400))
            said.setToolTip(what)
            box.addWidget(said)
        self.find = QLineEdit()
        self.find.setPlaceholderText('Buscar un programa')
        self.find.setAccessibleName('Buscar un programa')
        self.find.setClearButtonEnabled(True)
        self.find.textChanged.connect(self.fill)
        self.find.returnPressed.connect(self.accept)
        box.addWidget(self.find)
        self.view = QListWidget()
        self.view.setAccessibleName('Programas')
        self.view.setIconSize(QSize(28, 28))
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.view.setStyleSheet('QListWidget{background:transparent;border:0;outline:0;}QListWidget::item{padding:6px 8px;border-radius:12px;}')
        self.view.itemDoubleClicked.connect(lambda _: self.accept())
        self.view.currentRowChanged.connect(lambda k: self.b_go.setEnabled(k >= 0))
        self.b_go = button('Abrir', self.accept, 'Intro', 'primary')
        box.addWidget(self.view, 1)
        self.always = QCheckBox('Usar siempre este para esta clase de archivos')
        self.always.setVisible(always)
        box.addWidget(self.always)
        foot = QHBoxLayout()
        self.b_all = button('Ver todos', self.fill, 'También los que no dicen que sepan abrirlo', 'mini', True)
        self.b_all.setVisible(bool(self.choices))
        self.b_all.setChecked(not self.choices)
        foot.addWidget(self.b_all)
        foot.addStretch()
        foot.addWidget(button('Cancelar', self.close, 'Esc', ''))
        foot.addWidget(self.b_go)
        box.addLayout(foot)
        self.keys((('Escape', self.close), ('Ctrl+F', self.find.setFocus), ('Down', lambda: self.view.setCurrentRow(min(self.view.count() - 1, self.view.currentRow() + 1))), ('Up', lambda: self.view.setCurrentRow(max(0, self.view.currentRow() - 1)))))
        self.fill()
        QTimer.singleShot(0, self.find.setFocus)

    def fill(self, *_):
        words = plain(self.find.text()).split()
        rows = [*self.choices, *(x for x in everyone() if x not in self.choices)] if self.b_all.isChecked() or words else self.choices
        self.view.clear()
        for ident in rows:
            app = info(ident)
            if not app or not all(w in plain(app.get_display_name() + ' ' + ident) for w in words):
                continue
            item = QListWidgetItem(app_icon(ident), app.get_display_name())
            item.setData(Qt.ItemDataRole.UserRole, ident)
            item.setToolTip(app.get_description() or '')
            self.view.addItem(item)
            if ident == self.last and not words:
                self.view.setCurrentItem(item)
        if self.view.currentRow() < 0 and self.view.count():
            self.view.setCurrentRow(0)
        self.b_go.setEnabled(self.view.count() > 0)

    def renew(self, choices):
        self.choices = [c.removesuffix('.desktop') for c in choices]
        self.b_all.setVisible(bool(self.choices))
        self.fill()

    def accept(self):
        item = self.view.currentItem()
        if item and not self.answered:
            self.answered = True
            self.done(item.data(Qt.ItemDataRole.UserRole), self.always.isVisible() and self.always.isChecked())
            self.close()

    def leaving(self):
        if not self.answered:
            self.answered = True
            self.done(None, False)
        return True
