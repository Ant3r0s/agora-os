"""Acta de reuniones: graba tu micrófono y el sonido del PC por separado, y al acabar lo pasa a texto en este equipo.

El audio se borra al terminar la transcripción. Solo empieza si lo pulsas tú.
"""
import array
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import wave
from pathlib import Path

import nimbo_permisos as policy

HOME = Path.home()
ROOT = HOME / 'Documents/Taller/Reuniones'
R = Path(os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}'))
NOW = R / 'nimbo-acta.json'
RATE, LONGEST = 16000, 3 * 3600
SOURCES = {'yo': '@DEFAULT_SOURCE@', 'ellos': '@DEFAULT_MONITOR@'}
NAMES = {'yo': 'Tú', 'ellos': 'Los demás'}


def _state():
    try:
        return json.loads(NOW.read_text())
    except (OSError, ValueError):
        return {}


def _units(command):
    return subprocess.run(['systemctl', '--user', command, *(f'nimbo-acta-{k}' for k in SOURCES)], capture_output=True, text=True, timeout=10)


def recording():
    row = _state()
    if row.get('fase') == 'grabando' and 'active' not in _units('is-active').stdout.split():
        row = {**row, 'fase': 'parada'}
    return row


def model():
    return next((p for f in ('.local/share/neon-jarvis/models', '.local/share/taller/models') for n in ('ggml-small.bin', 'ggml-base.bin') if (p := HOME / f / n).is_file()), None)


def start(title=''):
    policy.require('microfono', 'Acta de reunión')
    if recording().get('fase') in ('grabando', 'pasando'):
        raise ValueError('Ya hay una reunión en marcha')
    if not model() or not (HOME / '.local/bin/whisper-cli').exists():
        raise RuntimeError('No encuentro el modelo de voz de Nimbo en este PC')
    folder = ROOT / time.strftime('%Y-%m-%d %H.%M')
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    for who, source in SOURCES.items():
        done = subprocess.run(['systemd-run', '--user', '--collect', '--quiet', f'--unit=nimbo-acta-{who}', f'--property=RuntimeMaxSec={LONGEST}', '--property=UMask=0077', 'parec', '--raw', '-d', source, '--format=s16le',
                               f'--rate={RATE}', '--channels=1', '--client-name=Nimbo acta', str(folder / f'{who}.pcm')], capture_output=True, text=True, timeout=10)
        if done.returncode:
            _units('stop')
            raise RuntimeError('No pude grabar: ' + done.stderr.strip()[:160])
    policy._atomic(NOW, {'fase': 'grabando', 'carpeta': str(folder), 'titulo': ' '.join(title.split())[:90] or 'Reunión', 'at': time.time()})


def stop():
    row = recording()
    if row.get('fase') not in ('grabando', 'parada'):
        raise ValueError('No hay ninguna reunión grabándose')
    _units('stop')
    policy._atomic(NOW, {**row, 'fase': 'pasando', 'fin': time.time(), 'va': 0})
    subprocess.run(['systemd-run', '--user', '--collect', '--quiet', '--unit=nimbo-acta-texto', '--property=Nice=12', '--property=CPUWeight=30', sys.executable, str(Path(__file__).resolve()), row['carpeta']],
                   capture_output=True, timeout=10, check=True)


def discard():
    row = recording()
    _units('stop')
    if row.get('carpeta') and Path(row['carpeta']).parent == ROOT:
        shutil.rmtree(row['carpeta'], ignore_errors=True)
    NOW.unlink(missing_ok=True)


# ----- texto -----
def loud(samples, start, end):
    piece = samples[int(start * RATE):int(end * RATE):7]
    return (sum(v * v for v in piece) / len(piece)) ** .5 if len(piece) else 0


LINE = re.compile(r'\[(\d+):(\d+):(\d+)[.,](\d+) --> (\d+):(\d+):(\d+)[.,](\d+)\]\s*(.*)')


def parse(raw, samples, floor=90):
    """Líneas de whisper, sin las que inventa en los silencios."""
    rows, last = [], ''
    for line in raw.splitlines():
        m = LINE.match(line.strip())
        if not m:
            continue
        g = [int(x) for x in m.groups()[:8]]
        a, b = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000, g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
        text = ' '.join(re.sub(r'\[[^\]]*\]|\([^)]*\)|\*[^*]*\*', ' ', m[9]).split())
        if text and text != last and loud(samples, a, b) > floor:
            rows.append((a, b, text))
        last = text or last
    return rows


def merge(mine, others):
    """Une las dos voces por hora. Si los altavoces se cuelan en tu micrófono, esa copia se quita."""
    kept = [m for m in mine if not any(o[0] - 2.5 < m[1] and m[0] < o[1] + 2.5 and difflib.SequenceMatcher(None, m[2].casefold(), o[2].casefold()).ratio() > .58 for o in others)]
    out = []
    for a, _, text, who in sorted([(*r, 'yo') for r in kept] + [(*r, 'ellos') for r in others]):
        if out and out[-1][1] == who and a - out[-1][3] < 12 and len(out[-1][2]) < 600:
            out[-1][2] += ' ' + text
            out[-1][3] = a
        else:
            out.append([a, who, text, a])
    return [(a, who, text) for a, who, text, _ in out]


def write(folder, title, rows, seconds):
    clock = lambda s: f'{int(s) // 3600}:{int(s) // 60 % 60:02}:{int(s) % 60:02}' if s >= 3600 else f'{int(s) // 60:02}:{int(s) % 60:02}'          # noqa: E731
    body = '\n\n'.join(f'**{NAMES[who]}** · {clock(a)}\n{text}' for a, who, text in rows) or 'No se oyó ninguna voz.'
    path = Path(folder) / 'transcripcion.md'
    path.write_text(f'# {title}\n\n{time.strftime("%d/%m/%Y")} · {round(seconds / 60)} min · transcrito en este PC. Puede tener errores.\n\n{body}\n')
    return path


def process(folder):
    folder, row, found, longest = Path(folder), _state(), {}, 0
    for n, who in enumerate(SOURCES):
        pcm = folder / f'{who}.pcm'
        samples = array.array('h')
        if pcm.exists():
            data = pcm.read_bytes()
            samples.frombytes(data[:len(data) // 2 * 2])
        found[who], longest = [], max(longest, len(samples) / RATE)
        if len(samples) > RATE:
            wav = folder / f'{who}.wav'
            with wave.open(str(wav), 'wb') as out:
                out.setparams((1, 2, RATE, 0, 'NONE', ''))
                out.writeframes(samples.tobytes())
            done = subprocess.run([str(HOME / '.local/bin/whisper-cli'), '-m', str(model()), '-f', str(wav), '-l', 'es', '-t', '4', '-np'], capture_output=True, text=True, errors='replace')
            if done.returncode:
                raise RuntimeError('Whisper no pudo con el audio')
            found[who] = parse(done.stdout, samples)
        policy._atomic(NOW, {**row, 'va': n + 1})
    path = write(folder, row.get('titulo', 'Reunión'), merge(found['yo'], found['ellos']), longest)
    for who in SOURCES:
        for ext in ('pcm', 'wav'):
            (folder / f'{who}.{ext}').unlink(missing_ok=True)
    policy._atomic(NOW, {**row, 'fase': 'lista', 'texto': str(path)})
    subprocess.run(['notify-send', '-a', 'Nimbo', 'Acta lista', row.get('titulo', 'Reunión') + '. Ábrela en Taller.'], check=False)


def listing():
    rows = []
    for path in sorted(ROOT.glob('*/transcripcion.md'), reverse=True)[:40]:
        try:
            text = path.read_text()
        except OSError:
            continue
        rows.append({'texto': str(path), 'titulo': text.split('\n', 1)[0].lstrip('# '), 'cuando': path.parent.name, 'palabras': len(text.split())})
    return rows


if __name__ == '__main__':
    try:
        process(sys.argv[1])
    except Exception as problem:
        policy._atomic(NOW, {**_state(), 'fase': 'fallo', 'error': str(problem)[:200]})
        raise
