"""El móvil como una ventana más: se ve, se maneja con el ratón y se le sueltan archivos. Lo mueve scrcpy, con tu permiso en el propio móvil."""
import json
import re
import subprocess
import time
from pathlib import Path

from PyQt6 import sip
from PyQt6.QtWidgets import QCheckBox, QFileDialog, QLineEdit, QPushButton

from orquesta_vista import Lateral, mini
from pedidos_vista import label

FILE = Path.home() / '.config/nimbo/telefono.json'
SPOT = r'(?:\d{1,3}\.){3}\d{1,3}:\d{2,5}'


def adb(*args, wait=8, text=None):
    try:
        done = subprocess.run(['adb', *args], input=text, capture_output=True, text=True, timeout=wait)
    except FileNotFoundError:
        raise ValueError('Falta «adb» en este PC.') from None
    except subprocess.TimeoutExpired:
        raise ValueError('El móvil no contesta. Mira que siga en la misma red y con la pantalla encendida.') from None
    return done.stdout + done.stderr


def phones():
    """{serie: (estado, nombre)} y los que se anuncian en la red con la depuración inalámbrica puesta."""
    rows = {}
    for line in adb('devices', '-l').splitlines():
        m = re.match(r'(\S+)\s+(device|unauthorized|offline|recovery|no permissions)\b(.*)', line)
        if m:
            name = re.search(r'model:(\S+)', m[3])
            rows[m[1]] = (m[2], name[1].replace('_', ' ') if name else m[1])
    near = [] if any(s == 'device' for s, _n in rows.values()) else re.findall(r'_adb-tls-connect\._tcp\.?\s+(' + SPOT + ')', adb('mdns', 'services'))
    return {'moviles': rows, 'cerca': list(dict.fromkeys(near))}


def pair(spot, code):
    """El código va por la entrada, no a la vista de otros programas."""
    if not re.fullmatch(SPOT, spot):
        raise ValueError('La dirección es como 192.168.1.40:37215, la que enseña el móvil.')
    if not re.fullmatch(r'\d{6}', code):
        raise ValueError('El código son seis números.')
    said = adb('pair', spot, wait=20, text=code + '\n')
    if 'Successfully paired' not in said:
        raise ValueError('No se han emparejado. El código caduca enseguida: pide otro en el móvil.')
    return 'Emparejado. Ahora pulsa Conectar.'


def connect(spot):
    said = adb('connect', spot, wait=12)
    if not re.search(r'connected to', said) or 'failed' in said or 'cannot' in said:
        raise ValueError('No he podido conectar con el móvil.')
    return 'Conectado.'


def push(serial, paths):
    for p in paths:
        said = adb('-s', serial, 'push', '--', p, '/sdcard/Download/', wait=600)
        if 'pushed' not in said or 'error' in said:
            raise ValueError(f'«{Path(p).name}» no ha llegado.')
    return f'En el móvil, en Descargas: {len(paths)}.'


def options(**changes):
    try:
        now = json.loads(FILE.read_text())
    except (OSError, ValueError):
        now = {}
    now = {'sonido': False, 'apagar': False} | {k: bool(v) for k, v in now.items() if k in ('sonido', 'apagar')} | changes
    if changes:
        from nimbo_permisos import _atomic
        FILE.parent.mkdir(parents=True, exist_ok=True)
        _atomic(FILE, now)
    return now


def order(serial, name, tall=0):
    now = options()
    return ['scrcpy', '-s', serial, '--window-title=' + name, '--stay-awake', '--push-target=/sdcard/Download/', *(['--max-size', str(tall)] if tall else []), *([] if now['sonido'] else ['--no-audio']), *(['--turn-screen-off'] if now['apagar'] else [])]


class Telefono(Lateral):
    def __init__(self, screen):
        super().__init__(screen, 'telefono', 'Móvil en ventana', '#1fbf83', 'Tu Android dentro de Ágora: lo manejas con el ratón y le sueltas archivos encima.')
        self.now, self.asked, self.spot, self.code, self.help = None, 0.0, '', '', False
        self.look()
        self.paint()

    def look(self):
        self.asked = time.monotonic()

        def got(now):
            if not sip.isdeleted(self):
                self.now = now if isinstance(now, dict) else {'error': str(now)}
                super(Telefono, self).update_quota(None)

        def ask():
            try:
                return phones()
            except (ValueError, OSError) as error:
                return {'error': str(error)}
        self.hub.submit('telefono-ver', ask, got)

    def update_quota(self, state):
        if time.monotonic() - self.asked > 4:
            self.look()

    def mark(self):
        return self.now, self.help

    def do(self, fn, *args):
        def work():
            try:
                return fn(*args)
            except (ValueError, OSError) as error:
                return str(error)

        def said(text):
            if not sip.isdeleted(self):
                self.toast(text)
                self.look()
        self.hub.submit('telefono-hacer', work, said)

    def bring(self, serial, name):
        tall = max(600, int(self.screen.height() * self.screen.devicePixelRatioF()))
        self.hub.native.launch({'id': 'scrcpy.desktop', 'name': name, 'argv': order(serial, name, tall), 'any_new': True}, self.screen)
        self.screen.close_compa(self.key)

    def send(self, serial):
        paths, _ = QFileDialog.getOpenFileNames(self, 'Qué le mando al móvil', str(Path.home()))
        if paths:
            self.do(push, serial, paths)

    def steps(self):
        spot, code = QLineEdit(self.spot), QLineEdit(self.code)
        spot.setPlaceholderText('Dirección: 192.168.1.40:37215')
        code.setPlaceholderText('Código de seis números')
        spot.setAccessibleName('Dirección que enseña el móvil')
        code.setAccessibleName('Código que enseña el móvil')
        spot.textChanged.connect(lambda t: setattr(self, 'spot', t.strip()))
        code.textChanged.connect(lambda t: setattr(self, 'code', t.strip()))
        self.card('Por cable', 'Conéctalo por USB. En el móvil: Ajustes, Opciones de desarrollador, Depuración USB. Acepta la pregunta que te hará.')
        self.card('Sin cable', 'En Opciones de desarrollador, Depuración inalámbrica, «Vincular con código». Escribe aquí lo que enseñe. Solo hace falta la primera vez.')
        go = QPushButton('Emparejar')
        go.setObjectName('primary')
        go.clicked.connect(lambda _=False: self.do(pair, self.spot, self.code))
        for w in (spot, code, go):
            self.box.addWidget(w)
        self.box.addWidget(label('¿No ves Opciones de desarrollador? Ajustes, Información del teléfono, y toca siete veces en «Número de compilación». Cuando no lo uses, apaga la depuración: quien coja el móvil desbloqueado con ella puesta puede entrar en él.'))

    def paint(self):
        self.empty()
        now = self.now
        if now is None:
            self.box.addWidget(label('Buscando el móvil.'))
        elif now.get('error'):
            self.box.addWidget(label(now['error']))
        else:
            ready = {s: n for s, (state, n) in now['moviles'].items() if state == 'device'}
            for serial, name in ready.items():
                box = self.card(name, 'Listo. Suelta archivos encima de su ventana y van a Descargas; un APK se instala.')
                go = QPushButton('Traerlo')
                go.setObjectName('primary')
                go.clicked.connect(lambda _=False, s=serial, n=name: self.bring(s, n))
                self.foot(box, go, mini('Mandarle archivos', lambda s=serial: self.send(s)))
            for serial, (state, _name) in now['moviles'].items():
                if state != 'device':
                    self.card('Un móvil espera tu permiso' if state == 'unauthorized' else 'El móvil no contesta', alert='Desbloquéalo y acepta «¿Permitir depuración?».' if state == 'unauthorized' else 'Quita y vuelve a poner el cable, o apaga y enciende la depuración inalámbrica.')
            for spot in now['cerca']:
                box = self.card('Hay un móvil en tu red', spot)
                self.foot(box, mini('Conectar', lambda s=spot: self.do(connect, s)))
            if ready:
                for key, text in (('sonido', 'Que suene por el PC'), ('apagar', 'Apagar la pantalla del móvil mientras lo uso aquí')):
                    check = QCheckBox(text)
                    check.setChecked(options()[key])
                    check.toggled.connect(lambda on, k=key: options(**{k: on}))
                    self.box.addWidget(check)
                self.box.addWidget(label('Lo que copies en uno se puede pegar en el otro mientras la ventana esté abierta.'))
            else:
                self.steps()
        self.box.addStretch()


SHEETS = {'telefono': Telefono}
