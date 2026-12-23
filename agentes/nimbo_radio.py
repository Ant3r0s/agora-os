"""Radio Nimbo: un locutor con la voz local presenta canciones, da el tiempo y comenta. Frases de plantilla: no gasta tokens."""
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
SONG = ('Y ahora, {quien}, con {que}. Esto es Radio Nimbo.', 'Suena {que}, de {quien}. Suban el volumen, pero con cabeza.', 'Seguimos en Radio Nimbo con {quien} y {que}.', 'Me piden {que}. Bueno, nadie me lo ha pedido, pero aquí está {quien}.', '{quien} en la casa. El tema: {que}.')
VIDEO = ('Atención, que empieza {que}.', 'En pantalla, {que}. Yo miro de reojo.', 'Cambiamos de tema: {que}.')
QUIPS = ('Recuerden: guardar a menudo es querer mucho.', 'El vecino de la ventana de arriba dice que bajen la voz. Es un robot, ni caso.', 'Llevamos la mañana sin errores. Voy a tocar madera.', 'Si lleva dos horas sentado, estire las piernas. Yo no puedo, no tengo.', 'Pregunta del oyente: cuántas pestañas son demasiadas. Respuesta: esas.')
GAP = 240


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


def quieter(factor=.35):
    """Baja lo que suena mientras habla. Devuelve cómo dejarlo igual."""
    try:
        rows = json.loads(subprocess.run(['pactl', '-f', 'json', 'list', 'sink-inputs'], capture_output=True, text=True, timeout=4, env={**os.environ, 'LC_ALL': 'C'}).stdout or '[]')
    except (OSError, ValueError, subprocess.SubprocessError):
        rows = []
    old = []
    for r in rows:
        levels = [v['value'] for v in (r.get('volume') or {}).values()]
        if levels and not r.get('corked'):
            old.append((str(r['index']), str(max(levels))))
            subprocess.run(['pactl', 'set-sink-input-volume', str(r['index']), str(round(max(levels) * factor))], timeout=4, check=False)

    def restore():
        for index, level in old:
            subprocess.run(['pactl', 'set-sink-input-volume', index, level], timeout=4, check=False, stderr=subprocess.DEVNULL)
    return restore


def speak(text):
    from assistant import ASSETS, PIPER, VOICES
    _, filename, speaker, speed = VOICES['cobre']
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
