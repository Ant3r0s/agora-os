"""Las láminas de lo nuevo: la aduana, la paloma, la catedral, el juzgado, el museo y el sindicato."""
import datetime
import time
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QFileDialog, QLabel, QProgressBar, QPushButton

import aduana
import barrio
import catedral
import medico
import museo
import paloma
import pedidos
from orquesta_vista import Lateral, mini
from pedidos_vista import ago, label


def size(n):
    return f'{n / 1e6:.1f} MB'.replace('.', ',') if n >= 1e5 else f'{max(1, round(n / 1000))} KB'


class Suelta(QPushButton):
    """El sitio donde se sueltan archivos. Pulsándolo, se eligen."""

    def __init__(self, text, fn):
        super().__init__(text)
        self.fn = fn
        self.setObjectName('teja')
        self.setMinimumHeight(84)
        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet('QPushButton#teja{border:2px dashed #7f9ba3;font-weight:600;text-align:center;}')
        self.clicked.connect(self.pick)

    def pick(self):
        rows, _kind = QFileDialog.getOpenFileNames(self, '¿Qué archivo?', str(pedidos.bases()['documentos']))
        if rows:
            self.fn(rows)

    def dragEnterEvent(self, event):
        if any(u.isLocalFile() for u in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self, event):
        rows = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile() and Path(u.toLocalFile()).is_file()]
        if rows:
            event.acceptProposedAction()
            self.fn(rows)


class Lamina(Lateral):
    """Una lámina con sitio para soltar archivos."""

    def foot(self, box, *buttons):
        """En una lámina estrecha, de dos en dos: que no se corten."""
        row, each = [b for b in buttons if b], 2 if self.screen.compact else 4
        for k in range(0, len(row), each):
            Lateral.foot(box, *row[k:k + each])

    def drop_here(self, text, fn):
        self.zone = Suelta(text, fn)
        self.root.insertWidget(3, self.zone)

    def picture(self, image, tip=''):
        """Una imagen al ancho de la lámina, nítida en cualquier pantalla."""
        wide, ratio = self.width() - 64, self.devicePixelRatioF()
        shown = QPixmap.fromImage(image.scaledToWidth(round(wide * ratio), Qt.TransformationMode.SmoothTransformation))
        shown.setDevicePixelRatio(ratio)
        w = QLabel()
        w.setPixmap(shown)
        w.setAccessibleName(tip)
        w.setToolTip(tip)
        return w

    def phone_on(self):
        remote = getattr(self.hub, '_remote', None)
        return bool(remote and remote.server)

    def open_path(self, path):
        self.hub.open_any(path)

    def fly(self, path):
        try:
            row = paloma.offer(path)
        except (ValueError, OSError) as error:
            return self.toast(str(error))
        near = bool(self.hub.remote().phones) if self.phone_on() else None
        self.toast(f"{row['nombre']} va en la paloma. " + ('Recógelo en el móvil.' if near else 'Abre el mando en el móvil para recogerlo.' if near is not None else 'Enciende antes el mando del móvil, en Extras.'))
        return self.update_quota(None)


class Aduana(Lamina):
    def __init__(self, screen):
        super().__init__(screen, 'aduana', 'Aduana', '#4f7fd6', 'Pasa por aquí un archivo antes de enviarlo: te digo si lleva algo que no querías mandar. Se mira en este PC.')
        self.rows = []
        self.drop_here('Suelta aquí lo que vayas a enviar\no pulsa para elegirlo', self.take)
        self.paint()

    def take(self, paths):
        self.rows = [{'nombre': Path(p).name, 'path': p, 'rows': None} for p in paths[:8]]
        self.paint()

        def work():
            found = []
            for p in paths[:8]:
                try:
                    found.append(aduana.inspect(p))
                except (ValueError, OSError):
                    pass
            return found

        def done(found):
            self.rows = found
            self.paint()
        self.hub.submit('aduana', work, done)

    def clean(self, row):
        def work():
            try:
                return aduana.inspect(aduana.clean(row['path']))
            except ValueError as error:
                return str(error)

        def done(found):
            if isinstance(found, str):
                return self.toast(found)
            self.rows = [{**found, 'hecha': True} if r['path'] == row['path'] else r for r in self.rows]
            return self.paint()
        self.hub.submit('aduana', work, done)

    def paint(self):
        self.empty()
        for r in self.rows:
            if r['rows'] is None:
                self.card(r['nombre'], 'Mirando dentro…')
                continue
            bad = [x for x in r['rows'] if x['grave']]
            state = 'Alto: mira esto antes de mandarlo' if bad else 'Puede pasar. Solo un aviso' if r['rows'] else 'Puede pasar. No veo nada raro' if r['mirado'] else 'Este tipo de archivo no sé leerlo: míralo tú'
            v = self.card(r['nombre'], ('Copia limpia, junto al original. ' if r.get('hecha') else '') + ('' if bad else state), color='#e0705f' if bad else '#1fbf83' if r['mirado'] else '#ffc861', alert=state if bad else '')
            for x in r['rows']:
                v.addWidget(label(f"{x['que']}: {x['muestra']}"))
            self.foot(v, mini('Hacer copia limpia', lambda r=r: self.clean(r), 'Quita posición, cámara y autor. El original se queda como está') if r['limpia'] else None,
                      mini('Mandar al móvil', lambda r=r: self.fly(r['path'])), mini('Abrir carpeta', lambda r=r: self.open_path(str(Path(r['path']).parent))))
        if not self.rows:
            self.box.addWidget(label('Busco dónde se hizo una foto, DNI, cuentas, tarjetas, contraseñas, correos, teléfonos, comentarios olvidados y cambios sin aceptar.'))
        self.box.addStretch()


class Paloma(Lamina):
    def __init__(self, screen):
        super().__init__(screen, 'paloma', 'Paloma mensajera', '#6fb7e6', 'Lleva archivos de hasta 300 MB al móvil por tu wifi. No salen de casa.')
        self.drop_here('Átale un archivo a la pata\no pulsa para elegirlo', lambda rows: [self.fly(p) for p in rows[:6]])
        self.paint()

    def mark(self):
        return [(r['id'], r['va'], r['hecho']) for r in paloma.waiting()], self.phone_on()

    def paint(self):
        self.empty()
        if not self.phone_on():
            v = self.card('El mando del móvil está apagado', 'Enciéndelo en Extras y abre su página en el móvil.')
            self.foot(v, mini('Ir a Extras', lambda: self.screen.page('extras')))
        rows = paloma.waiting()[::-1]
        for r in rows:
            v = self.card(r['nombre'], size(r['peso']) + ('. Entregado' if r['hecho'] else '. Volando' if r['va'] else '. Esperando en el tejado: recógelo en el móvil'))
            if r['va'] and not r['hecho']:
                bar = QProgressBar()
                bar.setRange(0, 100)
                bar.setValue(round(100 * r['va'] / r['peso']))
                v.addWidget(bar)
            self.foot(v, mini('Quitar' if r['hecho'] else 'Que no vaya', lambda r=r: (paloma.forget(r['id']), self.update_quota(None))))
        if not rows:
            self.box.addWidget(label('La paloma está descansando. Lo que le des espera una hora.'))
        self.box.addStretch()


class Catedral(Lamina):
    def __init__(self, screen):
        super().__init__(screen, 'catedral', 'La catedral del año', '#a07cf0', 'Cada pedido que terminas pone un vidrio del color de su edificio. Cada día, una ventana distinta.')
        self.day = datetime.date.today()
        self.paint()

    def mark(self):
        return sum(not r['busy'] for r in self.hub.pedidos), datetime.date.today().isoformat()

    def turn(self, step):
        found = sorted({*catedral.days(self.hub.pedidos), datetime.date.today()})
        near = [d for d in found if (d > self.day if step > 0 else d < self.day)]
        if near:
            self.day = near[0] if step > 0 else near[-1]
            self.paint()

    def keep(self, image, name):
        try:
            folder = pedidos.HOME / 'Imágenes' / 'Vidrieras'
            folder.mkdir(parents=True, exist_ok=True)
            if not image.save(str(folder / name)):
                raise OSError
        except OSError:
            return self.toast('No he podido guardarla en Imágenes.')
        return self.toast(f'Guardada en Imágenes, Vidrieras, como {name}')

    def paint(self):
        self.empty()
        rows, now = self.hub.pedidos, datetime.date.today()
        n = len(catedral.days(rows).get(self.day, []))
        name = 'Hoy' if self.day == now else f'{self.day.day} de {catedral.MONTHS[self.day.month - 1]}'
        one = catedral.today(rows, self.day, (760, 760))
        v = self.card(f"{name}: {n} {'vidrio' if n == 1 else 'vidrios'}")
        v.addWidget(self.picture(one, f'Vidriera del {self.day}'))
        self.foot(v, mini('‹ Día anterior', lambda: self.turn(-1)), mini('Día siguiente ›', lambda: self.turn(1)), mini('Guardar', lambda: self.keep(catedral.today(rows, self.day, (1520, 1840)), f'{self.day}.png')))
        whole = catedral.cathedral(rows, self.day.year)
        v = self.card(f'{self.day.year}', catedral.sentence(rows))
        v.addWidget(self.picture(whole, f'La catedral de {self.day.year}'))
        self.foot(v, mini('Guardar', lambda: self.keep(catedral.cathedral(rows, self.day.year, (3200, 2400)), f'Catedral {self.day.year}.png')))
        self.box.addStretch()


class Juzgado(Lamina):
    def __init__(self, screen):
        super().__init__(screen, 'juzgado', 'Juzgado de ventanas', '#e0705f', 'Aquí se juzga a las ventanas que llevas horas sin mirar. Solo se cierra una si tú firmas.')
        self.skip = set()
        self.paint()

    def mark(self):
        return [(k, int(unseen // 3600)) for k, unseen, _ in barrio.accused(self.hub.native.clients)]

    def paint(self):
        self.empty()
        clients = self.hub.native.clients
        rows = [r for r in barrio.accused(clients) if r[0] not in self.skip]
        for key, unseen, opened in rows[:1]:
            m = clients[key]
            who = str(m.get('title') or m.get('app') or 'Una ventana')[:70]
            case = barrio.trial(who, unseen, opened, key)
            v = self.card(f'El barrio contra «{who}»')
            for name, text in (('Fiscal', case['fiscal']), ('Defensa', case['defensa']), ('Sentencia', case['sentencia'])):
                v.addWidget(label(name, 'pedidoVivo'))
                v.addWidget(label(text))
            self.foot(v, mini('Firmar y cerrarla', lambda k=key: self.execute(k), 'La cierra como si pulsaras su X: si tiene algo sin guardar, preguntará'), mini('Indultar una semana', lambda k=key: self.pardon(k)), mini('Otro caso', lambda k=key: (self.skip.add(k), self.paint())))
        if len(rows) > 1:
            self.box.addWidget(label(f"{len(rows) - 1} {'caso espera' if len(rows) == 2 else 'casos esperan'} en el pasillo."))
        if not rows:
            self.box.addWidget(label('No hay acusadas: ninguna ventana lleva más de seis horas sin que la mires.'))
        self.box.addWidget(label('Las pestañas de dentro del navegador no puedo verlas: juzgo ventanas enteras.'))
        self.box.addStretch()

    def execute(self, key):
        if key in self.hub.native.clients:
            self.hub.native.close(key)
            self.toast('Sentencia firmada. Descanse en paz.')
        self.skip.add(key)
        self.paint()

    def pardon(self, key):
        barrio.pardon(key)
        self.toast('Indultada. Una semana sin juicios.')
        self.paint()


class Museo(Lamina):
    def __init__(self, screen):
        super().__init__(screen, 'museo', 'Museo de los errores', '#d9a441', 'Cada aplicación que se cerró de golpe, colgada como se merece.')
        self.paint()

    def mark(self):
        return [c['id'] for c in medico.book()['casos']]

    def paint(self):
        self.empty()
        rows = medico.book()['casos'][::-1]
        for c in rows[:12]:
            art = museo.piece(c)
            v = self.card(art['titulo'])
            v.addWidget(self.picture(museo.paint(c, 800, 460), art['titulo']))
            v.addWidget(label(f"{c['name']}, {ago(c['at'])}. {art['tecnica']}."))
            v.addWidget(label(f"«{art['critica']}» — La crítica"))
            self.foot(v, mini('Qué pasó de verdad', lambda: self.screen.open_compa('medico')))
        if not rows:
            self.box.addWidget(label('Sala vacía: nada se ha roto todavía. El director del museo está desolado.'))
        self.box.addStretch()


class Sindicato(Lamina):
    def __init__(self, screen):
        super().__init__(screen, 'sindicato', 'Sindicato de habitantes', '#ee4f9b', 'De una a seis de la mañana, tras hora y media seguida, el barrio para. No bloquea nada: es solo un aviso con pancartas.')
        self.paint()

    def mark(self):
        return self.hub.strike

    def paint(self):
        self.empty()
        if self.hub.strike:
            v = self.card('Huelga general', f'Son las {time.strftime("%H:%M")} y nadie ha cenado como es debido. El comité pide una de estas tres:')
            for kind, (title, _wait, _said) in barrio.DEALS.items():
                v.addWidget(mini(title, lambda k=kind: self.sign(k)), 0, Qt.AlignmentFlag.AlignLeft)
        else:
            self.box.addWidget(label('Hay paz social. El comité está jugando al dominó.'))
        self.box.addStretch()

    def sign(self, kind):
        said = barrio.deal(kind)
        self.hub.strike = False
        self.hub.whisper(said)
        self.paint()


SHEETS = {'aduana': Aduana, 'paloma': Paloma, 'catedral': Catedral, 'juzgado': Juzgado, 'museo': Museo, 'sindicato': Sindicato}
