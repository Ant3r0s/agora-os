"""Las láminas de la orquesta: los cables, el modo reserva, el médico de guardia y el pleno."""
import time
from pathlib import Path

from PyQt6.QtCore import QObject, Qt, pyqtSignal
from PyQt6.QtWidgets import QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget

import cables
import costumbres
import ia_local
import medico
import pedidos
import pleno
import reserva
import vitral
import vitral_ciudad as ciudad
from pedidos_vista import ago, clear, label

mini = vitral.small_button


class Recado(QObject):
    """Lleva algo de un hilo de trabajo a la pantalla."""
    do = pyqtSignal(object)

    def __init__(self):
        super().__init__()
        self.do.connect(self.run)

    def run(self, fn):
        fn()


class Lateral(QFrame):
    """Lo común: título, una frase, una caja y una lista."""

    def __init__(self, screen, key, name, color, hint='', placeholder=''):
        super().__init__(screen)
        from vitral_escritorio import _Quiet
        self.screen, self.hub, self.key, self.name, self.color, self.session, self.seen = screen, screen.hub, key, name, color, _Quiet(), None
        self.setObjectName('lamina')
        v = self.root = QVBoxLayout(self)
        v.setContentsMargins(16, 10, 16, 12)
        v.setSpacing(8)
        row = QHBoxLayout()
        title = QLabel(name)
        title.setObjectName('laminaTitulo')
        row.addWidget(title, 1)
        row.addWidget(mini('Cerrar ✕', lambda: screen.close_compa(key), 'Cerrar (Esc)'))
        v.addLayout(row)
        self.note = label(hint)
        self.note.setVisible(bool(hint))
        v.addWidget(self.note)
        self.input = QLineEdit()
        self.input.setPlaceholderText(placeholder)
        self.input.setAccessibleName(placeholder or name)
        self.input.setVisible(bool(placeholder))
        v.addWidget(self.input)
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

    def update_quota(self, _state):
        """Cada segundo: solo se repinta si hay algo nuevo."""
        mark = repr(self.mark())
        if mark != self.seen:
            self.seen = mark
            self.paint()

    def mark(self):
        return None

    def paint(self):
        """Cada lámina pinta lo suyo."""

    def empty(self):
        clear(self.box)

    def toast(self, text):
        self.screen.toast(self.name, text)

    def card(self, title, *lines, color='', alert=''):
        card = QFrame()
        card.setObjectName('pedido')
        card.setStyleSheet(f'QFrame#pedido{{border-left:5px solid {color or self.color};}}')
        v = QVBoxLayout(card)
        v.setContentsMargins(12, 9, 10, 9)
        v.setSpacing(4)
        if title:
            v.addWidget(label(title, 'pedidoTexto'))
        for text in filter(None, lines):
            v.addWidget(label(text))
        if alert:
            v.addWidget(label(alert, 'pedidoAviso'))
        self.box.addWidget(card)
        return v

    @staticmethod
    def foot(box, *buttons):
        row = QHBoxLayout()
        row.setSpacing(3)
        for b in filter(None, buttons):
            row.addWidget(b)
        row.addStretch()
        box.addLayout(row)

    def head(self, text):
        self.box.addWidget(label(text, 'laminaTitulo'))


# ---------- los cables ----------
def _combo(rows, value, change):
    box = QComboBox()
    box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    box.setMinimumContentsLength(8)
    for key, text in rows:
        box.addItem(text, key)
    box.setCurrentIndex(max(0, box.findData(value)))
    box.currentIndexChanged.connect(lambda _: change(box.currentData()))
    return box


class Cables(Lateral):
    PLACES = sorted(((a['id'], a['lugar']) for a in ciudad.AG if a['id'] != 'nuevo'), key=lambda r: r[1])
    DAYS = (('todos', 'Todos los días'), ('laborables', 'De lunes a viernes'), ('finde', 'Sábados y domingos'), *((str(k), 'Los ' + d) for k, d in enumerate(('lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábados', 'domingos'))))

    def __init__(self, screen):
        super().__init__(screen, 'cables', 'Cables', '#1fbf83', 'Arrastra de un edificio a otro en la ciudad y tirarás un cable: cuando pase algo en uno, el otro hará su parte.')
        self.row = None
        self.learn = QCheckBox('Aprender de lo que repito y proponerme cables')
        self.learn.setToolTip('Se queda en este PC. Solo apunta qué tipo de archivo llevas a cada carpeta, qué aplicaciones abres y a qué hora, y qué pides varias veces')
        self.learn.setChecked(costumbres.book()['on'])
        self.learn.clicked.connect(self.learning)
        self.root.addWidget(self.learn)
        self.forget = mini('Olvidar lo aprendido', lambda: (costumbres.forget(), self.refresh(), self.toast('Olvidado. Empiezo de cero.')))
        self.root.addWidget(self.forget, 0, Qt.AlignmentFlag.AlignLeft)
        self.paint()

    def learning(self, on):
        costumbres.switch(on)
        self.refresh()

    def refresh(self):
        self.seen = None
        self.hub.cables_mark = None
        self.paint()

    def mark(self):
        return self.row is None and ([(r['id'], r['on'], r['count'], r['note']) for r in cables.rows()], [i[0] for i in self.hub.ideas])

    def paint(self):
        self.empty()
        self.learn.setVisible(self.row is None)
        self.forget.setVisible(self.row is None and self.learn.isChecked())
        if self.row is not None:
            return self.editor()
        rows = cables.rows()
        for key, why, row in self.hub.ideas:
            v = self.card(why, cables.tell(row), color='#ffc861')
            self.foot(v, mini('Ponerlo', lambda k=key, r=row: self.take(k, r)), mini('Cambiarlo antes', lambda r=row: self.edit(r)), mini('No, gracias', lambda k=key: self.refuse(k)))
        for r in rows:
            fail = r['note'].startswith('No pudo')
            when = f"{ago(r['last'])}: {r['note']}" if r['last'] else 'Todavía no ha pasado nada.'
            v = self.card(cables.name_of(r) + ('' if r['on'] else ' (parado)'), cables.tell(r), '' if fail else when, color=ciudad.BY_ID[r['de']]['col'] if r['on'] and r['de'] in ciudad.BY_ID else '#8fa3aa', alert=when if fail else '')
            hand = r['when'] not in ('archivo', 'cable') or r['do'] in ('nota', 'avisar', 'abrir', 'ia')
            self.foot(v, mini('Parar' if r['on'] else 'Encender', lambda r=r: self.flip(r)), mini('Probar ahora', lambda r=r: self.hub.pull(r['id'])) if hand else None, mini('Cambiar', lambda r=r: self.edit(r)), mini('Quitar', lambda r=r: self.drop(r)))
        self.box.addWidget(mini('+ Cable nuevo', lambda: self.edit(cables.draft('files', 'system'))), 0, Qt.AlignmentFlag.AlignLeft)
        if not rows:
            self.head('Para empezar')
            for text, fn in self.starters():
                b = QPushButton()
                b.setObjectName('teja')
                b.setCursor(Qt.CursorShape.PointingHandCursor)
                line = QVBoxLayout(b)
                line.setContentsMargins(11, 8, 11, 8)
                line.addWidget(label(text, 'tejaTexto'))
                b.setMinimumHeight(54)
                b.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
                b.setAccessibleName(text)
                b.clicked.connect(lambda _=False, f=fn: f())
                self.box.addWidget(b)
        self.box.addStretch()
        return None

    def starters(self):
        docs = pedidos.bases()['documentos']

        def bills():
            try:
                cables.put({**cables.draft('web', 'cuentas'), 'when': 'archivo', 'has': 'factura', 'do': 'apuntar', 'file': str(docs / 'Facturas' / 'facturas.csv')})
                cables.put({**cables.draft('cuentas', 'files'), 'when': 'cable', 'do': 'guardar', 'to': str(docs / 'Facturas'), 'mes': True})
            except ValueError as error:
                return self.toast(str(error))
            self.refresh()
            return self.toast('Puestos. Cuentan las facturas que lleguen desde ahora.')

        def digest():
            try:
                cables.put({**cables.draft('web', 'research'), 'when': 'archivo', 'has': '.pdf', 'do': 'casa', 'text': 'Resúmelo en tres frases'})
                cables.put({**cables.draft('research', 'redactor'), 'when': 'cable', 'do': 'nota', 'file': str(docs / 'Apuntes' / 'Lo que llega.md')})
            except ValueError as error:
                return self.toast(str(error))
            self.refresh()
            return self.toast('Puesto. La IA local leerá los PDF que lleguen desde ahora, sin gastar cuota.')
        return ((f'Si llega un PDF a {cables.downloads().name}, la IA local lo resume y lo apunta en un cuaderno, sin cuota', digest),
                (f'Si llega una factura a {cables.downloads().name}, el Banco apunta el total y el Archivo la guarda por meses', bills),
                ('Cada mañana a las 9, la Biblioteca me resume las noticias de lo que me interesa', lambda: self.edit({**cables.draft('flujos', 'research'), 'when': 'hora', 'do': 'ia', 'text': 'Resúmeme en cinco líneas las noticias de hoy sobre inteligencia artificial, con enlaces'})),
                ('Cuando vuelva la cuota de Claude o ChatGPT, que me avise', lambda: self.edit({**cables.draft('flujos', 'system'), 'when': 'cuota', 'do': 'avisar', 'text': 'Ya hay cuota otra vez'})))

    # ----- acciones -----
    def take(self, key, row):
        try:
            cables.put(row)
        except ValueError as error:
            return self.toast(str(error))
        self.hub.ideas = [i for i in self.hub.ideas if i[0] != key]
        return self.refresh()

    def refuse(self, key):
        costumbres.refuse(key)
        self.hub.ideas = [i for i in self.hub.ideas if i[0] != key]
        self.refresh()

    def flip(self, row):
        try:
            cables.put({**row, 'on': not row['on']})
        except ValueError as error:
            self.toast(str(error))
        self.refresh()

    def drop(self, row):
        cables.remove(row['id'])
        self.refresh()
        self.toast('Cable quitado. Tus archivos se quedan donde están.')

    def edit(self, row):
        self.row = dict(row)
        self.paint()

    def leave(self):
        self.row = None
        self.refresh()

    def keep(self):
        try:
            cables.put(self.row)
        except ValueError as error:
            self.wrong.setText(str(error))
            return self.wrong.show()
        self.toast(cables.name_of(self.row) + ': puesto.')
        return self.leave()

    # ----- el editor -----
    def change(self, **more):
        self.row.update(more)
        self.paint()

    def field(self, text, *widgets):
        self.box.addWidget(label(text))
        row = QHBoxLayout()
        row.setSpacing(6)
        for k, w in enumerate(widgets):
            row.addWidget(w, 1 if k == 0 else 0)
        holder = QWidget()
        row.setContentsMargins(0, 0, 0, 0)
        holder.setLayout(row)
        self.box.addWidget(holder)

    def line(self, key, hint=''):
        w = QLineEdit(str(self.row[key]))
        w.setPlaceholderText(hint)
        w.setAccessibleName(hint or key)
        w.textEdited.connect(lambda text: self.row.__setitem__(key, text))
        return w

    def folder(self, key):
        b = QPushButton(pedidos.short(self.row[key]))
        b.setToolTip(self.row[key])
        b.setStyleSheet('text-align:left;')

        def pick():
            start = self.row[key] if Path(self.row[key]).is_dir() else str(pedidos.bases()['documentos'])
            path = QFileDialog.getExistingDirectory(self, '¿Qué carpeta?', start)
            if path:
                self.change(**{key: path})
        b.clicked.connect(lambda _=False: pick())
        return b

    def sheet(self):
        b = QPushButton(pedidos.short(self.row['file']))
        b.setStyleSheet('text-align:left;')

        def pick():
            path, _kind = QFileDialog.getSaveFileName(self, '¿En qué archivo lo apunto?', self.row['file'], options=QFileDialog.Option.DontConfirmOverwrite)
            if path:
                self.change(file=path if Path(path).suffix else path + '.csv')
        b.clicked.connect(lambda _=False: pick())
        return b

    def editor(self):
        r = self.row
        self.head('Cambiar el cable' if r.get('id') else 'Cable nuevo')
        self.field('De', _combo(self.PLACES, r['de'], lambda v: self.change(de=v)))
        self.field('Qué lo enciende', _combo(cables.WHEN.items(), r['when'], lambda v: self.change(when=v)))
        if r['when'] == 'archivo':
            self.field('Carpeta que vigila', self.folder('folder'))
        if r['when'] in ('archivo', 'cable'):
            self.field('Solo si lleva alguna de estas palabras, en el nombre o dentro', self.line('has', 'factura, recibo, .pdf. Vacío: todos'))
        if r['when'] == 'hora':
            sets = {'todos': list(range(7)), 'laborables': [0, 1, 2, 3, 4], 'finde': [5, 6], **{str(k): [k] for k in range(7)}}
            now = next((k for k, v in sets.items() if v == r['dias']), 'todos')
            self.field('Hora y días', self.line('hora', '09:00'), _combo(self.DAYS, now, lambda v: self.row.update(dias=sets[v])))
        if r['when'] == 'web':
            self.box.addWidget(label('Las webs se eligen en Taller, en Vigía de webs.'))
        self.field('A', _combo(self.PLACES, r['a'], lambda v: self.change(a=v)))
        self.field('Qué hace', _combo(cables.DO.items(), r['do'], lambda v: self.change(do=v)))
        if r['do'] in ('guardar', 'copiar'):
            self.field('Dónde', self.folder('to'))
            month = QCheckBox('Una carpeta por mes')
            month.setChecked(r['mes'])
            month.toggled.connect(lambda on: self.row.update(mes=on))
            self.box.addWidget(month)
        if r['do'] in ('apuntar', 'nota'):
            self.field('En qué archivo. Si es una factura, apunta también el total' if r['do'] == 'apuntar' else 'En qué cuaderno', self.sheet())
        if r['do'] in ('ia', 'casa', 'abrir', 'avisar', 'nota'):
            self.field({'ia': 'Qué le pides', 'casa': 'Qué tiene que sacar. Lo que diga sigue por el cable', 'abrir': 'Una web, una aplicación o un archivo', 'avisar': 'Qué te dice', 'nota': 'Qué escribe, además de lo que llegue'}[r['do']],
                       self.line('text', {'ia': 'Resume este documento en cinco líneas', 'casa': 'Resúmelo en tres frases', 'abrir': 'https://… o Dolphin', 'avisar': 'Ha llegado algo nuevo', 'nota': ''}[r['do']]))
        self.wrong = label('', 'pedidoAviso')
        self.wrong.hide()
        self.box.addWidget(self.wrong)
        row = QHBoxLayout()
        keep = QPushButton('Guardar cable')
        keep.setObjectName('primary')
        keep.clicked.connect(lambda _=False: self.keep())
        row.addWidget(keep)
        row.addWidget(mini('Dejarlo', self.leave))
        row.addStretch()
        holder = QWidget()
        holder.setLayout(row)
        self.box.addWidget(holder)
        self.box.addStretch()


# ---------- el modo reserva ----------
class Reserva(Lateral):
    def __init__(self, screen):
        super().__init__(screen, 'reserva', 'Modo reserva', '#f5b21d', 'Cuando Claude y ChatGPT se quedan sin cuota, Ágora sigue: contesta lo que sabe, usa la IA local y una gratuita, y guarda el resto en cola.')
        value = reserva.config()
        self.save, self.free = QCheckBox('Ahorrar cuota: usar solo la reserva'), QCheckBox()
        self.save.setToolTip('Como si se hubiera acabado la cuota: nada se envía a Claude ni a ChatGPT hasta que lo quites')
        self.save.setChecked(value['ahorro'])
        self.save.clicked.connect(lambda on: self.change(ahorro=on))
        self.free.setChecked(value['gratis'])
        self.free.setToolTip('OpenRouter, con tu clave. Solo recibe el texto de la conversación: ni archivos ni carpetas')
        self.free.clicked.connect(lambda on: self.change(gratis=on))
        self.root.insertWidget(2, self.save)
        self.root.insertWidget(3, self.free)
        self.home = QCheckBox('Usar la IA local de este PC')
        self.home.setChecked(value['local'])
        self.home.setToolTip('Lee tus documentos, busca archivos, abre cosas, pone avisos y escribe notas sin internet. Ocupa entre 1 y 3 GB de memoria mientras trabaja y se apaga sola')
        self.home.clicked.connect(lambda on: self.change(local=on))
        self.home.setVisible(ia_local.motor.ready())
        self.root.insertWidget(4, self.home)
        self.paint()

    def change(self, **value):
        reserva.configure(**value)
        self.hub.reserve_turn()
        self.paint()

    def mark(self):
        return [r['id'] for r in reserva.queue()], reserva.active(), reserva.used_today(), int(reserva.back())

    def paint(self):
        self.empty()
        on, back = reserva.active(), reserva.moment(reserva.back())
        self.free.setText(f'Usar una IA gratuita para hablar ({reserva.used_today()} de unas {reserva.GRATIS} hoy)')
        self.card('Ágora está en reserva' if on else 'Hay cuota: todo va con normalidad', ('La has encendido tú.' if reserva.config()['ahorro'] else f'Vuelve {back}.' if back else '') if on else '', color='#f5b21d' if on else '#22c08f')
        rows = reserva.queue()
        self.head('En cola' if rows else 'La cola está vacía')
        if not rows:
            self.box.addWidget(label('Aquí espera lo que necesita cuota. También puedes dejar algo para la noche con «Esta noche», en la caja de Pedir.'))
        for r in rows:
            place = ciudad.BY_ID.get(r['slot'], {}).get('lugar') or {'vidrio-claude': 'Claude', 'vidrio-gpt': 'ChatGPT', 'vidrio-local': 'IA local'}.get(r['slot'], 'Ágora')
            when = 'A partir de ' + reserva.moment(r['after']).replace('hoy a', 'hoy, a') if r['after'] > time.time() else 'En cuanto haya cuota'
            v = self.card(' '.join(r['text'].split())[:150], f'{place}. {when}.', color=ciudad.BY_ID.get(r['slot'], {}).get('col', '#ffd38a'))
            self.foot(v, None if on else mini('Ahora', lambda r=r: self.hub.launch_queued(r)), mini('Quitar', lambda r=r: (reserva.remove(r['id']), self.paint())))
        self.box.addStretch()


# ---------- el médico ----------
class Medico(Lateral):
    def __init__(self, screen):
        super().__init__(screen, 'medico', 'Médico de guardia', '#4f7fd6', 'Si una aplicación se cierra de golpe, la Fortaleza mira qué ha pasado. Esto no gasta cuota.')
        self.paint()

    def mark(self):
        return [c['id'] for c in medico.book()['casos']]

    def paint(self):
        self.empty()
        rows = medico.book()['casos'][::-1]
        if not rows:
            self.box.addWidget(label('Ninguna aplicación se ha cerrado de golpe desde que hay médico.'))
        for c in rows[:25]:
            times = f", y ya van {c['times']}" if c['times'] > 1 else ''
            v = self.card(c['name'], f"{ago(c['at'])}{times}", f"Qué pasó: {c['what']}. {c['why']}" if c['sig'] != 6 else f"Qué pasó: {c['what']}. {c['why']}", *(f'Qué probar: {t}' for t in c['tips']), color='#ee4438' if c['times'] > 2 else '#4f7fd6')
            v.itemAt(0).widget().setToolTip('\n'.join(filter(None, (c['package'], c['trace']))))
            self.foot(v, mini('Que lo investigue la Fortaleza', lambda c=c: self.ask(c), 'Deja escrita la pregunta con los datos del fallo. Gasta cuota al enviarla'))
        self.box.addStretch()

    def ask(self, case):
        self.screen.open_compa('seguridad').view.use(medico.prompt(case))


# ---------- el pleno ----------
class Pleno(Lateral):
    def __init__(self, screen):
        super().__init__(screen, 'pleno', 'Pleno', '#29a3e0', 'Tres edificios discuten una decisión y tú votas.', '¿Qué tienes que decidir?')
        self.team, self.touched, self.debate, self.words, self.stands, self.lanes = list(pleno.USUAL), False, None, {}, None, {}
        self.question = ''
        seats = QHBoxLayout()
        seats.setSpacing(4)
        self.seats = []
        for k in range(3):
            b = QPushButton()
            b.setObjectName('mini')
            b.setToolTip('Cambiar quién se sienta aquí')
            b.clicked.connect(lambda _=False, k=k: self.pick(k))
            seats.addWidget(b)
            self.seats.append(b)
        seats.addStretch()
        self.go = QPushButton('Abrir el pleno')
        self.go.setObjectName('primary')
        self.go.clicked.connect(self.start)
        self.root.insertLayout(3, seats)
        self.cost = label('')
        foot = QHBoxLayout()
        foot.addWidget(self.cost, 1)
        foot.addWidget(self.go)
        self.root.insertLayout(4, foot)
        self.input.textChanged.connect(self.think)
        self.input.returnPressed.connect(self.start)
        self.think('')
        self.paint()

    def think(self, text):
        if not self.touched and self.debate is None:
            self.team = pleno.seats(text)
        self.show_seats()

    def show_seats(self):
        for b, k in zip(self.seats, self.team):
            b.setText(ciudad.BY_ID[k]['lugar'] + ' ▾')
            b.setStyleSheet(f"padding-left:5px;padding-right:5px;border-bottom:3px solid {ciudad.BY_ID[k]['col']};")
        self.cost.setText('Lo discutirá la IA local: gratis, más despacio y con menos criterio.' if self.hub.route == 'local' else 'Sin cuota: usará la IA gratuita o la local.' if reserva.active() else 'Gasta unas seis respuestas de tu cuota, entre Claude y ChatGPT.')

    def pick(self, k):
        menu = QMenu(self)
        for key, place in Cables.PLACES:
            if key not in self.team:
                menu.addAction(f"{place}: {ciudad.BY_ID[key]['hace'].lower()}", lambda key=key: self.sit(k, key))
        menu.exec(self.seats[k].mapToGlobal(self.seats[k].rect().bottomLeft()))

    def sit(self, k, key):
        self.team[k], self.touched = key, True
        self.show_seats()

    def start(self):
        if self.debate is not None:
            self.debate.stop()
            return self.go.setText('Parando…')
        text = self.input.text().strip()
        if len(text) < 8:
            self.toast('Escribe la decisión con un poco más de detalle.')
            return self.input.setFocus()
        self.question, self.words, self.stands = text, {}, None
        note = self.hub.note
        self.debate = pleno.Pleno(text, self.team, lambda *a: note.do.emit(lambda: self.hear(*a)), lambda *a: note.do.emit(lambda: self.close_debate(*a)), self.hub.route == 'local')
        self.debate.start()
        self.go.setText('Parar')
        return self.paint()

    def alive(self):
        from PyQt6 import sip
        return not sip.isdeleted(self)

    def hear(self, who, lap, text, done):
        if not self.alive():
            return
        fresh = (who, lap) not in self.words
        self.words[who, lap] = text
        if fresh or (who, lap) not in self.lanes:
            view = self.screen.pages.get('workspace')
            if view is not None:
                view.port.life.ping(who)
            return self.paint()
        said = pleno.split(text)[0]
        self.lanes[who, lap].setText(said)
        return None

    def close_debate(self, stands, stopped):
        if not self.alive():
            return
        self.debate, self.stands = None, stands
        self.go.setText('Abrir el pleno')
        if stopped:
            self.toast('Pleno parado.')
        self.paint()

    def paint(self):
        self.empty()
        self.lanes = {}
        if self.question:
            self.box.addWidget(label(self.question, 'pedidoTexto'))
        for lap, title in ((1, 'Primera ronda'), (2, 'Se contestan')):
            rows = [k for k in self.team if (k, lap) in self.words]
            if rows:
                self.head(title)
            for k in rows:
                v = self.card(ciudad.BY_ID[k]['lugar'], color=ciudad.BY_ID[k]['col'])
                said = label(pleno.split(self.words[k, lap])[0])
                said.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                v.addWidget(said)
                self.lanes[k, lap] = said
        if self.debate is not None and not self.words:
            self.box.addWidget(label('Cada uno está pensando lo suyo, sin oír a los demás.'))
        if self.stands:
            self.head('Tu voto')
            for k, stand in self.stands.items():
                b = QPushButton()
                b.setObjectName('teja')
                b.setStyleSheet(f"QPushButton#teja{{border-left:5px solid {ciudad.BY_ID[k]['col']};}}")
                b.setCursor(Qt.CursorShape.PointingHandCursor)
                inner = QVBoxLayout(b)
                inner.setContentsMargins(11, 7, 11, 7)
                inner.setSpacing(1)
                inner.addWidget(label(stand, 'tejaTexto'))
                inner.addWidget(label(ciudad.BY_ID[k]['lugar']))
                b.setMinimumHeight(56)
                b.setAccessibleName('Votar: ' + stand)
                b.clicked.connect(lambda _=False, t=stand: self.vote(t))
                self.box.addWidget(b)
            own = QLineEdit()
            own.setPlaceholderText('Otra cosa: escríbela y pulsa Intro')
            own.returnPressed.connect(lambda: own.text().strip() and self.vote(own.text().strip()))
            self.box.addWidget(own)
        elif not self.question:
            past = pleno.history()[::-1]
            if past:
                self.head('Lo que has decidido')
            for r in past[:12]:
                self.card(r['question'], ago(r['at']), 'Votaste: ' + r['vote'])
        self.box.addStretch()

    def vote(self, text):
        pleno.record(self.question, self.stands, text)
        self.question, self.words, self.stands = '', {}, None
        self.input.clear()
        self.paint()
        self.toast('Decidido: ' + text)

    def closeEvent(self, event):
        super().closeEvent(event)

    def leave(self):
        """Al cerrar la lámina, el debate no sigue gastando a escondidas."""
        if self.debate is not None:
            self.debate.stop()


SHEETS = {'cables': Cables, 'reserva': Reserva, 'medico': Medico, 'pleno': Pleno}


def key_menu(compa, at):
    """La llave de un edificio: qué carpetas ve."""
    import nimbo_llaves as llaves
    slot, screen, mine = compa.key, compa.screen, llaves.folders(compa.key)
    menu = QMenu(compa)

    def put(rows, text):
        try:
            llaves.put(slot, rows)
        except ValueError as error:
            return screen.toast('Llave', str(error))
        compa.show_key()
        return screen.toast('Llave', text)

    def give():
        path = QFileDialog.getExistingDirectory(compa, f'¿Qué carpeta puede ver {compa.short}?', str(pedidos.bases()['documentos']))
        if path:
            put([*(mine or []), path], f'{compa.short} solo ve lo que le has dado. Vale desde el próximo mensaje.')
    if mine is None:
        menu.addAction('Sin llave: puede ver tus archivos').setEnabled(False)
        menu.addAction('Echar la llave: solo su taller', lambda: put([], f'{compa.short} solo ve su taller. Vale desde el próximo mensaje.'))
        menu.addAction('Que vea solo una carpeta…', give)
    else:
        menu.addAction('Con llave. Solo ve su taller' + (' y:' if mine else '')).setEnabled(False)
        for f in mine:
            menu.addAction('Quitarle ' + pedidos.short(f), lambda f=f: put([x for x in mine if x != f], 'Ya no ve esa carpeta.'))
        menu.addAction('Darle otra carpeta…', give)
        menu.addSeparator()
        menu.addAction('Quitar la llave', lambda: put(None, f'{compa.short} vuelve a ver tus archivos.'))
    menu.exec(at)
