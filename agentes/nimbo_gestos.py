#!/usr/bin/env python3
"""Gestos con la mano: qué postura es y qué orden da. Pura lógica; la cámara la lee nimbo_ojo.py y lo enseña ojo.py.

  Palma quieta → pausa o sigue · Palma que se cierra → silencio · Palma a un lado → cambia de escritorio · Pulgar → volumen
  Índice a un lado → otra canción · Dedos en V → abre Ágora · Cuernos → fiesta · Círculo con pulgar e índice → retrato · Corazón con las dos manos
  Pellizco que se mueve → lleva la ventana que hay bajo el ratón
"""
import math
import os
import subprocess
from pathlib import Path

ENV = Path.home() / '.local/share/nimbo-gestos'
HOLD = {'palma': .7, 'puno': .3, 'arriba': .5, 'abajo': .5, 'uve': .7, 'cuernos': .6, 'circulo': 1.2, 'siguiente': .6, 'anterior': .6, 'corazon': .5}


def missing():
    if (ENV / 'bin/python').exists() and next(ENV.glob('lib/python3.*/site-packages/mediapipe'), None):
        return ''
    return f'sudo pacman -S --needed uv && uv venv --clear --python 3.12 {ENV} && uv pip install --python {ENV}/bin/python --no-deps mediapipe==0.10.21 && uv pip install --python {ENV}/bin/python "numpy<2" "protobuf<5" opencv-python-headless==4.11.0.86 absl-py flatbuffers attrs matplotlib'


def missing_mouse():
    """Lo que falta para mover el ratón con la mano. En Wayland hace falta ydotool, su demonio y permiso de /dev/uinput."""
    import shutil
    sock = Path(os.environ.get('XDG_RUNTIME_DIR', '/tmp')) / '.ydotool_socket'
    if shutil.which('ydotool') and Path('/dev/uinput').exists() and sock.exists():
        return ''
    return ('sudo pacman -S --needed ydotool\n'
            "echo 'KERNEL==\"uinput\", GROUP=\"input\", MODE=\"0660\", OPTIONS+=\"static_node=uinput\"' | sudo tee /etc/udev/rules.d/80-uinput.rules\n"
            'sudo udevadm control --reload-rules && sudo udevadm trigger\n'
            'sudo usermod -aG input $USER\n'
            'mkdir -p ~/.config/systemd/user\n'
            "printf '[Unit]\\nDescription=ydotoold\\n\\n[Service]\\nExecStart=/usr/bin/ydotoold --socket-path=%%t/.ydotool_socket\\nRestart=always\\n\\n[Install]\\nWantedBy=default.target\\n' > ~/.config/systemd/user/ydotoold.service\n"
            'systemctl --user daemon-reload && systemctl --user enable --now ydotoold\n'
            '# Cierra sesion y vuelve a entrar para que tome el grupo input, y reinicia ydotoold.')


def _far(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def span(points):
    """Lo grande que se ve la mano: de la muñeca al nudillo del medio, en alturas de imagen."""
    return _far(points[0], points[9]) or .001


def pose(points):
    """Nombre de la postura a partir de los 21 puntos de la mano (en alturas de imagen; y crece hacia abajo)."""
    far = lambda a, b: _far(points[a], points[b])        # noqa: E731
    size = span(points)
    up = [far(tip, 0) > far(joint, 0) * 1.12 for tip, joint in ((8, 6), (12, 10), (16, 14), (20, 18))]
    thumb = far(4, 17) > far(2, 17) * 1.15
    if all(up[1:]) and far(4, 8) < size * .33 and points[12][1] < points[0][1] - size * .8:
        return 'circulo'
    if all(up) and thumb and points[12][1] < points[0][1] - size * .8:
        return 'palma'
    if up == [True, True, False, False] and far(8, 12) > size * .32 and points[8][1] < points[5][1]:
        return 'uve'
    if up == [True, False, False, True] and points[8][1] < points[5][1] and points[20][1] < points[17][1]:
        return 'cuernos'
    if up == [True, False, False, False]:
        side, lift = points[8][0] - points[5][0], points[8][1] - points[5][1]
        if abs(side) > abs(lift) * 1.6 and abs(side) > size * .45:
            return 'siguiente' if side < 0 else 'anterior'          # la cámara ve al revés: tu derecha es su izquierda
        return ''
    if not any(up):
        if far(4, 5) > size * .5:
            lift = (points[2][1] - points[4][1]) / size
            side = abs(points[4][0] - points[2][0]) / size
            if abs(lift) > .3 and side < abs(lift) * .9:
                return 'arriba' if lift > 0 else 'abajo'
        elif points[9][1] < points[0][1] and all(far(tip, 0) < far(knuckle, 0) * 1.05 for tip, knuckle in ((8, 5), (12, 9), (16, 13), (20, 17))):
            return 'puno'
    return ''


def heart(one, two):
    """Las dos manos hacen un corazón: índices juntos arriba, pulgares juntos abajo y las muñecas separadas."""
    size = (span(one) + span(two)) / 2
    return (_far(one[8], two[8]) < size * .6 and _far(one[4], two[4]) < size * .6 and _far(one[0], two[0]) > size * .8
            and one[8][1] + two[8][1] < one[4][1] + two[4][1] - size * .4)


class Reader:
    """De posturas a órdenes. Pide quietud o un barrido claro, y descansa entre una y otra."""

    def __init__(self):
        self.name, self.since, self.trail, self.rest, self.free, self.open_at, self.full = '', 0.0, [], 0.0, True, -9.0, 0.0

    def hush(self, now, rest=1.0):
        """Se está llevando algo: ni la mano que pasa ni la palma que suelta son órdenes."""
        self.name, self.since, self.trail, self.free, self.full, self.rest = '', now, [], False, 0.0, max(self.rest, now + rest)

    def see(self, points, now, name=None, sure=1.0):
        """sure: menos de 1 si dos cámaras ven lo mismo, y entonces basta con sostenerlo menos."""
        self.full = 0.0
        if name is None:
            name = pose(points) if points else ''
        if name != self.name:
            self.name, self.since = name, now
            if name != 'palma':
                self.trail = []
        if not name:
            if points is None or now - self.since > .25:
                self.free = True
            return ''
        held, need = now - self.since, HOLD.get(name, .7) * sure
        if name == 'palma':
            self.open_at = now
            self.trail = [(t, x) for t, x in self.trail if now - t < .65] + [(now, points[9][0])]
            gone = points[9][0] - self.trail[0][1]
            if abs(gone) > .42 and now > self.rest:
                self.trail, self.rest, self.free = [], now + 1.1, False
                return 'derecha' if gone < 0 else 'izquierda'        # la cámara ve al revés: tu derecha es su izquierda
            still = max(x for _, x in self.trail) - min(x for _, x in self.trail) < .05
            if not (self.free and still and now > self.rest):
                return ''
        elif name == 'puno':                                         # solo vale cerrar una mano que estaba abierta
            if not self.free or self.since - self.open_at > .5 or now < self.rest:
                return ''
        elif name in ('arriba', 'abajo'):
            self.full = min(1.0, held / need)
            if held > need and now > self.rest:
                self.rest = now + .35                                  # mantenido, sigue subiendo
                return name
            return ''
        elif not self.free or now < self.rest:
            return ''
        self.full = min(1.0, held / need)
        if held > need:
            self.rest, self.free = now + (1.5 if name in ('palma', 'puno') else 2), False
            return name
        return ''


class Pinch:
    """Pellizcar y llevar. Quieto y con los otros dedos abiertos sigue siendo el círculo del retrato: agarra cuando se mueve."""
    GRAB, LOOSE, MOVE, LOST = .15, .16, .13, .7

    def __init__(self):
        self.on, self.moved, self.n, self.x, self.y = False, False, 0, 0.0, 0.0
        self.since = self.off = self.last = None
        self.seen = 0.0

    def rebase(self):
        """Manda otra cámara: se sigue desde donde se iba, sin saltos."""
        self.last = None

    def see(self, points, now):
        if points is None:
            self.since = None
            if self.on and now - self.seen > self.LOST:          # la mano se ha salido: se suelta donde iba
                self.on = False
            return self.on
        self.seen = now
        size = span(points)
        gap = _far(points[4], points[8]) / size
        if not self.on:
            # en un puño también se tocan, pero ahí la punta del índice está recogida contra la palma
            if gap < .34 and _far(points[8], points[0]) > size * 1.05:
                self.since = now if self.since is None else self.since
                if now - self.since >= self.GRAB:
                    self.on, self.moved, self.x, self.y, self.off, self.last = True, False, 0.0, 0.0, None, None
                    self.n += 1
            else:
                self.since = None
        elif gap > .62:
            self.off = now if self.off is None else self.off
            if now - self.off >= self.LOOSE:
                self.on, self.since = False, None
            return self.on                                       # al abrir los dedos la mano baila: eso no cuenta como mover
        else:
            self.off = None
        if self.on:
            palm = [sum(points[k][a] for k in (0, 5, 17)) / 3 for a in (0, 1)]
            if self.last is None:
                self.last = palm
            soft = [b + (a - b) * .55 for a, b in zip(palm, self.last)]
            self.x, self.y, self.last = self.x - (soft[0] - self.last[0]), self.y + soft[1] - self.last[1], soft       # espejo: tu derecha es su izquierda
            self.moved = self.moved or math.hypot(self.x, self.y) > self.MOVE
        return self.on


_YD_ENV = {**os.environ, 'YDOTOOL_SOCKET': os.environ.get('XDG_RUNTIME_DIR', '/tmp') + '/.ydotool_socket'}


def _yd(*args):
    try:
        subprocess.Popen(['ydotool', *args], env=_YD_ENV, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


class Mouse:
    """Mueve el ratón con la mano: el índice lo arrastra (tipo trackpad en el aire); pellizco pulgar+índice = clic y, si lo mantienes, arrastrar; puño o mano recogida = quieto."""
    GAIN = 2700                                        # píxeles de cursor por unidad de movimiento del dedo

    def __init__(self):
        self.last, self.down = None, False

    def move(self, points, now):
        if not points:
            if self.down:
                _yd('click', '0x80')
                self.down = False
            self.last = None
            return
        far = lambda a, b: math.hypot(points[a][0] - points[b][0], points[a][1] - points[b][1])      # noqa: E731
        size = far(0, 9) or .001
        index_up = far(8, 0) > far(6, 0) * 1.12
        pinch = far(4, 8) < size * .55
        if pinch and not self.down:                    # empieza el pellizco: botón abajo (clic o arrastre)
            _yd('click', '0x40')
            self.down, self.last = True, None
        elif not pinch and self.down:                  # suelta: botón arriba
            _yd('click', '0x80')
            self.down, self.last = False, None
        track = points[9] if self.down else points[8]  # arrastrando sigo la palma; apuntando, la punta del índice
        if not (self.down or index_up):                # mano recogida o puño: no muevo
            self.last = None
            return
        if self.last is not None:
            dx = -(track[0] - self.last[0]) * self.GAIN    # la cámara es un espejo: invierto la x
            dy = (track[1] - self.last[1]) * self.GAIN
            if abs(dx) > 1.2 or abs(dy) > 1.2:          # zona muerta contra el temblor
                _yd('mousemove', '-x', str(int(dx)), '-y', str(int(dy)))
        self.last = track
