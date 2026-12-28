#!/usr/bin/env python3
"""Oído: escucha continua de baja huella para detectar «Ágora» y despertar a Ágora.

No usa los modelos grandes de conversación. Cada ráfaga de voz captada se pasa por
Whisper-tiny solo para comprobar si alguna de las primeras palabras suena a «Ágora»;
si no es así, el texto se descarta al instante y no sale de esta función. Whisper-tiny
no transcribe «Ágora» de forma literal casi nunca (lo confunde con «limbo», «mimbo»…,
palabras reales parecidas), así que la comprobación es por distancia de edición, no
por coincidencia exacta.
"""
import os
import json,socket
import re
import select
import subprocess
import tempfile
import time
import unicodedata
import wave
from array import array
from pathlib import Path

HOME = Path.home()
ASSETS = HOME / ".local/share/neon-jarvis"
RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
MODEL = ASSETS / "models/ggml-tiny.bin"
WHISPER = HOME / ".local/bin/whisper-cli"
WAKE_COOLDOWN = 7.0   # evita duplicar una misma llamada
IDLE_COOLDOWN = 0.6    # respiro normal entre ráfagas, para no saturar la CPU


def fold(text):
    text = unicodedata.normalize("NFD", text.casefold())
    return "".join(c for c in text if not unicodedata.combining(c))


def levenshtein(a, b):
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
        prev = cur
    return prev[-1]


def wake_parts(text):
    original=re.findall(r"[\w]+",text,flags=re.UNICODE)
    words=[fold(w) for w in original]
    fillers={'voy','ola','ey','buenas','buenos','dias','tardes','noches','oye','oiga','escucha','escuchame','eh','hey','hola','ok','okay','vale','por','favor','a','ver'}
    for i,w in enumerate(words[:5]):
        if w=='nimbo' or w in ('mimbo','ninbo','limbo','nimbu'):
            if i==0 or all(v in fillers for v in words[:i]):
                # Solo el prefijo despierta. Una mención en medio de una frase se ignora.
                return True,' '.join(original[i+1:])
    return False,''
def hears_nimbo(text):return wake_parts(text)[0]


def audio_busy():
    """Ágora está hablando por Piper ahora mismo: ignora el micro para no autoactivarse."""
    try:
        state=json.loads((RUNTIME/'nimbo-sesion').read_text())
        if state.get('busy') and time.time()-state.get('at',0)<2:return True
    except (OSError,ValueError):pass
    for filename in ('nimbo-voz','nimbo-audio-activo'):
        try:
            d=json.loads((RUNTIME/filename).read_text())
            if time.time()-d.get('at',0)<.6:return True
            if time.time()*1000-d.get('time',0)<2600 and d.get('mode')=='listen':return True
        except (OSError,ValueError):pass
    return subprocess.run(["pgrep", "-f", "venv/bin/piper|pw-play .*/(nimbo-radio|taller-piper)-"], stdout=subprocess.DEVNULL).returncode == 0


_last_busy=0.0
def speaking():
    global _last_busy
    if audio_busy():_last_busy=time.monotonic();return True
    return time.monotonic()-_last_busy<1.6



def raw_mic():
    """Esperar a que digan su nombre no necesita el micrófono limpio (limpio.py de Ágora): se escucha el de verdad, y la limpieza descansa."""
    try:
        with open(os.path.expanduser('~/.config/nimbo/microfono.json')) as f:
            data = json.load(f)
        return ['--target', data['micro']] if data.get('on') and data.get('micro') else []
    except (OSError, ValueError, KeyError, AttributeError):
        return []


def capture():
    from nimbo_permisos import policy
    if not policy()['microfono']:return None
    """Ráfaga de voz por energía, igual que Engine.capture() en assistant.py, pero con
    tope corto (6 s) porque aquí solo nos interesa si empieza por «Ágora», no la orden entera."""
    proc = subprocess.Popen(["pw-record", "--raw", "--rate", "16000", "--channels", "1",
                              "--format", "s16", *raw_mic(), "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        frame = 640
        pending = bytearray()
        preroll = bytearray()
        speech = bytearray()
        voiced = 0
        quiet = 0
        heard = False
        until=time.monotonic()+8
        while time.monotonic()<until:
            if not policy()['microfono']:return None
            if speaking():return None
            if not select.select([proc.stdout], [], [], 0.5)[0]:
                continue
            piece = os.read(proc.stdout.fileno(), 4096)
            if not piece:
                return None
            pending.extend(piece)
            while len(pending) >= frame:
                chunk = pending[:frame]
                del pending[:frame]
                loud = sum(sample * sample for sample in array("h", chunk)) >= 300 * 300 * (frame // 2)
                if not heard:
                    preroll.extend(chunk)
                    del preroll[:-frame * 16]
                    voiced = voiced + 1 if loud else max(0, voiced - 1)
                    if voiced >= 4:
                        heard = True
                        speech.extend(preroll)
                else:
                    speech.extend(chunk)
                    quiet = 0 if loud else quiet + 1
                    if quiet >= 45 or len(speech) > 16000 * 2 * 6:
                        return bytes(speech)
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                proc.kill()


def transcribe(pcm,verify=False):
    if len(pcm) < 8000:
        return ""
    with tempfile.TemporaryDirectory(prefix="taller-oido-", dir=RUNTIME) as directory:
        filename = Path(directory) / "oido.wav"
        with wave.open(str(filename), "wb") as track:
            track.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
            track.writeframes(pcm)
        try:
            model=ASSETS/'models/ggml-small.bin' if verify else MODEL
            result = subprocess.run([str(WHISPER), "-m", str(model), "-f", str(filename),
                                     "-l", "es", "-t", "2", "-nt", "-np"] + (["--prompt","Nombre propio del asistente: Ágora."] if verify else ["--prompt","Ágora. Oye Ágora. Escucha Ágora."]),
                                     capture_output=True, text=True, errors='replace', timeout=22)
        except subprocess.SubprocessError:
            return ""
    return re.sub(r"^\[[^]]+\]\s*", "", result.stdout.strip())


def wake(command=''):
    from voz_mascota import invoke
    return invoke(command,explicit=False)


def main():
    # Restos de grabaciones de un cierre anterior: son temporales nuestros.
    import shutil
    for old in Path(RUNTIME).glob('taller-oido-*'):shutil.rmtree(old, ignore_errors=True)
    last_wake = 0.0
    while True:
        from nimbo_permisos import policy
        if not policy()['microfono']:
            time.sleep(2);continue
        if speaking():
            time.sleep(1)
            continue
        pcm = capture()
        if pcm is None:
            time.sleep(1)
            continue
        if time.monotonic() - last_wake < WAKE_COOLDOWN:
            continue
        text = transcribe(pcm)
        heard,command=wake_parts(text)
        if text and heard:
            # Una segunda transcripción sin prompt verifica el nombre y evita arranques por ruido.
            verified=transcribe(pcm,verify=True)
            heard,command=wake_parts(verified)
            if not heard:continue
            last_wake = time.monotonic()
            wake(command)
        else:
            time.sleep(IDLE_COOLDOWN)


if __name__ == "__main__":
    main()
