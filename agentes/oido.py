#!/usr/bin/env python3
"""Oído: escucha continua de baja huella para detectar «Nimbo» y despertar a Nimbo.

No usa los modelos grandes de conversación. Cada ráfaga de voz captada se pasa por
Whisper-tiny solo para comprobar si alguna de las primeras palabras suena a «Nimbo»;
si no es así, el texto se descarta al instante y no sale de esta función. Whisper-tiny
no transcribe «Nimbo» de forma literal casi nunca (lo confunde con «limbo», «mimbo»…,
palabras reales parecidas), así que la comprobación es por distancia de edición, no
por coincidencia exacta.
"""
import os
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
WAKE_COOLDOWN = 20.0   # tras despertar a Nimbo, calla mientras dura la conversación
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


def hears_nimbo(text):
    words = re.findall(r"[a-z]+", fold(text))
    return any(len(w) >= 4 and levenshtein(w, "nimbo") <= 1 for w in words[:4])


def speaking():
    """Nimbo está hablando por Piper ahora mismo: ignora el micro para no autoactivarse."""
    return subprocess.run(["pgrep", "-f", "venv/bin/piper"], stdout=subprocess.DEVNULL).returncode == 0


def capture():
    """Ráfaga de voz por energía, igual que Engine.capture() en assistant.py, pero con
    tope corto (6 s) porque aquí solo nos interesa si empieza por «Nimbo», no la orden entera."""
    proc = subprocess.Popen(["pw-record", "--raw", "--rate", "16000", "--channels", "1",
                              "--format", "s16", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        frame = 640
        pending = bytearray()
        preroll = bytearray()
        speech = bytearray()
        voiced = 0
        quiet = 0
        heard = False
        while True:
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


def transcribe(pcm):
    if len(pcm) < 8000:
        return ""
    with tempfile.TemporaryDirectory(prefix="taller-oido-", dir=RUNTIME) as directory:
        filename = Path(directory) / "oido.wav"
        with wave.open(str(filename), "wb") as track:
            track.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
            track.writeframes(pcm)
        try:
            result = subprocess.run([str(WHISPER), "-m", str(MODEL), "-f", str(filename),
                                     "-l", "es", "-t", "4", "-nt", "-np"],
                                     capture_output=True, text=True, timeout=12)
        except subprocess.SubprocessError:
            return ""
    return re.sub(r"^\[[^]]+\]\s*", "", result.stdout.strip())


def wake():
    subprocess.run(["/usr/bin/systemctl", "--user", "start", "taller-hablar.service"])


def main():
    last_wake = 0.0
    while True:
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
        if text and hears_nimbo(text):
            last_wake = time.monotonic()
            wake()
        else:
            time.sleep(IDLE_COOLDOWN)


if __name__ == "__main__":
    main()
