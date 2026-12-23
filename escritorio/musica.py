"""La música que suena, en 16 bandas de 0 a 1. Escucha la SALIDA de sonido del PC (YouTube, Spotify, un vídeo…), nunca el micrófono.

Nada se graba: cada trozo de sonido se convierte en 16 números y se olvida.
"""
import array
import cmath
import math
import os
import select
import shutil
import subprocess
import threading
import time

RATE, SIZE, BANDS = 11025, 512, 16
TURN = [cmath.exp(-2j * math.pi * k / SIZE) for k in range(SIZE // 2)]
WINDOW = [.5 - .5 * math.cos(2 * math.pi * i / (SIZE - 1)) for i in range(SIZE)]
ORDER = [int(f'{i:09b}'[::-1], 2) for i in range(SIZE)]
EDGES = [max(1, round(1.6 * (150 ** (i / BANDS)))) for i in range(BANDS + 1)]


def spectrum(samples):
    """FFT de 512 puntos sin dependencias: unas milésimas por fotograma."""
    data = [samples[i] * WINDOW[i] for i in ORDER]
    size = 2
    while size <= SIZE:
        half, jump = size // 2, SIZE // size
        for start in range(0, SIZE, size):
            for k in range(half):
                a, b = data[start + k], data[start + k + half] * TURN[k * jump]
                data[start + k], data[start + k + half] = a + b, a - b
        size *= 2
    return [abs(v) for v in data[:SIZE // 2]]


def bands(samples):
    levels = spectrum(samples)
    return [max(levels[low:max(low + 1, high)]) / (SIZE * 32768 / 4) for low, high in zip(EDGES, EDGES[1:])]


class Listener:
    """Hilo que solo vive mientras alguien mira la ciudad."""

    def __init__(self):
        self.levels, self.beat, self.at = [0.0] * BANDS, 0.0, 0.0
        self.proc, self.wanted, self.thread, self.peak, self.slow = None, 0.0, None, .02, 0.0
        self.failed = 0.0

    def want(self):
        """Lo llama la ciudad en cada fotograma visible. Si deja de llamarse, se apaga solo."""
        self.wanted = time.monotonic()
        if (self.thread is None or not self.thread.is_alive()) and time.monotonic() - self.failed > 30:
            self.thread = threading.Thread(target=self.run, daemon=True)
            self.thread.start()
        return self

    @property
    def playing(self):
        return time.monotonic() - self.at < .6

    def command(self):
        if shutil.which('parec'):
            return ['parec', '-d', '@DEFAULT_MONITOR@', '--format=s16le', f'--rate={RATE}', '--channels=1', '--latency-msec=50', '--client-name=Nimbo', '--stream-name=La ciudad que baila']
        if shutil.which('pw-record'):
            return ['pw-record', '--raw', '--format=s16', f'--rate={RATE}', '--channels=1', '-P', '{ stream.capture.sink=true }', '-']
        return None

    def run(self):
        command = self.command()
        if not command:
            self.failed = time.monotonic()
            return
        try:
            self.proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        except OSError:
            self.failed = time.monotonic()
            return
        buffer, step = b'', RATE // 18 * 2
        try:
            while time.monotonic() - self.wanted < 3:
                if not select.select([self.proc.stdout], [], [], .5)[0]:
                    continue
                piece = os.read(self.proc.stdout.fileno(), 8192)
                if not piece:
                    self.failed = time.monotonic()
                    return
                buffer = (buffer + piece)[-step * 4:]
                if len(buffer) >= max(step, SIZE * 2):
                    chunk = array.array('h', buffer[-SIZE * 2:])
                    buffer = b''
                    self.feed(chunk)
        finally:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.proc.kill()
            self.proc.stdout.close()
            self.levels = [0.0] * BANDS

    def feed(self, chunk):
        if max(chunk) - min(chunk) < 60:          # silencio: ni se calcula
            self.levels = [v * .7 for v in self.levels]
            self.beat *= .6
            return
        now = bands(chunk)
        self.peak = max(self.peak * .994, max(now), .004)            # se adapta al volumen
        now = [min(1.0, (v / self.peak) ** .6) for v in now]
        self.levels = [max(v, old * .78) for v, old in zip(now, self.levels)]
        low = sum(now[:3]) / 3
        self.beat = 1.0 if low > self.slow * 1.25 + .06 else self.beat * .72
        self.slow = self.slow * .9 + low * .1
        self.at = time.monotonic()


LISTENER = Listener()
