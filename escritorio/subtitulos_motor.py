"""Subtítulos de lo que suena, hechos en este PC. Aquí no hay pantalla.

Oye la salida de sonido, no el micrófono. Cada trozo se escribe un momento en memoria (nunca en el disco), se transcribe y se borra. Nada sale del equipo.
"""
import array
import contextlib
import math
import os
import re
import subprocess
import tempfile
import time
import wave
from pathlib import Path

HOME = Path.home()
WHISPER, MODELS = HOME / '.local/bin/whisper-cli', HOME / '.local/share/neon-jarvis/models'
GOOD, QUICK = MODELS / 'ggml-small.bin', MODELS / 'ggml-tiny.bin'
CHOICE = HOME / '.config/nimbo/subtitulos.json'
RATE, SLICE = 16000, 320                                 # 20 ms por loncha
LEAST, MOST = 2.2, 5.5                                   # segundos de un trozo
QUIET = 110                                              # por debajo de esto no hay nada que escuchar
NAMES = {'es': 'español', 'en': 'inglés', 'fr': 'francés', 'it': 'italiano', 'pt': 'portugués', 'de': 'alemán', 'ca': 'catalán', 'gl': 'gallego', 'eu': 'euskera', 'ja': 'japonés', 'ko': 'coreano', 'zh': 'chino', 'ru': 'ruso', 'ar': 'árabe'}
MADE_UP = re.compile(r'amara\.org|subt[ií]tulos (realizados|por|creados)|subtitles by|thanks? (you )?for watching|gracias por ver|suscr[ií]bete|www\.|♪', re.I)      # lo que se inventa cuando solo hay música


def ready():
    return WHISPER.exists() and (GOOD.exists() or QUICK.exists())


def loud(block):
    """El volumen medio de un trozo de 16 bits."""
    return math.sqrt(sum(v * v for v in block[::4]) / max(1, len(block) // 4)) if len(block) else 0


def levels(sound):
    return [loud(sound[k:k + SLICE]) for k in range(0, len(sound) - SLICE + 1, SLICE)]


def cut(sound):
    """Por dónde partir lo oído: en una pausa si la hay, para no romper palabras. None si aún es pronto."""
    long = len(sound) / RATE
    if long < LEAST:
        return None
    rows = levels(sound)
    each, high = SLICE / RATE, max(rows, default=0)
    calm = max(QUIET, high * .12)
    tail = int(.36 / each)
    if long >= LEAST and all(v < calm for v in rows[-tail:]):       # acaba de callarse
        return len(sound)
    if long < MOST:
        return None
    first, win = int((long - 2.2) / each), int(.12 / each)          # si no se calla, el hueco más flojo del final
    best = min(range(first, len(rows) - win), key=lambda k: sum(rows[k:k + win]))
    return (best + win // 2) * SLICE


def anything(sound):
    """¿Hay algo que transcribir?"""
    rows = levels(sound)
    return sum(v > QUIET for v in rows) * SLICE / RATE > .35


def tidy(text, before=''):
    """Limpia lo transcrito. '' si es ruido, invento o repetición."""
    text = re.sub(r'\[[^\]]*\]|\([^)]*\)|\*[^*]*\*', ' ', text)
    text = ' '.join(text.split()).strip(' -–')
    if len(re.sub(r'\W', '', text)) < 2 or MADE_UP.search(text):
        return ''
    words = text.lower().split()
    for n in range(4, len(words) // 2 + 1):                        # la misma frase dos veces: con una basta
        if words[:n] == words[n:2 * n]:
            text, words = ' '.join(text.split()[:n]), words[:n]
            break
    if len(words) > 3 and len(set(words)) <= len(words) / 3:        # se ha quedado en bucle
        return ''
    return '' if text.lower() == before.lower() else text


def free():
    """Memoria disponible, en MB."""
    with contextlib.suppress(OSError, ValueError, StopIteration):
        return int(next(r for r in Path('/proc/meminfo').read_text().splitlines() if r.startswith('MemAvailable')).split()[1]) // 1024
    return 0


@contextlib.contextmanager
def as_wav(sound):
    """El trozo como archivo, solo en memoria y solo mientras se usa."""
    fd, path = tempfile.mkstemp('.wav', 'nimbo-sub-', os.environ.get('XDG_RUNTIME_DIR') or '/dev/shm')
    try:
        with os.fdopen(fd, 'wb') as f, wave.open(f, 'wb') as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(sound.tobytes())
        yield path
    finally:
        Path(path).unlink(missing_ok=True)


def run(model, path, *more, long=5.0):
    context = min(1500, max(512, math.ceil(long * 50 / 64) * 64 + 64))      # con menos se atasca repitiendo
    return subprocess.run(['nice', '-n', '6', str(WHISPER), '-m', str(model), '-f', path, '-t', '4', '-ac', str(context), *more], capture_output=True, text=True, timeout=25)


def language(path, long):
    """El idioma, si está claro. Un vistazo del modelo pequeño: un par de décimas."""
    out = run(QUICK if QUICK.exists() else GOOD, path, '-dl', '-l', 'auto', long=long)
    found = re.search(r'auto-detected language: (\w+) \(p = ([\d.]+)', out.stderr + out.stdout)
    return found[1] if found and float(found[2]) > .55 else ''


class Oreja:
    """Recuerda el idioma y qué modelo aguanta este equipo ahora mismo."""

    def __init__(self):
        self.lang, self.asked, self.late, self.last = '', -99.0, 0, ''
        self.model = GOOD if GOOD.exists() and free() > 1500 else QUICK if QUICK.exists() else GOOD

    def write(self, sound):
        """Lo que se dice en ese trozo."""
        if not anything(sound):
            return ''
        long, start = len(sound) / RATE, time.monotonic()
        with as_wav(sound) as path:
            if not self.lang or start - self.asked > 40:
                self.lang, self.asked = language(path, long) or self.lang, start
            out = run(self.model, path, '-l', self.lang or 'es', '-nt', '-np', '-bs', '1', '-nf', '-sns', '-mc', '0', long=long)
        took = time.monotonic() - start
        self.late = self.late + 1 if took > long * .9 else 0
        if self.late > 1 and self.model == GOOD and QUICK.exists():      # no llega: mejor menos fino que tarde
            self.model, self.late = QUICK, 0
        text = tidy(out.stdout, self.last)
        self.last = text or self.last
        return text


def can_translate():
    import traductor
    return traductor.ready()


def translating(change=None):
    """¿Pasar el inglés al español? Con un valor, lo cambia para la próxima vez que se pongan."""
    import json
    if change is not None:
        CHOICE.parent.mkdir(parents=True, exist_ok=True)
        CHOICE.write_text(json.dumps({'traducir': bool(change)}))
        return bool(change)
    try:
        return json.loads(CHOICE.read_text()).get('traducir') is not False
    except (OSError, ValueError, AttributeError):
        return True


class Pasa:
    """Pasa al español lo que se oye en inglés, si el traductor de este PC está puesto."""

    def __init__(self):
        import traductor
        self.engine = traductor if translating() and traductor.ready() else None

    def __call__(self, text, lang):
        if not self.engine or lang != 'en':
            return text
        try:
            return self.engine.many([text], 'es', 6)[0] or text
        except (OSError, ValueError, RuntimeError, TimeoutError):      # sin traducir, pero que no se pare
            return text


def listen(alive):
    """Va dando trozos de lo que suena mientras alive(). Si cambias de altavoz, lo sigue."""
    while alive():
        sink = subprocess.run(['pactl', 'get-default-sink'], capture_output=True, text=True, timeout=5).stdout.strip()
        if not sink:
            time.sleep(2)
            continue
        ear = subprocess.Popen(['parec', '-d', sink + '.monitor', '--format=s16le', f'--rate={RATE}', '--channels=1', '--latency-msec=100', '--client-name=Subtítulos de Ágora'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        sound, looked = array.array('h'), time.monotonic()
        try:
            while alive() and (raw := ear.stdout.read(RATE // 5 * 2)):
                sound.frombytes(raw[:len(raw) // 2 * 2])
                at = cut(sound)
                if at:
                    yield sound[:at]
                    sound = sound[at:]
                if time.monotonic() - looked > 6:
                    looked = time.monotonic()
                    now = subprocess.run(['pactl', 'get-default-sink'], capture_output=True, text=True, timeout=5).stdout.strip()
                    if now and now != sink:
                        break
        finally:
            ear.terminate()
            ear.wait(3)
        time.sleep(.3)
