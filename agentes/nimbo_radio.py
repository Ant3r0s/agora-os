"""Radio Ágora: un locutor con la voz local presenta canciones, da el tiempo y comenta. Frases de plantilla: no gasta tokens."""
import json
import os
import random
import re
import subprocess
import tempfile
import threading
import time
from pathlib import Path

R = Path(os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}'))
SONG = ('Y ahora, {quien}, con {que}. Esto es Radio Ágora.', 'Suena {que}, de {quien}. Suban el volumen, pero con cabeza.', 'Seguimos en Radio Ágora con {quien} y {que}.', 'Me piden {que}. Bueno, nadie me lo ha pedido, pero aquí está {quien}.', '{quien} en la casa. El tema: {que}.')
VIDEO = ('Atención, que empieza {que}.', 'En pantalla, {que}. Yo miro de reojo.', 'Cambiamos de tema: {que}.')
QUIPS = ('Recuerden: guardar a menudo es querer mucho.', 'El vecino de la ventana de arriba dice que bajen la voz. Es un robot, ni caso.', 'Llevamos la mañana sin errores. Voy a tocar madera.', 'Si lleva dos horas sentado, estire las piernas. Yo no puedo, no tengo.', 'Pregunta del oyente: cuántas pestañas son demasiadas. Respuesta: esas.')
GAP = 240
LOW = R / 'nimbo-volumen.json'


def clean(text, most=70):
    """Un título de YouTube dicho por una persona: sin paréntesis, etiquetas ni emojis."""
    text = re.sub(r'\([^)]*\)|\[[^\]]*\]|#\S+|https?://\S+', ' ', text)
    text = re.sub(r'\b(official|video ?clip|videoclip|oficial|lyrics?|letra|audio|hd|4k|full album|en vivo|live)\b', ' ', text, flags=re.I)
    text = re.sub(r"[^\w\s,.'’¿?¡!&:-]", ' ', text)
    text = ' '.join(text.split()).strip(' -:,.')
    return text if len(text) <= most else text[:most].rsplit(' ', 1)[0]


def script(title, weather=None, tasks=0, now=None, rng=random):
    """Lo que dirá el locutor. Una frase, y a veces una coletilla."""
    parts = [clean(p) for p in re.split(r'\s+[·–—-]\s+', title, maxsplit=1)]
    parts = [p for p in parts if p]
    if not parts:
        return ''
    text = rng.choice(SONG).format(quien=parts[0], que=parts[1]) if len(parts) == 2 else rng.choice(VIDEO).format(que=parts[0])
    now, roll = now or time.localtime(), rng.random()
    if roll < .3 and weather:
        text += f" Son las {now.tm_hour} y {now.tm_min}, con {round(weather['temp'])} grados en la calle."
    elif roll < .5:
        text += ' ' + rng.choice(QUIPS)
    elif roll < .62 and tasks:
        text += f" En la ciudad hay {tasks} {'trabajo' if tasks == 1 else 'trabajos'} en marcha."
    return text


def streams():
    """Lo que suena ahora: [(número, quién es, volumen)]."""
    try:
        rows = json.loads(subprocess.run(['pactl', '-f', 'json', 'list', 'sink-inputs'], capture_output=True, text=True, timeout=4, env={**os.environ, 'LC_ALL': 'C.UTF-8'}).stdout or '[]')
    except (OSError, ValueError, subprocess.SubprocessError):
        return []
    out = []
    for r in rows:
        info, levels = r.get('properties') or {}, [v['value'] for v in (r.get('volume') or {}).values()]
        if levels:
            out.append((str(r['index']), f"{info.get('application.name', '')}|{info.get('application.process.id', '')}", max(levels)))
    return out


def _set(index, level):
    subprocess.run(['pactl', 'set-sink-input-volume', index, str(level)], timeout=4, check=False, stderr=subprocess.DEVNULL)


def quieter(factor=.6):
    """Baja lo que suena mientras habla. Lo de antes se apunta en un fichero: si algo falla, se recupera igual."""
    repair()                                               # nunca partir de un volumen ya bajado
    row = {}
    for index, who, level in streams():
        row.setdefault(who, [level, round(level * factor)])
        _set(index, round(level * factor))
    LOW.write_text(json.dumps(row))
    return repair


def repair():
    """Devuelve el volumen a cada programa, aunque haya abierto otro canal de sonido. Si lo has cambiado tú, se respeta."""
    try:
        row = json.loads(LOW.read_text())
    except (OSError, ValueError):
        return False
    for index, who, level in streams():
        before = row.get(who)
        if before and abs(level - before[1]) <= max(700, before[1] * .02):
            _set(index, before[0])
    LOW.unlink(missing_ok=True)
    return True


VOICE = threading.Lock()


def speak(text):
    """Una voz cada vez: la prueba y la radio no se pisan."""
    if not VOICE.acquire(blocking=False):
        return
    try:
        _speak(text)
    finally:
        VOICE.release()


def timbre():
    from PyQt6.QtCore import QSettings
    return QSettings('Taller', 'Voz').value('timbre', 'cobre')


def _natural(text, voice):
    """Con la voz natural: prepara la frase siguiente mientras suena la anterior. False si no ha podido ni empezar."""
    import re
    from concurrent.futures import ThreadPoolExecutor

    from voz_natural import hablante
    parts = ['']
    for one in re.findall(r'[^.!?\n]+[.!?\n]*', text):
        if len(parts[-1]) + len(one) > (120 if len(parts) == 1 else 320) and parts[-1]:
            parts.append('')
        parts[-1] += one
    parts = [p for p in parts if re.search(r'\w', p)]
    with tempfile.TemporaryDirectory(prefix='nimbo-radio-', dir=R) as folder, ThreadPoolExecutor(1) as pool:
        jobs = [(Path(folder) / f'{k}.wav', pool.submit(hablante.write, p, Path(folder) / f'{k}.wav', voice)) for k, p in enumerate(parts)]
        restore = None
        try:
            for wav, job in jobs:
                if not job.result():
                    return restore is not None
                restore = restore or quieter()
                subprocess.run(['pw-play', str(wav)], timeout=60, check=False)
                wav.unlink(missing_ok=True)
        finally:
            pool.shutdown(wait=False, cancel_futures=True)
            if restore:
                restore()
    return True


def _speak(text):
    from assistant import ASSETS, PIPER, VOICES, voice_ready
    voice = timbre()
    if voice in ('lola', 'rafael') and voice_ready(voice) and _natural(text, voice):
        return
    _, filename, speaker, speed = VOICES[voice if voice in ('cobre', 'arcilla', 'original') else 'cobre']
    with tempfile.TemporaryDirectory(prefix='nimbo-radio-', dir=R) as folder:
        wav = Path(folder) / 'voz.wav'
        subprocess.run([str(PIPER), '-m', str(ASSETS / 'voices' / filename), '-s', speaker, '--length-scale', speed, '-f', str(wav)], input=text.encode(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=40, check=True)
        restore = quieter()
        try:
            subprocess.run(['pw-play', str(wav)], timeout=40, check=False)
        finally:
            restore()


class Radio:
    """Oye los cambios de canción y decide si habla. Nunca dos veces seguidas ni con el micrófono en uso."""

    def __init__(self, say=speak, rng=random):
        self.say, self.rng, self.last, self.at, self.since, self.busy, self.heard = say, rng, '', -9e9, 0.0, False, []

    def hear(self, media, weather=None, tasks=0, now=None):
        now, title = time.monotonic() if now is None else now, (media or {}).get('title', '')
        if (media or {}).get('status') != 'Playing' or not title:
            return ''
        if title != self.last:
            self.last, self.since = title, now
            return ''
        if self.busy or now - self.since < 4 or now - self.since > 60 or now - self.at < GAP or title in self.heard or (R / 'nimbo-audio-activo').exists() or (R / 'nimbo-acta.json').exists() and '"grabando"' in (R / 'nimbo-acta.json').read_text():
            return ''
        text = script(title, weather, tasks, rng=self.rng)
        self.heard = (self.heard + [title])[-30:]
        if not text:
            return ''
        self.at, self.busy = now, True

        def work():
            try:
                self.say(text)
            except Exception as error:
                print('radio:', type(error).__name__, str(error)[:120], flush=True)
            self.busy = False
        threading.Thread(target=work, daemon=True).start()
        return text
