"""Traducir entre español e inglés sin internet y sin gastar cuota: el motor de Firefox, dentro de este PC. Aquí no hay pantalla.

    traductor.say('Nos vemos mañana', 'en')
"""
import contextlib
import json
import re
import select
import shutil
import subprocess
import threading
import time
from pathlib import Path

import modelos

HERE = Path(__file__).parent
ENGLISH = set('the of and to in is it that for on with as are was be this have from or by not you at your we they an will can has if but about which when more could would should your his her its what how why who there here no do does did not error file open get new all please thanks yes'.split())
SALUTES = set('hello hi dear regards sincerely cheers best sent subject monday tuesday wednesday thursday friday saturday sunday january february march april june july august september october november december'.split())
IDLE = 60                                                # segundos sin usarse y se apaga: ocupa unos 400 MB con los dos idiomas


def ready():
    return modelos.ready('traducir') and shutil.which('node') is not None


def language(text):
    """'es', 'en' o '' si no es ninguno de los dos (entonces no lo traduce este motor)."""
    from lupa_motor import SPANISH
    words = re.findall(r"[a-záéíóúüñàèìòùâêîôûçäöß]+", text.casefold())
    if not words:
        return ''
    es, en = (sum(w in known for w in words) / len(words) for known in (SPANISH, ENGLISH))
    if re.search('[ñ¿¡]', text):
        es += .3
    if max(es, en) < .1 or re.search('[àèìòùâêîôûçäößãõ]', text.casefold()):
        return ''
    return 'es' if es >= en else 'en'


def target(text):
    """A qué idioma pasarlo: del español al inglés y del inglés al español. '' si está en otro."""
    return {'es': 'en', 'en': 'es'}.get(language(text), '')


def pieces(text, most=900):
    """Parte lo largo por párrafos y frases, guardando los huecos para dejarlo igual al juntarlo."""
    out = []
    for line in re.split(r'(\n+)', text):
        if len(line) <= most:
            out.append(line)
            continue
        now = ''
        for part in re.split(r'(?<=[.!?…])(\s+)', line):
            if len(now) + len(part) > most and now:
                out.append(now)
                now = ''
            now += part
        out.append(now)
    return [p for p in out if p]


def name_only(line):
    """Una firma: «Anna», «Anna Smith». Los nombres no se traducen."""
    words = line.split()
    return 0 < len(words) <= 3 and all(re.fullmatch(r"[A-ZÁÉÍÓÚÜÑ][\w'’-]*\.?", w) for w in words) and not any(w.casefold().strip('.') in ENGLISH | SALUTES for w in words)


class Traductor:
    """El motor encendido. Se enciende al primer uso y se apaga solo."""

    def __init__(self):
        self.job, self.lock, self.used, self.n = None, threading.Lock(), 0.0, 0

    def start(self):
        if self.job and self.job.poll() is None:
            return
        if not ready():
            raise ValueError('El traductor sin internet no está descargado.')
        self.job = subprocess.Popen(['nice', '-n', '5', 'node', str(HERE / 'traduce/traductor.cjs'), str(modelos.home('traducir'))], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        threading.Thread(target=self.watch, args=(self.job,), daemon=True).start()

    def watch(self, job):
        while job.poll() is None:
            time.sleep(10)
            with self.lock:
                if time.monotonic() - self.used > IDLE:
                    self.stop(job)

    def stop(self, job=None):
        job = job or self.job
        if job and job.poll() is None:
            with contextlib.suppress(OSError):
                job.stdin.close()
            job.terminate()
            with contextlib.suppress(subprocess.TimeoutExpired):
                job.wait(3)

    def many(self, texts, to, wait=40):
        """Traduce varios trozos de una vez, en el mismo orden."""
        with self.lock:
            self.used = time.monotonic()
            self.start()
            self.n += 1
            self.job.stdin.write(json.dumps({'id': self.n, 'a': to, 'textos': texts}, ensure_ascii=False) + '\n')
            self.job.stdin.flush()
            if not select.select([self.job.stdout], [], [], wait)[0]:
                self.stop()
                raise TimeoutError('El traductor no contesta.')
            got = json.loads(self.job.stdout.readline() or '{"fallo": "Se ha cerrado."}')
            self.used = time.monotonic()
        if 'textos' not in got:
            raise RuntimeError('El traductor ha fallado: ' + got.get('fallo', ''))
        return got['textos']

    def say(self, text, to):
        parts = pieces(text)
        lines = [p for p in parts if not p.isspace()]
        signed = {id(b) for a, b in zip(lines, lines[1:]) if a.rstrip().endswith(',') and name_only(b)}      # la firma, tras «Saludos,»
        blank = [p.isspace() or id(p) in signed for p in parts]
        new = iter(self.many([p.strip() for p, b in zip(parts, blank) if not b], to))
        out = []
        for p, b in zip(parts, blank):
            if b:
                out.append(p)
                continue
            now = next(new)
            if '?' not in p:
                now = re.sub(r'^¿(?!.*\?)', '', now)          # a veces abre una pregunta que no hay
            out.append(p[:len(p) - len(p.lstrip())] + now + p[len(p.rstrip()):])
        return ''.join(out)


engine = Traductor()
say, many, stop = engine.say, engine.many, engine.stop


if __name__ == '__main__':
    import sys
    words = ' '.join(sys.argv[1:]) or sys.stdin.read()
    print(say(words, target(words) or 'es'))
