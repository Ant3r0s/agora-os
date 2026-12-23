"""Utilidades de Taller: seguir, gastos, vigía de webs, descargas y actualización con punto de vuelta."""
import subprocess
import time
from pathlib import Path

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (QComboBox, QDialog, QFileDialog, QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

import nimbo_actualizar as actualizar
import nimbo_buzon as buzon
import nimbo_orden as orden
import nimbo_seguir as seguir
import nimbo_tickets as tickets
import nimbo_vigia as vigia
import tema
from conversacion import button
from extras import text

ERRORS = (OSError, ValueError, RuntimeError, KeyError, subprocess.SubprocessError)
MONTHS = ('ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic')


def table(*heads, wide=1):
    t = QTableWidget(0, len(heads))
    t.setHorizontalHeaderLabels(heads)
    t.verticalHeader().hide()
    t.setShowGrid(False)
    t.setAlternatingRowColors(True)
    t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    t.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    t.setStyleSheet('QTableWidget{background:#fbfdff;alternate-background-color:#f1f7fc;border:1px solid #c9dcea;border-radius:10px;color:#23455f;}QTableWidget::item{padding:6px;}QTableWidget::item:selected{background:#d9ecfa;color:#23455f;}'
                    'QHeaderView::section{background:#e6f1f9;color:#4c7390;border:0;padding:7px;font-weight:bold;}')
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    t.horizontalHeader().setSectionResizeMode(wide, QHeaderView.ResizeMode.Stretch)
    return t


def fill(t, rows):
    t.setRowCount(len(rows))
    for i, row in enumerate(rows):
        for j, cell in enumerate(row):
            item = QTableWidgetItem(str(cell))
            if j and str(cell).endswith('€'):
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            t.setItem(i, j, item)


def app_name(ident):
    from centro_util import app_info
    info = app_info(ident if ident.endswith('.desktop') else ident + '.desktop')
    return info.get_name() if info else ''


class Base(QWidget):
    def __init__(self, page, about):
        super().__init__()
        self.page, self.screen, self.hub, self.seen = page, page.screen, page.hub, None
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(8)
        self.box.addWidget(text(about, 'muted'))

    def line(self, *widgets, stretch=()):
        row = QHBoxLayout()
        for w in widgets:
            row.addStretch() if w is None else row.addWidget(w, 1 if w in stretch else 0)
        self.box.addLayout(row)
        return row

    def attempt(self, name, work, done):
        """En segundo plano; si falla, se dice en claro."""
        def safe():
            try:
                return work(), ''
            except ERRORS as error:
                return None, str(error)[:220] or 'No se pudo'

        def back(result):
            if result[1]:
                self.screen.toast(name, result[1])
            else:
                done(result[0])
            self.seen = None
            self.sync()
        self.hub.submit('util-' + name, safe, back)

    def sync(self):
        pass


# ----- seguir donde lo dejaste -----
def resume_rows(card):
    rows = [('Aplicación', app_name(a), ('app', a)) for a in card['apps'] if app_name(a)]
    rows += [('Conversación', c['titulo'], ('charla', c)) for c in card['charlas']]
    return rows + [('Archivo', Path(f).name, ('archivo', f)) for f in card['archivos']]


def resume(screen, what):
    kind, value = what
    hub = screen.hub
    if kind == 'app':
        hub.bridge.LaunchOn(screen.output_name, value if value.endswith('.desktop') else value + '.desktop')
    elif kind == 'charla':
        from nimbo_equipo import TEAM
        if not hub.sesion(value['slot']).open(value['id']):
            return screen.toast('Conversación', 'Esa conversación está ocupada.')
        screen.enter_building(value['slot']) if value['slot'] in TEAM else screen.page('chat')
    else:
        QDesktopServices.openUrl(QUrl.fromLocalFile(value))
    return None


class Resume(Base):
    def __init__(self, page):
        super().__init__(page, 'Lo que tenías abierto antes del último apagado, tus conversaciones y tus archivos recientes. Doble clic para abrir.')
        self.when = text('')
        self.box.addWidget(self.when)
        self.list = table('Qué', 'Nombre', wide=1)
        self.list.itemDoubleClicked.connect(lambda item: self.open(item.row()))
        self.box.addWidget(self.list, 1)
        self.line(None, button('Abrir todas las aplicaciones', self.all), button('Abrir', lambda: self.open(self.list.currentRow()), primary=True))
        self.rows = []

    def sync(self):
        card = seguir.card()
        self.rows = resume_rows(card)
        names = [r[:2] for r in self.rows]
        if names != self.seen:
            self.seen = names
            fill(self.list, names)
        self.when.setText('Antes del último arranque, ' + time.strftime('%d/%m a las %H:%M', time.localtime(card['cuando'])) if card['cuando'] else 'Las aplicaciones aparecerán aquí después del próximo reinicio.')

    def open(self, i):
        if 0 <= i < len(self.rows):
            resume(self.screen, self.rows[i][2])

    def all(self):
        apps = [r[2] for r in self.rows if r[2][0] == 'app']
        for what in apps:
            resume(self.screen, what)
        if not apps:
            self.screen.toast('Seguir', 'No hay aplicaciones apuntadas todavía.')


class Welcome(QFrame):
    """Tarjeta de bienvenida al encender. Se quita sola al minuto."""

    def __init__(self, screen):
        super().__init__(screen)
        from PyQt6.QtCore import QTimer
        self.setObjectName('hola')
        self.setStyleSheet('QFrame#hola{background:#fbfdff;border:1px solid #6fa8cf;border-radius:18px;}')
        self.setFixedWidth(380)
        box = QVBoxLayout(self)
        box.setContentsMargins(18, 14, 18, 14)
        head = QLabel('Seguimos donde lo dejaste')
        head.setStyleSheet('font-size:16px;font-weight:bold;color:#23455f;')
        box.addWidget(head)
        rows = resume_rows(seguir.card())
        picked = [r for r in rows if r[0] == 'Aplicación'][:3] + [r for r in rows if r[0] == 'Conversación'][:2] + [r for r in rows if r[0] == 'Archivo'][:1]
        for kind, name, what in picked:
            b = button(f'{kind} · {name[:38]}', lambda w=what: (self.hide(), resume(screen, w)))
            b.setStyleSheet('text-align:left;')
            box.addWidget(b)
        line = QHBoxLayout()
        line.addWidget(button('Ahora no', self.hide))
        line.addStretch()

        def more():
            self.hide()
            screen.page('taller')
            screen.pages['taller'].show_tab('seguir')
        line.addWidget(button('Ver todo', more, primary=True))
        box.addLayout(line)
        self.adjustSize()
        self.move(screen.width() - self.width() - 24, screen.height() - self.height() - 70)
        if picked:
            self.show()
            self.raise_()
        screen.stack.currentChanged.connect(lambda _: self.hide())
        QTimer.singleShot(60000, self.hide)


# ----- gastos -----
class Expenses(Base):
    def __init__(self, page):
        super().__init__(page, 'Haz una foto al ticket desde el móvil (Enviar → Apuntar un ticket) o elígela aquí. Se lee en este PC. La hoja se abre también con Calc o Excel.')
        self.where, self.much, self.date, self.kind, self.why = QLineEdit(), QLineEdit(), QLineEdit(time.strftime('%d/%m/%Y')), QComboBox(), QLineEdit()
        for w, hint in ((self.where, 'Sitio'), (self.much, 'Importe, 12,50'), (self.date, 'Fecha'), (self.why, 'Nota (opcional)')):
            w.setPlaceholderText(hint)
            w.setAccessibleName(hint)
        self.much.setMaximumWidth(130)
        self.date.setMaximumWidth(120)
        self.kind.addItems([*tickets.CATS, 'Otros'])
        self.kind.setAccessibleName('Tipo de gasto')
        self.photo = ''
        self.line(self.where, self.much, self.date, self.kind, self.why, button('Leer foto…', self.read), button('Apuntar', self.add, primary=True), stretch=(self.where, self.why))
        self.total = text('')
        self.total.setStyleSheet('font-weight:bold;color:#23455f;')
        self.box.addWidget(self.total)
        self.list = table('Fecha', 'Sitio', 'Tipo', 'Nota', 'Importe')
        self.box.addWidget(self.list, 1)
        self.line(None, button('Ver foto', self.show_photo), button('Quitar', self.remove), button('Abrir la hoja', self.open))
        self.rows = []

    def read(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Foto del ticket', str(buzon.folder()), 'Fotos (*.jpg *.jpeg *.png *.webp)')
        if path:
            self.screen.toast('Gastos', 'Leyendo el ticket…')
            self.attempt('Gastos', lambda: tickets.read(path), lambda data: self.show_read(data, path))

    def show_read(self, data, path):
        self.photo = path
        self.where.setText(data['sitio'])
        self.much.setText(f"{data['importe']:.2f}".replace('.', ',') if data['importe'] else '')
        self.date.setText('/'.join(reversed(data['fecha'].split('-'))) if data['fecha'] else time.strftime('%d/%m/%Y'))
        self.kind.setCurrentText(data['categoria'])
        self.screen.toast('Gastos', 'Revisa los datos y pulsa Apuntar.' if data['seguro'] else 'No veo claro el total. Compruébalo antes de apuntar.')

    def add(self):
        try:
            try:
                day = time.strftime('%Y-%m-%d', time.strptime(self.date.text().strip(), '%d/%m/%Y'))
            except ValueError:
                raise ValueError('Escribe la fecha como 23/12/2026') from None
            tickets.add(day, self.where.text(), self.much.text(), self.kind.currentText(), self.why.text(), self.photo)
        except ERRORS as error:
            return self.screen.toast('Gastos', str(error))
        for w in (self.where, self.much, self.why):
            w.clear()
        self.photo = ''
        self.sync()
        return None

    def sync(self):
        rows = sorted(tickets.rows(), key=lambda r: r['fecha'], reverse=True)
        if rows == self.seen:
            return
        self.seen = self.rows = rows
        fill(self.list, [('/'.join(reversed(r['fecha'].split('-'))), r['sitio'], r['categoria'], r['nota'], vigia.euros(r['importe'])) for r in rows])
        parts = [f"{MONTHS[int(m[5:]) - 1]} {m[:4]}: {vigia.euros(sum(c.values()))} (" + ', '.join(f'{k} {vigia.euros(v)}' for k, v in sorted(c.items(), key=lambda x: -x[1])[:3]) + ')' for m, c in list(tickets.months().items())[:2]]
        self.total.setText('   ·   '.join(parts) or 'Todavía no has apuntado ningún gasto.')

    def picked(self):
        i = self.list.currentRow()
        return self.rows[i] if 0 <= i < len(self.rows) else None

    def show_photo(self):
        row = self.picked()
        if row and row['foto'] and Path(row['foto']).is_file():
            QDesktopServices.openUrl(QUrl.fromLocalFile(row['foto']))
        else:
            self.screen.toast('Gastos', 'Elige un gasto que tenga foto.')

    def remove(self):
        row = self.picked()
        if not row:
            return self.screen.toast('Gastos', 'Elige antes un gasto de la lista.')
        if QMessageBox.question(self, 'Quitar gasto', f"¿Quitar {row['sitio']}, {vigia.euros(row['importe'])}? La foto no se borra.", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel) == QMessageBox.StandardButton.Yes:
            tickets.remove(row['id'])
            self.sync()
        return None

    def open(self):
        if not (tickets.FOLDER / 'gastos.csv').exists():
            tickets.store([])
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(tickets.FOLDER / 'gastos.csv')))


# ----- vigía -----
class Watch(Base):
    def __init__(self, page):
        super().__init__(page, 'Te avisa en el PC cuando cambia un precio, vuelve el stock o cambia una página. No gasta tokens. Algunas tiendas bloquean a los programas y no se dejan mirar.')
        self.url, self.kind, self.top, self.every = QLineEdit(), QComboBox(), QLineEdit(), QComboBox()
        self.url.setPlaceholderText('Pega el enlace de la página')
        self.url.setAccessibleName('Enlace que vigilar')
        for k, name in vigia.KINDS.items():
            self.kind.addItem(name, k)
        self.kind.setAccessibleName('Qué vigilar')
        self.top.setPlaceholderText('Solo si baja de… €')
        self.top.setAccessibleName('Precio máximo para avisar')
        self.top.setMaximumWidth(150)
        for hours, name in ((6, 'Cada 6 horas'), (1, 'Cada hora'), (24, 'Una vez al día')):
            self.every.addItem(name, hours)
        self.every.setAccessibleName('Cada cuánto')
        self.go = button('Vigilar', self.add, primary=True)
        self.line(self.url, self.kind, self.top, self.every, self.go, stretch=(self.url,))
        self.list = table('Último aviso', 'Página', 'Precio', 'Hay', 'Visto')
        self.list.itemDoubleClicked.connect(lambda _: self.open())
        self.box.addWidget(self.list, 1)
        self.line(None, button('Quitar', self.remove), button('Abrir página', self.open))
        self.rows = []

    def add(self):
        url, kind, top, hours = self.url.text().strip(), self.kind.currentData(), self.top.text().replace(',', '.').replace('€', '').strip(), self.every.currentData()
        if not url:
            return self.screen.toast('Vigía', 'Pega antes un enlace.')
        try:
            top = float(top) if top else None
        except ValueError:
            return self.screen.toast('Vigía', 'El precio máximo tiene que ser un número.')
        self.screen.toast('Vigía', 'Echando un primer vistazo…')
        self.attempt('Vigía', lambda: vigia.add(url, kind, top, hours), lambda row: (self.url.clear(), self.top.clear(), self.screen.toast('Vigía', 'Vigilando: ' + row['titulo'][:90])))
        return None

    def sync(self):
        rows = vigia.load()
        if rows == self.seen:
            return
        self.seen = self.rows = rows
        fill(self.list, [(r['aviso'] or '—', r['titulo'], vigia.euros(r['visto'].get('precio')), 'Sí' if r['visto'].get('hay') else 'No', ('Falla · ' if r['fallos'] else '') + time.strftime('%d/%m %H:%M', time.localtime(r['at']))) for r in rows])

    def picked(self):
        i = self.list.currentRow()
        if not 0 <= i < len(self.rows):
            self.screen.toast('Vigía', 'Elige antes una página de la lista.')
            return None
        return self.rows[i]

    def open(self):
        row = self.picked()
        if row:
            self.hub.bridge.OpenWeb(row['url'])

    def remove(self):
        row = self.picked()
        if row:
            vigia.remove(row['id'])
            self.sync()


# ----- descargas -----
class Tidy(Base):
    def __init__(self, page):
        super().__init__(page, 'Propone dónde va cada archivo suelto de Descargas. Desmarca lo que quieras dejar. Solo mueve: nunca borra ni pisa nada, y se puede deshacer.')
        self.note = text('')
        self.note.setStyleSheet('font-weight:bold;color:#23455f;')
        self.box.addWidget(self.note)
        self.list = QListWidget()
        self.list.setStyleSheet('QListWidget{background:#fbfdff;border:1px solid #c9dcea;border-radius:10px;}QListWidget::item{padding:6px;color:#23455f;}QListWidget::indicator{width:16px;height:16px;border:2px solid #6fa8cf;border-radius:5px;background:#fff;}'
                                'QListWidget::indicator:checked{background:#2f7fbd;border-color:#2f7fbd;}')
        self.box.addWidget(self.list, 1)
        self.undo = button('Deshacer lo último', self.back)
        self.line(button('Volver a mirar', self.look), None, self.undo, button('Ordenar lo marcado', self.go, primary=True))
        self.rows, self.first = [], True

    def sync(self):
        self.undo.setVisible(bool(orden.last()))
        if self.first:
            self.first = False
            self.look()

    def look(self):
        self.note.setText('Mirando Descargas…')
        self.attempt('Descargas', orden.propose, self.show_rows)

    def show_rows(self, rows):
        self.rows = rows
        self.list.clear()
        for r in rows:
            item = QListWidgetItem(f"{r['archivo']}   →   {r['destino']}" + (f"   ·   {r['porque']}" if r['porque'] else ''))
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            self.list.addItem(item)
        self.note.setText(f'{len(rows)} archivos sueltos · {sum(r["mb"] for r in rows):.0f} MB' if rows else 'Descargas está en orden.')

    def go(self):
        picked = [r for i, r in enumerate(self.rows) if self.list.item(i).checkState() == Qt.CheckState.Checked]
        if not picked:
            return self.screen.toast('Descargas', 'No hay nada marcado.')
        self.attempt('Descargas', lambda: orden.move(picked), lambda n: (self.screen.toast('Descargas', f'{n} archivos en su sitio.'), self.look_later()))
        return None

    def back(self):
        self.attempt('Descargas', orden.undo, lambda n: (self.screen.toast('Descargas', f'{n} archivos han vuelto a donde estaban.'), self.look_later()))

    def look_later(self):
        from PyQt6.QtCore import QTimer
        QTimer.singleShot(200, self.look)


# ----- actualizar -----
class Update(Base):
    def __init__(self, page):
        super().__init__(page, 'Mira qué va a cambiar y si Arch avisa de algo, guarda cómo estaba todo y, al acabar, comprueba que nada se ha roto. La actualización corre en Konsole y la confirmas tú con tu contraseña.')
        self.note = text('Pulsa «Ver novedades» para empezar.')
        self.note.setStyleSheet('font-weight:bold;color:#23455f;')
        self.box.addWidget(self.note)
        self.news = text('')
        self.news.setStyleSheet('background:#fff3d6;border:1px solid #e0bb6a;border-radius:10px;padding:10px;color:#5b4312;')
        self.news.hide()
        self.box.addWidget(self.news)
        self.list = table('Paquete', 'Toca', 'De', 'A', wide=1)
        self.box.addWidget(self.list, 1)
        self.go, self.check = button('Actualizar con punto de vuelta', self.start, primary=True), button('Revisar cómo ha ido', self.review)
        self.line(button('Ver novedades', self.look), None, self.check, self.go)
        self.go.setEnabled(False)

    def sync(self):
        self.check.setVisible(actualizar.finished())

    def look(self):
        self.note.setText('Consultando novedades…')
        self.attempt('Actualizar', lambda: (actualizar.pending(), actualizar.news()), self.show_rows)

    def show_rows(self, data):
        rows, news = data
        fill(self.list, [(r['nombre'], ('⚠ ' if r['salto'] and r['ojo'] else '') + (r['ojo'] or '—'), r['de'], r['a']) for r in rows])
        care = sum(bool(r['ojo']) for r in rows)
        self.note.setText(f"{len(rows)} paquetes · {care} tocan algo importante" + (' · con instantánea del sistema' if actualizar.snapshots() else ' · sin instantáneas: solo podré volver a versiones que sigan guardadas') if rows else 'Todo está al día.')
        self.go.setEnabled(bool(rows))
        lines = [('Hay que hacer algo a mano: ' if n['manual'] else '') + n['titulo'] + ' · ' + n['url'] for n in (news or [])]
        self.news.setText('Avisos de Arch de las últimas tres semanas. Léelos antes:\n' + '\n'.join(lines) if lines else 'No he podido leer los avisos de Arch. Míralos en archlinux.org antes de seguir.')
        self.news.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.news.setVisible(bool(lines) or news is None)

    def start(self):
        def go(argv):
            self.hub.native.launch({'id': 'org.kde.konsole.desktop', 'name': 'Actualización', 'argv': argv, 'any_new': True}, self.screen)
        self.attempt('Actualizar', actualizar.prepare, go)

    def review(self):
        self.screen.toast('Actualizar', 'Comprobando que todo arranca…')
        self.attempt('Actualizar', actualizar.review, self.report)

    def report(self, r):
        import nimbo_mapa
        nimbo_mapa.event(f"Actualización del PC: {r['cambios']} paquetes", 'Con fallos: ' + ', '.join(r['rotos'] + r['nimbo']) if r['rotos'] or r['nimbo'] else 'Todo siguió funcionando')
        lines = []
        if r['codigo']:
            lines.append('La actualización no terminó bien o la cancelaste.')
        lines.append(f"Han cambiado {r['cambios']} paquetes.")
        if r['rotos']:
            lines.append('Servicios que antes iban y ahora no: ' + ', '.join(r['rotos']) + '.')
        if r['nimbo']:
            lines.append('Ha dejado de funcionar: ' + ', '.join(r['nimbo']) + '.')
        if not r['rotos'] and not r['nimbo'] and not r['codigo']:
            lines.append('Todo sigue funcionando.')
        if r['reiniciar']:
            lines.append('El núcleo ha cambiado: reinicia cuando puedas.')
        box = QDialog(self)
        box.setWindowTitle('Cómo ha ido la actualización')
        box.setStyleSheet(tema.STYLE + 'QDialog{background:#edf4fa;}')
        box.setMinimumWidth(560)
        lay = QVBoxLayout(box)
        lay.addWidget(text('\n\n'.join(lines)))
        if (r['rotos'] or r['nimbo']) and (r['volver'] or r['foto']):
            lay.addWidget(text('Para volver atrás con la instantánea: «sudo snapper -c root list» y «sudo snapper rollback NÚMERO», y reinicia.' if r['foto'] else 'Para volver a las versiones de antes, pega esto en Konsole:'))
            if not r['foto']:
                field = QLineEdit(r['volver'])
                field.setReadOnly(True)
                lay.addWidget(field)
        lay.addWidget(button('Cerrar', box.accept), 0, Qt.AlignmentFlag.AlignRight)
        box.exec()


__all__ = ['Expenses', 'Resume', 'Tidy', 'Update', 'Watch', 'Welcome']
