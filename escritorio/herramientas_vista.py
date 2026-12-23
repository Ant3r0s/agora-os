"""Herramientas del Taller: lentitud y caja negra, copiado, máquina del tiempo, proyectos, concentración, horas, convertir y qué ocupa sitio."""
import time
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer, QUrl
from PyQt6.QtGui import QDesktopServices, QGuiApplication
from PyQt6.QtWidgets import QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QMessageBox, QPlainTextEdit, QProgressBar, QSpinBox, QVBoxLayout

import nimbo_caja as caja
import nimbo_convertir as convertir
import nimbo_escenas as escenas
import nimbo_extras
import nimbo_foco as foco
import nimbo_horas as horas
import nimbo_lento as lento
import nimbo_pesos as pesos
import nimbo_portapapeles as porta
import nimbo_tiempo as tiempo
from conversacion import button
from extras import text
from utilidades_vista import ERRORS, Base, app_name, fill, table

LIST = 'QListWidget{background:#fbfdff;border:1px solid #c9dcea;border-radius:10px;}QListWidget::item{padding:7px;color:#23455f;border-bottom:1px solid #e6f0f7;}QListWidget::item:selected{background:#d9ecfa;color:#23455f;}'
YES, NO = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.Cancel


def big(content='', size=18):
    label = text(content)
    label.setStyleSheet(f'font-size:{size}px;font-weight:bold;color:#23455f;')
    return label


def field(hint, wide=0):
    w = QLineEdit()
    w.setPlaceholderText(hint)
    w.setAccessibleName(hint)
    if wide:
        w.setMaximumWidth(wide)
    return w


def card(*widgets, stretch=None):
    box = QFrame()
    box.setObjectName('card')
    lay = QVBoxLayout(box)
    lay.setContentsMargins(16, 12, 16, 12)
    for w in widgets:
        lay.addWidget(w, 1 if w is stretch else 0)
    return box


class Slow(Base):
    def __init__(self, page):
        super().__init__(page, 'Mira un segundo qué hace el PC y lo dice en una frase. Abajo, la caja negra: apunta cómo va cada diez segundos para saber qué pasó si se cuelga.')
        self.says = big('Dale justo cuando lo notes lento.')
        self.line(self.says, button('¿Por qué va lento?', self.look, primary=True), stretch=(self.says,))
        self.list = table('', 'Programa', 'Procesador', 'Memoria')
        self.box.addWidget(self.list, 1)
        self.line(None, button('Cerrar el elegido', self.stop, 'Le pide que se cierre, como si le dieras a la X'))
        self.past, self.now = text(''), text('', 'muted')
        self.box.addWidget(card(big('Antes del último apagado', 15), self.past, self.now))
        self.rows, self.at = [], 0

    def look(self):
        self.says.setText('Mirando…')
        self.attempt('Lento', lento.measure, self.show_rows)

    def show_rows(self, m):
        self.says.setText(lento.explain(m))
        self.rows = m['filas']
        fill(self.list, [('' if r['parar'] else '🔒', r['nombre'], f"{r['cpu'] / m['nucleos']:.0f} %", caja.gigas(r['ram'])) for r in self.rows])

    def stop(self):
        i = self.list.currentRow()
        if not 0 <= i < len(self.rows):
            return self.screen.toast('Lento', 'Elige antes un programa de la lista.')
        row = self.rows[i]
        if not row['parar']:
            return self.screen.toast('Lento', row['nombre'] + ' sostiene el escritorio o no es tuyo. No lo toco.')
        if QMessageBox.question(self, 'Cerrar programa', f"¿Cerrar {row['nombre']}? Lo que no hayas guardado en él se puede perder.", YES | NO, NO) == YES:
            self.attempt('Lento', lambda: lento.stop(row), lambda n: (self.screen.toast('Lento', f"{row['nombre']}: avisado para que se cierre."), QTimer.singleShot(1800, self.look)))
        return None

    def sync(self):
        if time.monotonic() - self.at < 30:
            return
        self.at = time.monotonic()

        def work():
            return caja.before(), lento.battery()

        def done(found):
            old, b = found
            self.past.setText((time.strftime('%d/%m a las %H:%M. ', time.localtime(old['cuando'])) if old['cuando'] else '') + old['frase'])
            self.now.setText((f"Batería: {b['carga']} %" + (f", conserva el {b['salud']} % de su capacidad" if b['salud'] else '') + (f", {b['ciclos']} ciclos" if b['ciclos'] else '') + '. Aviso al pasar de 85 % enchufado y al bajar de 20 %.') if b else '')
        self.hub.submit('caja-ver', work, done)


class Copied(Base):
    def __init__(self, page):
        super().__init__(page, 'Busca cualquier texto que copiaste en los últimos 30 días. Se guarda sin cifrar en este PC. Descarta lo que parece contraseña, clave, tarjeta o IBAN, pero no es infalible.')
        self.query = field('Busca: «carta QR», «presupuesto»…')
        self.query.textChanged.connect(lambda _: self.sync(True))
        self.switch = button('Encender', self.turn, primary=True)
        self.line(self.query, self.switch, stretch=(self.query,))
        self.list = QListWidget()
        self.list.setStyleSheet(LIST)
        self.list.itemDoubleClicked.connect(lambda _: self.copy())
        self.box.addWidget(self.list, 1)
        self.line(button('Borrar todo', self.wipe), None, button('Quitar', self.remove), button('Copiar', self.copy, primary=True))
        self.rows = []

    def turn(self):
        nimbo_extras.put('portapapeles', not nimbo_extras.on('portapapeles'))
        self.sync(True)

    def sync(self, force=False):
        on = nimbo_extras.on('portapapeles')
        self.switch.setText('Apagar' if on else 'Encender')
        rows = porta.search(self.query.text())
        if not force and [(r['id'], r['at']) for r in rows] == self.seen:
            return
        self.seen = [(r['id'], r['at']) for r in rows]
        self.rows = rows
        self.list.clear()
        for r in rows:
            self.list.addItem(time.strftime('%d/%m %H:%M   ', time.localtime(r['at'])) + ' '.join(r['texto'].split())[:220])
        if not rows:
            self.list.addItem('Nada con esas palabras.' if self.query.text().strip() else 'Lo que copies a partir de ahora saldrá aquí.' if on else 'Está apagado: enciéndelo y empezará a recordar.')

    def picked(self):
        i = self.list.currentRow()
        if not 0 <= i < len(self.rows):
            self.screen.toast('Copiado', 'Elige antes un texto de la lista.')
            return None
        return self.rows[i]

    def copy(self):
        row = self.picked()
        if row:
            QGuiApplication.clipboard().setText(row['texto'])
            self.screen.toast('Copiado', 'Ya lo puedes pegar.')

    def remove(self):
        row = self.picked()
        if row:
            porta.forget(row['id'])
            self.sync(True)

    def wipe(self):
        if QMessageBox.question(self, 'Borrar todo', '¿Borrar todo lo copiado? No se puede recuperar.', YES | NO, NO) == YES:
            porta.forget()
            self.sync(True)


class Past(Base):
    def __init__(self, page):
        super().__init__(page, 'Elige un archivo y mira cómo estaba antes. Junta las instantáneas del sistema, Git y las copias que hace Nimbo cuando la IA cambia algo. Nunca pisa el de ahora: deja la versión antigua al lado.')
        self.path = field('Archivo')
        self.path.returnPressed.connect(self.look)
        self.line(self.path, button('Elegir archivo…', self.pick, primary=True), stretch=(self.path,))
        self.note = text('')
        self.box.addWidget(self.note)
        row = QHBoxLayout()
        self.list = table('Cuándo', 'De dónde', 'Tamaño')
        self.list.itemSelectionChanged.connect(self.preview)
        row.addWidget(self.list, 2)
        self.diff = QPlainTextEdit()
        self.diff.setReadOnly(True)
        self.diff.setPlaceholderText('Aquí verás qué cambió desde entonces: «-» es lo que había, «+» lo que hay ahora.')
        self.diff.setStyleSheet('font-family:monospace;font-size:12px;')
        row.addWidget(self.diff, 3)
        self.box.addLayout(row, 1)
        self.setup = button('Activar instantáneas de tu carpeta', self.explain)
        self.line(self.setup, None, button('Dejar esta versión al lado', self.bring, primary=True))
        self.rows, self.file = [], ''

    def sync(self):
        self.setup.setVisible(not tiempo.readable())

    def explain(self):
        self.screen.page('extras')
        self.screen.pages['extras'].explain('Instantáneas de tu carpeta', 'Las de CachyOS suelen cubrir el sistema, no tus archivos. Esta orden crea una por hora de /home y guarda 12 horas, 7 días y 2 semanas. Funciona si /home está en Btrfs. Ocupan poco, pero lo que borres seguirá '
                                            'ocupando sitio hasta que caduquen. Pégala en Konsole:', tiempo.SETUP)

    def pick(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Archivo', str(Path(self.file).parent) if self.file else str(Path.home()))
        if path:
            self.path.setText(path)
            self.look()

    def look(self):
        path = Path(self.path.text().strip()).expanduser()
        if not path.is_absolute() or path.is_dir():
            return self.screen.toast('Máquina del tiempo', 'Elige un archivo.')
        self.note.setText('Buscando versiones…')
        self.attempt('Máquina del tiempo', lambda: tiempo.versions(path), lambda rows: self.show_rows(str(path), rows))
        return None

    def show_rows(self, path, rows):
        self.file, self.rows = path, rows
        self.diff.clear()
        fill(self.list, [(time.strftime('%d/%m/%y %H:%M', time.localtime(r['at'])), r['de'], f"{r['bytes'] / 1000:.1f} kB".replace('.', ',')) for r in rows])
        self.note.setText(f'{len(rows)} versiones distintas de {Path(path).name}.' if rows else 'No hay versiones anteriores de este archivo. No está en Git ni lo ha cambiado la IA' + ('.' if tiempo.readable() else ', y las instantáneas de tu carpeta no están activadas.'))

    def row(self):
        i = self.list.currentRow()
        return self.rows[i] if 0 <= i < len(self.rows) else None

    def preview(self):
        row, path = self.row(), self.file
        if row:
            def show(words):
                if row is self.row():
                    self.diff.setPlainText(tiempo.clean(words) or 'No es un archivo de texto. Déjalo al lado y ábrelo.')
            self.attempt('Comparar', lambda: tiempo.compare(path, row), show)

    def bring(self):
        row, path = self.row(), self.file
        if not row:
            return self.screen.toast('Máquina del tiempo', 'Elige antes una versión.')
        self.attempt('Máquina del tiempo', lambda: tiempo.bring(path, row), lambda new: self.screen.toast('Máquina del tiempo', 'La tienes al lado: ' + new.name))
        return None


class Projects(Base):
    def __init__(self, page):
        super().__init__(page, 'Guarda qué aplicaciones tienes abiertas en Espacios, con su pantalla y su espacio, y ábrelo todo otro día. Las pestañas del navegador no las puedo leer: pega aquí los enlaces que quieras recuperar.')
        self.name, self.folders, self.web = field('Nombre: «Bar La Plaza»'), field('Carpetas, separadas por ;'), field('Enlaces, separados por espacios')
        self.line(self.name, self.folders, button('Carpeta…', self.pick), self.web, button('Guardar lo de ahora', self.save, primary=True), stretch=(self.name, self.folders, self.web))
        self.list = table('Proyecto', 'Qué abre', 'Guardado')
        self.list.itemDoubleClicked.connect(lambda _: self.open())
        self.box.addWidget(self.list, 1)
        self.line(None, button('Quitar', self.remove), button('Editar', self.edit), button('Retomar', self.open, primary=True))
        self.rows, self.ident = [], None

    def pick(self):
        folder = QFileDialog.getExistingDirectory(self, 'Carpeta del proyecto', str(Path.home()))
        if folder:
            self.folders.setText('; '.join(x for x in (self.folders.text().strip(' ;'), folder) if x))

    def save(self):
        try:
            row = escenas.save(self.name.text(), escenas.snapshot(list(self.hub.native.clients.values())), [f.strip() for f in self.folders.text().split(';')], escenas.links(self.web.text()), self.ident)
        except ERRORS as error:
            return self.screen.toast('Proyectos', str(error))
        self.ident = None
        for w in (self.name, self.folders, self.web):
            w.clear()
        self.screen.toast('Proyectos', 'Guardado: ' + row['nombre'])
        self.sync()
        return None

    def sync(self):
        rows = escenas.load()
        if rows == self.seen:
            return
        self.seen = self.rows = rows
        fill(self.list, [(r['nombre'], ' · '.join([*dict.fromkeys(app_name(a['app']) or a['app'] for a in r['apps']), *(Path(f).name for f in r['carpetas']), *((str(len(r['webs'])) + (' enlaces' if len(r['webs']) > 1 else ' enlace'),) if r['webs'] else ())]), time.strftime('%d/%m %H:%M', time.localtime(r['at']))) for r in rows])

    def picked(self):
        i = self.list.currentRow()
        if not 0 <= i < len(self.rows):
            self.screen.toast('Proyectos', 'Elige antes un proyecto.')
            return None
        return self.rows[i]

    def edit(self):
        row = self.picked()
        if row:
            self.ident = row['id']
            self.name.setText(row['nombre'])
            self.folders.setText('; '.join(row['carpetas']))
            self.web.setText(' '.join(row['webs']))
            self.screen.toast('Proyectos', 'Cambia lo que quieras y pulsa «Guardar lo de ahora». Las aplicaciones serán las que tengas abiertas.')

    def remove(self):
        row = self.picked()
        if row and QMessageBox.question(self, 'Quitar proyecto', f"¿Quitar «{row['nombre']}» de la lista? Tus archivos no se tocan.", YES | NO, NO) == YES:
            escenas.remove(row['id'])
            self.sync()

    def open(self):
        row = self.picked()
        if not row:
            return
        steps = [lambda a=a: self.launch(a) for a in row['apps']]
        steps += [lambda f=f: QDesktopServices.openUrl(QUrl.fromLocalFile(f)) for f in row['carpetas'] if Path(f).is_dir()]
        steps += [lambda u=u: self.hub.bridge.OpenWeb(u) for u in row['webs']]
        for i, step in enumerate(steps):                # de una en una: el PC lo agradece y cada ventana va a su sitio
            QTimer.singleShot(i * 1300, step)
        self.screen.toast('Proyectos', f"Abriendo {row['nombre']}: {len(steps)} cosas.")

    def launch(self, app):
        native, info = self.hub.native, app_name(app['app'])
        if not info:
            return
        window = next((w for w in self.hub.windows if w.output_name == app['pantalla']), self.screen)
        old = native.current.get(window.output_name, 0)
        native.current[window.output_name] = app['espacio'] if 0 <= app['espacio'] < 4 else 0
        try:
            native.launch({'id': app['app'] + '.desktop', 'name': info}, window)
        finally:
            native.current[window.output_name] = old


class Focus(Base):
    def __init__(self, page):
        super().__init__(page, 'Un rato de trabajo y un descanso. Mientras dura, KDE no te enseña avisos y los habitantes leen en silencio.')
        self.what = field('¿En qué te vas a concentrar? (opcional)')
        self.work, self.rest = QSpinBox(), QSpinBox()
        for w, top, value, name in ((self.work, 180, 25, 'Minutos de trabajo'), (self.rest, 60, 5, 'Minutos de descanso')):
            w.setRange(1, top)
            w.setValue(value)
            w.setSuffix(' min')
            w.setAccessibleName(name)
        self.go = button('Empezar', self.turn, primary=True)
        self.line(self.what, text('Trabajo'), self.work, text('Descanso'), self.rest, self.go, stretch=(self.what,))
        self.time = QLabel('25:00')
        self.time.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.time.setStyleSheet('font-size:96px;font-weight:bold;color:#2f7fbd;')
        self.state = big('', 17)
        self.state.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setMaximumHeight(10)
        self.box.addStretch()
        for w in (self.time, self.state, self.bar):
            self.box.addWidget(w)
        self.box.addStretch()
        self.week = text('', 'muted')
        self.box.addWidget(self.week)

    def turn(self):
        foco.stop() if foco.state()['fase'] else foco.start(self.work.value(), self.rest.value(), self.what.text())
        self.sync()

    def sync(self):
        now = foco.state()
        left = now['queda'] if now['fase'] else self.work.value() * 60
        self.time.setText(f'{left // 60}:{left % 60:02d}')
        self.state.setText({'foco': now['para'] or 'Concentración', 'pausa': 'Descanso. Levántate y mira lejos.'}.get(now['fase'], 'Cuando quieras.'))
        self.go.setText('Dejarlo' if now['fase'] else 'Empezar')
        whole = (self.rest if now['fase'] == 'pausa' else self.work).value() * 60
        self.bar.setMaximum(whole)
        self.bar.setValue(max(0, whole - left) if now['fase'] else 0)
        rows, day = foco.book(), time.time()
        days = [time.strftime('%Y-%m-%d', time.localtime(day - i * 86400)) for i in range(7)]
        self.week.setText(f'Hoy: {rows.get(days[0], 0)} ratos. Últimos siete días: {sum(rows.get(d, 0) for d in days)}.')


class Hours(Base):
    def __init__(self, page):
        super().__init__(page, 'Para saber cuánto cobrar. Dale a empezar cuando te pongas con un cliente y a parar al acabar. El reloj sigue aunque cierres Nimbo.')
        self.name, self.cost = field('Cliente o proyecto'), field('€ por hora', 120)
        self.go = button('Empezar', self.turn, primary=True)
        self.line(self.name, self.cost, button('Guardar precio', self.price), self.go, stretch=(self.name,))
        self.now = big('')
        self.box.addWidget(self.now)
        row = QHBoxLayout()
        self.sums = table('', 'Proyecto', 'Tiempo', 'Precio', 'Importe')
        self.sums.itemClicked.connect(lambda i: self.name.setText(self.sums.item(i.row(), 1).text()))
        self.list = table('Día', 'Proyecto', 'Tiempo')
        row.addWidget(self.sums, 3)
        row.addWidget(self.list, 2)
        self.box.addLayout(row, 1)
        self.line(None, button('Quitar tramo', self.remove), button('Hoja de este mes', self.export))
        self.rows = []

    def turn(self):
        try:
            horas.stop() if horas.load()['ahora'] else horas.start(self.name.text())
        except ERRORS as error:
            return self.screen.toast('Horas', str(error))
        self.sync()
        return None

    def price(self):
        try:
            if not self.name.text().strip():
                raise ValueError('Escribe antes el cliente')
            horas.price(' '.join(self.name.text().split())[:60], self.cost.text())
        except ValueError as error:
            return self.screen.toast('Horas', 'Escribe el precio con números, por ejemplo 25' if 'float' in str(error) else str(error))
        self.sync()
        return None

    def sync(self):
        data = horas.load()
        now = data['ahora']
        self.now.setText(f"⏱  {now['proyecto']}: {horas.clock(time.time() - now['desde'])}" if now else 'El reloj está parado.')
        self.go.setText('Parar' if now else 'Empezar')
        sums = horas.month(None, data)
        shown = [('⏱' if now and now['proyecto'] == p else '', p, horas.clock(s), f'{c:.2f} €'.replace('.', ',') if c else '—', f'{m:.2f} €'.replace('.', ',') if c else '—') for p, s, c, m in sums]
        self.rows = sorted(data['tramos'], key=lambda t: -t['desde'])[:60]
        mark = (shown, len(data['tramos']))
        if mark == self.seen:
            return
        self.seen = mark
        fill(self.sums, shown)
        fill(self.list, [(time.strftime('%d/%m %H:%M', time.localtime(t['desde'])), t['proyecto'], horas.clock(t['hasta'] - t['desde'])) for t in self.rows])

    def remove(self):
        i = self.list.currentRow()
        if not 0 <= i < len(self.rows):
            return self.screen.toast('Horas', 'Elige antes un tramo de la derecha.')
        if QMessageBox.question(self, 'Quitar tramo', '¿Quitar ese tramo de la cuenta?', YES | NO, NO) == YES:
            horas.remove(self.rows[i]['id'])
            self.sync()
        return None

    def export(self):
        self.attempt('Horas', horas.export, lambda path: QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))))


class Convert(Base):
    def __init__(self, page):
        super().__init__(page, 'Fotos, vídeos y audio, aquí mismo: nada se sube a ninguna web. El original se queda como está y el nuevo aparece a su lado.')
        self.list = QListWidget()
        self.list.setStyleSheet(LIST)
        self.line(button('Elegir archivos…', self.pick, primary=True), button('Vaciar', lambda: self.put([])), None)
        self.box.addWidget(self.list, 1)
        self.note = big('', 15)
        self.box.addWidget(self.note)
        self.jobs = {}
        for part in (('jpg', 'png', 'webp', 'chica', 'pdf'), ('mp4', 'movil', 'gif', 'mp3', 'wav')):
            row = []
            for key in part:
                self.jobs[key] = button(convertir.JOBS[key][0], lambda k=key: self.go(k))
                row.append(self.jobs[key])
            self.line(*row, None)
        self.setAcceptDrops(True)
        self.busy, self.paths = False, []
        self.put([])

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        self.put([u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile() and Path(u.toLocalFile()).is_file()])

    def pick(self):
        paths, _ = QFileDialog.getOpenFileNames(self, 'Qué quieres convertir', str(Path.home()))
        if paths:
            self.put(paths)

    def put(self, paths):
        self.paths = paths
        self.list.clear()
        self.list.addItems(paths or ['Elige archivos o arrástralos aquí.'])
        self.show_jobs()

    def show_jobs(self):
        can = [] if self.busy else convertir.fits(self.paths)
        for key, b in self.jobs.items():
            b.setEnabled(key in can)
        self.note.setText('Convirtiendo… Puedes seguir a lo tuyo.' if self.busy else 'No sé convertir eso, o has mezclado tipos distintos.' if self.paths and not can else 'Elige en qué lo convierto:' if self.paths else '')

    def go(self, job):
        paths, self.busy = list(self.paths), True
        self.show_jobs()

        def work():
            try:
                return convertir.convert(paths, job), ''
            except ERRORS as error:
                return [], str(error)[:220]

        def done(result):
            self.busy = False
            self.show_jobs()
            made, bad = result
            self.screen.toast('Convertir', bad or f"Hecho: {made[0].name}" + (f' y {len(made) - 1} más' if len(made) > 1 else ''))
            if made:
                self.list.clear()
                self.list.addItems([f'✓  {p}' for p in made])
        self.hub.submit('convertir', work, done)


class Heavy(Base):
    def __init__(self, page):
        super().__init__(page, 'Los archivos más grandes de tu carpeta y los repetidos exactos, comparados por dentro. Lo que quites va a la papelera. No mira carpetas ocultas.')
        self.note = big('Pulsa «Mirar». Puede tardar unos minutos.', 15)
        self.line(self.note, button('Mirar', self.look, primary=True), stretch=(self.note,))
        row = QHBoxLayout()
        self.large, self.twins = table('Ocupa', 'Más grandes'), table('Ocupa', 'Repetidos', 'Copias')
        for t in (self.large, self.twins):
            t.itemDoubleClicked.connect(lambda item, w=t: self.show_folder(w))
            t.itemClicked.connect(lambda _, w=t: setattr(self, 'last', w))
            row.addWidget(t, 1)
        self.box.addLayout(row, 1)
        self.line(None, button('Abrir su carpeta', lambda: self.show_folder(self.last)), button('A la papelera', self.trash))
        self.found, self.last = {'grandes': [], 'repes': [], 'gana': 0}, self.large

    def look(self):
        self.note.setText('Mirando tu carpeta… Puedes seguir a lo tuyo.')
        self.attempt('Qué ocupa sitio', pesos.scan, self.show_rows)

    def show_rows(self, found):
        self.found = found
        fill(self.large, [(caja.gigas(round(s / 2**20)), p.replace(str(Path.home()), '~')) for s, p in found['grandes']])
        fill(self.twins, [(caja.gigas(round(s * len(more) / 2**20)), Path(p).name + '\n' + '\n'.join(m.replace(str(Path.home()), '~') for m in more), len(more)) for s, p, more in found['repes']])
        self.twins.resizeRowsToContents()
        self.note.setText(f"En repetidos puedes recuperar {caja.gigas(round(found['gana'] / 2**20))}." if found['gana'] else 'No hay archivos repetidos de más de 1 MB.')

    def paths(self):
        i = self.last.currentRow()
        if self.last is self.large:
            return [self.found['grandes'][i][1]] if 0 <= i < len(self.found['grandes']) else []
        return self.found['repes'][i][2] if 0 <= i < len(self.found['repes']) else []

    def show_folder(self, which):
        self.last = which
        if self.paths():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(self.paths()[0]).parent)))
        else:
            self.screen.toast('Qué ocupa sitio', 'Elige antes algo de la lista.')

    def trash(self):
        paths = self.paths()
        if not paths:
            return self.screen.toast('Qué ocupa sitio', 'Elige antes algo de la lista.')
        keep = '' if self.last is self.large else '\n\nSe queda: ' + self.found['repes'][self.last.currentRow()][1]
        if QMessageBox.question(self, 'A la papelera', '¿Mandar esto a la papelera?\n\n' + '\n'.join(paths[:8]) + (f'\n… y {len(paths) - 8} más' if len(paths) > 8 else '') + keep, YES | NO, NO) == YES:
            self.attempt('Qué ocupa sitio', lambda: pesos.trash(paths), lambda n: (self.screen.toast('Qué ocupa sitio', f'{n} a la papelera.'), QTimer.singleShot(300, self.look)))
        return None


TOOLS = (Slow, Copied, Past, Projects, Focus, Hours, Convert, Heavy)
