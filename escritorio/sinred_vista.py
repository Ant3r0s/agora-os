"""Lámina «Sin internet»: lo que este PC sabe hacer solo (pensar, traducir, buscar por lo que recuerdas y hablar con voz natural), y descargarlo o quitarlo."""
import subprocess
import sys
import threading
from pathlib import Path

from PyQt6.QtCore import QObject, QSettings, pyqtSignal
from PyQt6.QtWidgets import QCheckBox, QHBoxLayout, QPushButton

import ia_local
import modelos
import sentido
import subtitulos_motor
from actividad import Actividad
from maravillas_vista import Lamina
from orquesta_vista import mini
from pedidos_vista import label

COLOR = '#2fd3a0'
WHERE = {'pensar': 'En Tu día, en Pedir, en la barra y cuando se acaba la cuota.', 'traducir': 'En la gota (elige un texto), en la lupa, en Correo y en los subtítulos.', 'buscar': 'En la lupa: escribe «aquel papel del seguro del coche», aunque el archivo se llame scan_0043.', 'voz': 'Al leer en voz alta y cuando hablas con Ágora.'}


def big(n):
    return f'{n / 1e9:.1f} GB'.replace('.', ',') if n >= 1e9 else f'{n / 1e6:.0f} MB'


class Bajada(QObject):
    """Una descarga en marcha. Vive en Ágora, no en la lámina: puedes cerrarla."""
    moved, over = pyqtSignal(float), pyqtSignal(str)
    live = {}

    def __init__(self, hub, name):
        super().__init__(hub if isinstance(hub, QObject) else None)
        self.name, self.part, self.halt = name, 0.0, threading.Event()
        self.show = Actividad('org.nimbo.Centro', 'Descargando: ' + modelos.SETS[name]['titulo'], para=self.halt.set)
        self.moved.connect(self.move)
        self.over.connect(self.end)
        Bajada.live[name] = self
        threading.Thread(target=self.work, daemon=True).start()

    def work(self):
        try:
            modelos.fetch(self.name, self.moved.emit, self.halt.is_set)
            self.over.emit('')
        except modelos.Stopped:
            self.over.emit('Descarga parada.')
        except ValueError as error:
            self.over.emit(str(error))
        except Exception as error:
            print('Ágora: descarga', type(error).__name__, flush=True)
            self.over.emit('No se ha podido descargar. Mira si hay internet y prueba otra vez.')

    def move(self, part):
        self.part = part
        self.show.va(parte=part)

    def end(self, why):
        self.show.acaba(not why, fallo=why or None)
        if self.name == 'pensar' and not why and not ia_local.motor.busy:
            threading.Thread(target=ia_local.motor.stop, daemon=True).start()        # la próxima vez arranca con el nuevo
        Bajada.live.pop(self.name, None)
        Bajada.said = why
        self.deleteLater()

    said = ''


class SinRed(Lamina):
    def __init__(self, screen):
        super().__init__(screen, 'sinred', 'Sin internet', COLOR, 'Lo que este PC sabe hacer solo: ni sale nada fuera, ni gasta cuota.')

    def mark(self):
        return [modelos.ready(n) for n in modelos.SETS], {k: round(v.part, 2) for k, v in Bajada.live.items()}, sentido.conf(), sentido.count(), Bajada.said, self.timbre()

    @staticmethod
    def timbre():
        return QSettings('Taller', 'Voz').value('timbre', 'cobre')

    def paint(self):
        self.empty()
        for name in modelos.SETS:
            row, live = modelos.SETS[name], Bajada.live.get(name)
            here, mega, left = modelos.ready(name), big(modelos.size(name)), big(modelos.missing(name))
            v = self.card(row['titulo'], row['para'] + '.', WHERE[name], '' if here else f"{mega}{'' if left == mega else ', y faltan ' + left} · {row['de']}")
            if live:
                v.addWidget(label(f'Descargando: {live.part:.0%}', 'pedidoTexto'))
                self.foot(v, mini('Parar', live.halt.set))
                continue
            if not here:
                self.foot(v, mini(f'Descargar, {left}', lambda n=name: self.fetch(n)))
                continue
            getattr(self, name)(v)
            self.foot(v, mini('Quitarlo', lambda n=name: self.drop(n), f'Libera {mega}'))
        if Bajada.said:
            self.box.addWidget(label(Bajada.said))
        self.box.addStretch()

    def fetch(self, name):
        Bajada.said = ''
        if name not in Bajada.live:
            Bajada(self.hub, name)
        self.update_quota(None)

    def drop(self, name):
        if name == 'pensar':
            ia_local.motor.stop()
        modelos.remove(name)
        if name == 'buscar':
            sentido.forget_all()
        if name == 'voz' and self.timbre() in ('lola', 'rafael'):
            QSettings('Taller', 'Voz').setValue('timbre', 'cobre')
        self.toast('Quitado. Puedes volver a descargarlo cuando quieras.')
        self.update_quota(None)

    def tick(self, box, text, on, fn):
        w = QCheckBox(text)
        w.setChecked(on)
        w.toggled.connect(fn)
        box.addWidget(w)

    # ---------- lo de cada uno ----------
    def pensar(self, v):
        v.addWidget(label('Se enciende sola al hablarle y se apaga a los cuatro minutos. Pide 2,2 GB de memoria libre. Claude y ChatGPT aciertan más: comprueba lo importante.', 'muted'))

    def traducir(self, v):
        self.tick(v, 'Subtítulos: pasar el inglés al español', subtitulos_motor.translating(), subtitulos_motor.translating)

    def buscar(self, v):
        on, n = sentido.conf()['activo'], sentido.count()
        self.tick(v, 'Leer mis documentos para encontrarlos así', on, lambda yes: (sentido.conf(activo=yes), self.update_quota(None)))
        if on:
            v.addWidget(label(f'Conoce {n} cosas tuyas: documentos, notas, correos y fotos con letras. Lee lo nuevo cuando el equipo está tranquilo.' if n else 'Empezará a leer en cuanto el equipo esté tranquilo.'))
        v.addWidget(label('No abre nada que por su nombre guarde claves. Lo que sabe está solo en este PC.', 'muted'))
        if n:
            self.foot(v, mini('Olvidar todo lo leído', lambda: (sentido.forget_all(), sentido.conf(activo=False), self.toast('Olvidado. Queda apagado.'), self.update_quota(None))))

    def voz(self, v):
        import assistant
        row, now = QHBoxLayout(), self.timbre()
        for key in ('lola', 'rafael', 'cobre', 'arcilla'):
            if assistant.voice_ready(key):
                b = QPushButton(assistant.VOICES[key][0].split(' · ')[0])
                b.setObjectName('mini')
                b.setCheckable(True)
                b.setChecked(key == now)
                b.clicked.connect(lambda _=False, k=key: self.pick(k))
                row.addWidget(b)
        row.addStretch()
        v.addLayout(row)
        v.addWidget(label('Lola y Rafael son las naturales; a Rafael se le entiende mejor. Tardan un poco más en empezar, y las respuestas de una palabra puede decirlas la voz de siempre. Al tocar una, la oyes y se queda puesta.', 'muted'))

    def pick(self, key):
        store = QSettings('Taller', 'Voz')
        store.setValue('timbre', key)
        store.sync()
        proc = subprocess.Popen([sys.executable, str(Path(__file__).with_name('gota_motor.py')), 'leer', 'local'], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        proc.stdin.write('Buenas tardes. Así sueno yo cuando te leo algo en voz alta.'.encode())
        proc.stdin.close()
        self.update_quota(None)


SHEETS = {'sinred': SinRed}
