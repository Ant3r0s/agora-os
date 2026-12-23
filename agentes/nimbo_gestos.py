#!/usr/bin/env python3
"""Gestos con la webcam. La imagen se mira en memoria y se tira: no se guarda ni sale del PC.

Va en su propio entorno con Python 3.12, porque MediaPipe no existe para el Python del sistema.
  Palma quieta → pausa o sigue · Palma a un lado → cambia de escritorio · Pulgar arriba o abajo → volumen · Dedos en V → abre Nimbo
"""
import json
import math
import subprocess
import sys
import time
from pathlib import Path

ENV = Path.home() / '.local/share/nimbo-gestos'
KWIN = ('qdbus6', 'org.kde.kglobalaccel', '/component/kwin', 'org.kde.kglobalaccel.Component.invokeShortcut')
SINK = '@DEFAULT_AUDIO_SINK@'
DO = {'palma': (('playerctl', 'play-pause'), 'media-playback-pause', 'Pausa o sigue'), 'izquierda': ((*KWIN, 'Switch One Desktop to the Left'), 'go-previous', 'Escritorio anterior'),
      'derecha': ((*KWIN, 'Switch One Desktop to the Right'), 'go-next', 'Escritorio siguiente'), 'arriba': (('wpctl', 'set-volume', '-l', '1', SINK, '5%+'), 'audio-volume-high', 'Más volumen'),
      'abajo': (('wpctl', 'set-volume', SINK, '5%-'), 'audio-volume-low', 'Menos volumen'), 'uve': (('qdbus6', 'org.nimbo.Centro', '/Centro', 'org.nimbo.Centro.Open', 'control'), 'nimbo', 'Nimbo')}


def missing():
    if (ENV / 'bin/python').exists() and next(ENV.glob('lib/python3.*/site-packages/mediapipe'), None):
        return ''
    return f'sudo pacman -S --needed uv && uv venv --clear --python 3.12 {ENV} && uv pip install --python {ENV}/bin/python --no-deps mediapipe==0.10.21 && uv pip install --python {ENV}/bin/python "numpy<2" "protobuf<5" opencv-python-headless==4.11.0.86 absl-py flatbuffers attrs matplotlib'


def pose(points):
    """Nombre de la postura a partir de los 21 puntos de la mano (en alturas de imagen; y crece hacia abajo)."""
    far = lambda a, b: math.hypot(points[a][0] - points[b][0], points[a][1] - points[b][1])        # noqa: E731
    size = far(0, 9) or .001
    up = [far(tip, 0) > far(joint, 0) * 1.12 for tip, joint in ((8, 6), (12, 10), (16, 14), (20, 18))]
    thumb = far(4, 17) > far(2, 17) * 1.15
    if all(up) and thumb and points[12][1] < points[0][1] - size * .8:
        return 'palma'
    if up == [True, True, False, False] and far(8, 12) > size * .32 and points[8][1] < points[5][1]:
        return 'uve'
    if not any(up) and far(4, 5) > size * .5:
        lift = (points[2][1] - points[4][1]) / size
        side = abs(points[4][0] - points[2][0]) / size
        if abs(lift) > .3 and side < abs(lift) * .9:
            return 'arriba' if lift > 0 else 'abajo'
    return ''


class Reader:
    """De posturas a órdenes. Pide quietud o un barrido claro, y descansa entre una y otra."""

    def __init__(self):
        self.name, self.since, self.trail, self.rest, self.free = '', 0.0, [], 0.0, True

    def see(self, points, now):
        name = pose(points) if points else ''
        if name != self.name:
            self.name, self.since = name, now
            if name != 'palma':
                self.trail = []
        if not name:
            if points is None or now - self.since > .25:
                self.free = True
            return ''
        if name == 'palma':
            self.trail = [(t, x) for t, x in self.trail if now - t < .65] + [(now, points[9][0])]
            gone = points[9][0] - self.trail[0][1]
            if abs(gone) > .42 and now > self.rest:
                self.trail, self.rest, self.free = [], now + 1.1, False
                return 'derecha' if gone < 0 else 'izquierda'        # la cámara ve al revés: tu derecha es su izquierda
            still = max(x for _, x in self.trail) - min(x for _, x in self.trail) < .05
            if self.free and still and now - self.since > .7 and now > self.rest:
                self.rest, self.free = now + 1.5, False
                return 'palma'
            return ''
        if name in ('arriba', 'abajo'):
            if now - self.since > .5 and now > self.rest:
                self.rest = now + .35                                  # mantenido, sigue subiendo
                return name
            return ''
        if self.free and now - self.since > .7 and now > self.rest:
            self.rest, self.free = now + 2, False
            return name
        return ''


def act(name):
    command, icon, text = DO[name]
    subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.Popen(['qdbus6', 'org.kde.plasmashell', '/org/kde/osdService', 'org.kde.osdService.showText', icon, text], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def locked():
    try:
        out = subprocess.run(['qdbus6', 'org.freedesktop.ScreenSaver', '/ScreenSaver', 'org.freedesktop.ScreenSaver.GetActive'], capture_output=True, text=True, timeout=4)
    except (OSError, subprocess.TimeoutExpired):
        return True                                  # el escritorio no contesta: cámara fuera y a esperar
    return out.stdout.strip() == 'true'


def no_camera():
    """Se apaga del todo. Reintentar sin fin cargaba el modelo entero cada 45 segundos."""
    import nimbo_extras
    nimbo_extras.files._atomic(nimbo_extras.PATH, {**nimbo_extras.read(), 'gestos': False})
    subprocess.run(['notify-send', '-a', 'Nimbo', 'Gestos apagados', 'No encuentro la cámara o la está usando otro programa. Cuando esté lista, vuelve a encenderlos en Extras.'], check=False)
    subprocess.Popen(['systemctl', '--user', 'disable', '--now', 'nimbo-gestos'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    sys.exit(0)


def serve():
    if not list(Path('/dev').glob('video*')):
        no_camera()
    import cv2
    import mediapipe
    sys.path.insert(0, str(Path(__file__).parent))
    import nimbo_permisos
    hands = mediapipe.solutions.hands.Hands(max_num_hands=1, model_complexity=0, min_detection_confidence=.65, min_tracking_confidence=.55)
    reader, camera, check, seen, fails = Reader(), None, 0.0, 0.0, 0
    while True:
        now = time.monotonic()
        if now > check:
            check = now + 3
            nimbo_permisos.require('pantalla', 'Gestos con la webcam')
            if locked():                         # con la sesión bloqueada, la cámara se apaga
                if camera is not None:
                    camera.release()
                    camera = None
                time.sleep(2)
                continue
        if camera is None:
            camera = cv2.VideoCapture(0)
            camera.set(cv2.CAP_PROP_FRAME_WIDTH, 424)
            camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
            camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        good, frame = camera.read()
        if not good:
            fails += 1
            camera.release()
            camera = None
            if fails > 5:
                no_camera()
            time.sleep(2)
            continue
        fails = 0
        found = hands.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)).multi_hand_landmarks
        wide = frame.shape[1] / frame.shape[0]
        points = [(p.x * wide, p.y) for p in found[0].landmark] if found else None
        if points:
            seen = now
        order = reader.see(points, now)
        if order:
            act(order)
        time.sleep(max(.005, (.07 if now - seen < 3 else .22) - (time.monotonic() - now)))      # sin manos, casi parado


if __name__ == '__main__':
    if '--prueba' in sys.argv:
        print(json.dumps(sorted(DO)))
    else:
        serve()
