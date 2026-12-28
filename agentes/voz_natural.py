"""La voz natural: Pocket TTS en español, dentro de este PC y sin tarjeta gráfica. Se ejecuta con el Python que tiene onnxruntime (el de Piper).

    voz_natural.py --sirve        una petición por línea: {"texto": "...", "voz": "lola", "f": "/ruta/salida.wav"}
Método según la implementación de referencia de KevinAHM (CC-BY 4.0) y Kyutai; aquí, solo lo que hace falta para hablar.
"""
import json
import os
import re
import struct
import sys
import time
import wave
from pathlib import Path

HOME = Path(os.environ.get('AGORA_MODELOS') or Path.home() / '.local/share/nimbo/modelos') / 'voz'
PYTHON = Path.home() / '.local/share/neon-jarvis/venv/bin/python'
VOICES = {'lola': 'Lola', 'rafael': 'Rafael'}
NEEDS = ('bundle.json', 'bos_before_voice.npy', 'flow_lm_main_int8.onnx', 'flow_lm_flow_int8.onnx', 'mimi_decoder_int8.onnx', 'text_conditioner_int8.onnx', 'tokenizer.model')
HEAT, IDLE = .5, 90
PAUSE = '... '                                           # estas voces arrancan sin aire y se comen la primera letra: así cogen aliento


def ready(voice='lola'):
    return PYTHON.exists() and all((HOME / n).is_file() for n in (*NEEDS, voice + '.safetensors'))


# ---------- los números, con letras: este modelo no sabe leer cifras ----------
ONES = 'cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciséis diecisiete dieciocho diecinueve veinte veintiuno veintidós veintitrés veinticuatro veinticinco veintiséis veintisiete veintiocho veintinueve'.split()
TENS = 'treinta cuarenta cincuenta sesenta setenta ochenta noventa'.split()
HUNDREDS = 'ciento doscientos trescientos cuatrocientos quinientos seiscientos setecientos ochocientos novecientos'.split()
MONTHS = 'enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()


def short(text):
    """«veintiuno mil» → «veintiún mil»."""
    return re.sub('veintiuno$', 'veintiún', re.sub(r'\buno$', 'un', text))


def number(n, woman=False):
    if n < 0:
        return 'menos ' + number(-n, woman)
    if n < 30:
        out = ONES[n]
    elif n < 100:
        out = TENS[n // 10 - 3] + (' y ' + ONES[n % 10] if n % 10 else '')
    elif n < 1000:
        out = 'cien' if n == 100 else HUNDREDS[n // 100 - 1] + (' ' + number(n % 100) if n % 100 else '')
    elif n < 10 ** 6:
        head = n // 1000
        out = ('' if head == 1 else (number(head, True) if woman else short(number(head))) + ' ') + 'mil' + (' ' + number(n % 1000) if n % 1000 else '')
    elif n < 10 ** 12:
        head = n // 10 ** 6
        out = ('un millón' if head == 1 else short(number(head)) + ' millones') + (' ' + number(n % 10 ** 6) if n % 10 ** 6 else '')
    else:
        return ' '.join(ONES[int(c)] for c in str(n))
    return re.sub('uno$', 'una', out.replace('cientos', 'cientas').replace('quinientos', 'quinientas')) if woman else out


def figure(text, woman=False):
    """«1.250,5» → «mil doscientos cincuenta coma cinco»."""
    whole, _, part = text.partition(',')
    whole = whole.replace('.', '')
    if len(whole) > 1 and whole[0] == '0' or len(whole) > 12:
        return ' '.join(ONES[int(c)] for c in whole)
    out = number(int(whole), woman and not part)
    return out + (' coma ' + (' '.join(ONES[int(c)] for c in part) if part[0] == '0' or len(part) > 2 else number(int(part))) if part else '')


def clock(m):
    h, minute = int(m[1]), int(m[2])
    return number(h, True) + ('' if not minute else ' y cuarto' if minute == 15 else ' y media' if minute == 30 else ' y ' + number(minute))


UNITS = {'€': ('euro', 'euros'), '$': ('dólar', 'dólares'), '%': ('por ciento',) * 2, '°': ('grado', 'grados'), 'km/h': ('kilómetro por hora', 'kilómetros por hora'), 'km': ('kilómetro', 'kilómetros'), 'kg': ('kilo', 'kilos'), 'cm': ('centímetro', 'centímetros'),
         'mm': ('milímetro', 'milímetros'), 'ms': ('milisegundo', 'milisegundos'), 'min': ('minuto', 'minutos'), 'gb': ('giga', 'gigas'), 'mb': ('mega', 'megas'), 'kb': ('ka', 'kas'), 'tb': ('tera', 'teras'), 'h': ('hora', 'horas'), 'm': ('metro', 'metros'), 'g': ('gramo', 'gramos')}
NUM = r'\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?'
WOMEN = r'(?=\s+(?!d[ií]as|problemas|programas|temas|mapas|sistemas|idiomas|gramas)(?:\w+(?:as|iones|dades)|horas?|personas?|semanas?|veces|canciones|notas?|citas?|tareas?)\b)'


def said(text):
    """El texto tal como se lee en voz alta."""
    text = re.sub(r'https?://(?:www\.)?([^\s/]+)\S*', r'\1', text)
    text = re.sub(r'\b(\d{1,2})/(\d{1,2})/(\d{4})\b', lambda m: f'{number(int(m[1]))} de {MONTHS[int(m[2]) - 1]} de {number(int(m[3]))}' if 1 <= int(m[2]) <= 12 else m[0], text)
    text = re.sub(r'\b([01]?\d|2[0-3]):([0-5]\d)\b(?::\d\d)?(?:\s*h\b)?', clock, text)
    text = re.sub(r'\b(\d+)\.(\d{1,2})\b(?!\.?\d)', r'\1,\2', text)

    def unit(m):
        one, many = UNITS[m[2].lower().replace('º', '°').replace('°c', '°')]
        value = figure(m[1], one == 'hora')
        cents = re.fullmatch(r'([\d.]+),(\d\d)', m[1])
        if cents and one == 'euro':
            value = short(figure(cents[1])) + (' euros' if cents[1] != '1' else ' euro') + (' con ' + number(int(cents[2])) if int(cents[2]) else '')
            return value
        return (short(value) if one not in ('hora', 'por ciento') else value) + ' ' + (one if m[1] == '1' else many)
    text = re.sub(rf'({NUM})\s?(€|\$|%|[°º]C?|km/h|km|kg|cm|mm|ms|min|GB|MB|KB|TB|gb|mb|kb|h|m|g)(?!\w)', unit, text)
    text = re.sub(r'(?<!\d)([6-9]\d{2})[ .]?(\d{3})[ .]?(\d{3})(?!\d)', lambda m: ', '.join(' '.join(ONES[int(c)] for c in g) for g in m.groups()), text)       # un teléfono
    text = re.sub(rf'\b({NUM}){WOMEN}', lambda m: figure(m[1], True), text)
    text = re.sub(rf'(?<![\w,.-])({NUM})(?=\s+[^\W\d_]{{3,}}s\b)', lambda m: short(figure(m[1])), text)      # «31 días», «21 correos»
    text = re.sub(rf'(?<![\w,.])-?({NUM})', lambda m: ('menos ' if m[0][0] == '-' else '') + figure(m[1]), text)
    text = re.sub(r'\d+', lambda m: ' ' + figure(m[0]) + ' ', text)
    for a, b in (('&', ' y '), ('+', ' más '), ('=', ' igual a '), ('/', ' '), ('_', ' '), ('…', '...'), ('—', ', '), ('–', ', '), ('·', ', '), ('«', ''), ('»', ''), ('"', ''), ('“', ''), ('”', ''), ('(', ', '), (')', ', '), ('*', ''), ('#', ''), ('`', ''), ('@', ' arroba ')):
        text = text.replace(a, b)
    text = re.sub(r'[^\w\s.,;:!?¡¿\'-]', ' ', text)
    return re.sub(r'\s+', ' ', re.sub(r'\s*,(?:\s*,)+', ',', re.sub(r'\s+([,.;:!?])', r'\1', text))).strip(' ,')


# ---------- partir en piezas que el modelo conoce ----------
class Piezas:
    """El partidor del modelo (unigram): la combinación de piezas más probable."""

    def __init__(self, path):
        self.score, self.unk = {}, 0
        for k, (piece, score, kind) in enumerate(self.read(Path(path).read_bytes())):
            if kind == 2:
                self.unk = k
            elif kind in (1, 4):                         # normales y las que pone el propio modelo
                self.score[piece] = (k, score)
        self.long = max(map(len, self.score))
        self.low = min(s for _, s in self.score.values()) - 10

    @staticmethod
    def read(raw):
        """Las piezas de un modelo de SentencePiece: (texto, puntos, clase). Es un protobuf y solo interesa el campo 1."""
        def number(at):
            out = shift = 0
            while True:
                byte = raw[at]
                out, shift, at = out | (byte & 127) << shift, shift + 7, at + 1
                if byte < 128:
                    return out, at

        def fields(at, end):
            while at < end:
                tag, at = number(at)
                if tag & 7 == 2:
                    size, at = number(at)
                    yield tag >> 3, (at, at + size)
                    at += size
                elif tag & 7 == 5:
                    yield tag >> 3, raw[at:at + 4]
                    at += 4
                elif tag & 7 == 1:
                    at += 8
                else:
                    value, at = number(at)
                    yield tag >> 3, value
        for field, value in fields(0, len(raw)):
            if field == 1:
                piece, score, kind = '', 0.0, 1
                for f, v in fields(*value):
                    if f == 1:
                        piece = raw[slice(*v)].decode('utf-8', 'replace')
                    elif f == 2:
                        score, = struct.unpack('<f', v)
                    elif f == 3:
                        kind = v
                yield piece, score, kind

    def cut(self, text):
        text = '▁' + text.replace(' ', '▁')
        best = [(0.0, 0, self.unk)] + [(-1e18, 0, self.unk)] * len(text)
        for i in range(len(text)):
            base = best[i][0]
            for j in range(i + 1, min(len(text), i + self.long) + 1):
                hit = self.score.get(text[i:j])
                if hit and base + hit[1] > best[j][0]:
                    best[j] = (base + hit[1], i, hit[0])
            if base + self.low > best[i + 1][0]:
                best[i + 1] = (base + self.low, i, self.unk)
        out, k = [], len(text)
        while k:
            _, before, ident = best[k]
            out.append(ident)
            k = before
        return out[::-1]


TYPES = {'F32': 'float32', 'F16': 'float16', 'I64': 'int64', 'BOOL': 'bool'}


def tensors(path):
    """Un safetensors, leído a mano: solo números, no puede ejecutar nada."""
    import numpy as np
    raw = Path(path).read_bytes()
    size, = struct.unpack('<Q', raw[:8])
    return {k: np.frombuffer(raw[8 + size + v['data_offsets'][0]:8 + size + v['data_offsets'][1]], TYPES[v['dtype']]).reshape(v['shape']) for k, v in json.loads(raw[8:8 + size]).items() if k != '__metadata__'}


class Voz:
    def __init__(self, threads=4):
        import onnxruntime as ort
        self.book = json.loads((HOME / 'bundle.json').read_text())
        ort.set_default_logger_severity(3)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads, opts.inter_op_num_threads = threads, 1
        self.words, self.main, self.flow, self.mouth = (ort.InferenceSession(str(HOME / (n + '_int8.onnx')), opts, providers=['CPUExecutionProvider']) for n in ('text_conditioner', 'flow_lm_main', 'flow_lm_flow', 'mimi_decoder'))
        self.pieces, self.states = Piezas(HOME / 'tokenizer.model'), {}
        self.rate = self.book['sample_rate']

    @staticmethod
    def blank(rows):
        import numpy as np
        return {e['input_name']: np.full(e['shape'], {'nan': np.nan, 'ones': 1}.get(e['fill'], 0), e['dtype']) for e in rows}

    def voice(self, name):
        """El estado de partida de una voz: lo que «ha dicho» antes de empezar."""
        import numpy as np
        if name not in self.states:
            rows, got = self.book['flow_lm_state_manifest'], tensors(HOME / (name + '.safetensors'))
            state = self.blank(rows)
            for e in rows:
                source = got.get(f"{e['module']}/{e['key']}")
                if source is None and e['key'] == 'step':
                    source = got.get(e['module'] + '/offset')
                if source is None:
                    continue
                target = state[e['input_name']]
                if source.size == target.size:
                    state[e['input_name']] = source.astype(e['dtype']).reshape(e['shape'])
                elif source.ndim == target.ndim:
                    box = tuple(slice(0, min(a, b)) for a, b in zip(source.shape, target.shape))
                    target[box] = source[box]
            self.states[name] = state
        return dict(self.states[name])

    def sentence(self, text, name, rng):
        """Trozos de sonido de una frase corta."""
        import numpy as np
        rows, late = self.book['flow_lm_state_manifest'], self.book['mimi_state_manifest']
        text = text[0].upper() + text[1:] + ('.' if text[-1].isalnum() else '')
        ids, state = self.pieces.cut(PAUSE + text), self.voice(name)

        def step(sequence, words):
            got = self.main.run(None, {'sequence': sequence, 'text_embeddings': words, **state})
            for e in rows:
                state[e['input_name']] = got[2 + e['index']]
            return got
        words = self.words.run(None, {'token_ids': np.array([ids], np.int64)})[0]
        nothing, mute = np.zeros((1, 0, 32), np.float32), np.zeros((1, 0, self.book['conditioning_dim']), np.float32)
        step(nothing, words if words.ndim == 3 else words[None])
        now, end, waiting, mouth = np.full((1, 1, 32), np.nan, np.float32), None, [], self.blank(late)
        zero, one = np.array([[0]], np.float32), np.array([[1]], np.float32)
        soon = 3 + .055 * len(re.findall(r'\w', text)) * self.book['frame_rate']      # antes de esto no puede haber acabado de decirlo
        tail = (3 if len(text.split()) <= 4 else 1) + 2

        def speak():
            got = self.mouth.run(None, {'latent': np.concatenate(waiting, 1), **mouth})
            for e in late:
                mouth[e['input_name']] = got[1 + e['index']]
            waiting.clear()
            return got[0].reshape(-1)
        for k in range(int((len(ids) / 3 + 2) * self.book['frame_rate'])):
            heard, stop, *_ = step(now, mute)
            if end is None and k >= soon and stop[0][0] > -4:
                end = k
            if end is not None and k >= end + tail:
                break
            x = rng.normal(0, HEAT ** .5, (1, 32)).astype(np.float32)
            x = x + self.flow.run(None, {'c': heard, 's': zero, 't': one, 'x': x})[0]
            now = x.reshape(1, 1, 32)
            waiting.append(now)
            if len(waiting) >= 12:
                yield speak()
        if waiting:
            yield speak()

    def whole(self, text, name, rng):
        """La frase, comprobando que ha dicho algo: con una o dos palabras a veces se queda muda. Nada si no hay manera."""
        import numpy as np
        least = max(.25, (.045 if name == 'lola' else .03) * len(re.findall(r'\w', text)))      # segundos con voz, por letras
        for _ in range(3):
            sound = np.concatenate(list(self.sentence(text, name, rng)))
            n = self.rate // 50
            loud = np.sqrt((sound[:len(sound) // n * n].reshape(-1, n) ** 2).mean(1)) if len(sound) >= n else np.zeros(1)
            if loud.max() > .008 and (loud > max(.002, loud.max() * .06)).sum() / 50 >= least * .8:
                ends = np.flatnonzero(loud > loud.max() * .03)      # fuera el silencio de los extremos
                return sound[max(0, ends[0] - 3) * n:(ends[-1] + 6) * n]
        return None

    def split(self, text):
        """Por frases, y lo largo por comas: con más de unas cincuenta piezas se atropella."""
        most, out = self.book['max_token_per_chunk'], []
        for one in re.findall(r'[^.!?]+[.!?]*', text):
            for part in [one] if len(self.pieces.cut(one)) <= most else re.findall(r'[^,;:]+[,;:]*', one):
                part, words = part.strip(), part.split()
                while len(self.pieces.cut(part)) > most and len(words) > 8:
                    out.append(' '.join(words[:14]) + ',')
                    words = words[14:]
                    part = ' '.join(words)
                if not part.strip(' .,;:!?¡¿'):
                    continue
                if out and len(self.pieces.cut(out[-1] + ' ' + part)) <= most * .7:
                    out[-1] += ' ' + part
                else:
                    out.append(part)
        return out

    def write(self, text, path, name='lola', seed=7):
        import numpy as np
        rng, quiet = np.random.default_rng(seed), np.zeros(int(self.rate * .12), np.float32)
        parts = [self.whole(part, name, rng) for part in self.split(said(text))]
        if not parts or any(p is None for p in parts):
            raise ValueError('muda')                     # la dirá la voz de siempre, entera
        sound = [x for p in parts for x in (p * min(6, .89 / max(.02, float(np.abs(p).max()))), quiet)]
        audio = np.concatenate(sound) if sound else quiet
        peak = float(np.abs(audio).max())
        audio = audio * min(4, .89 / peak) if peak > .02 else audio
        half = str(path) + '.medias'                     # si se corta, que nadie reproduzca media frase
        with wave.open(half, 'wb') as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(self.rate)
            out.writeframes((np.clip(audio, -1, 1) * 32767).astype('<i2').tobytes())
        os.replace(half, path)
        return len(audio) / self.rate


# ---------- quien la usa ----------
class Hablante:
    """El proceso que habla: se enciende al primer uso, contesta en su orden y se apaga solo."""

    def __init__(self):
        import threading
        self.job, self.lock = None, threading.Lock()

    def write(self, text, path, voice='lola', wait=40, stop=lambda: False):
        import select
        import subprocess
        with self.lock:
            if self.job is None or self.job.poll() is not None:
                self.job = subprocess.Popen([str(PYTHON), str(Path(__file__).resolve()), '--sirve'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            try:
                self.job.stdin.write(json.dumps({'texto': text, 'voz': voice, 'f': str(path)}, ensure_ascii=False) + '\n')
                self.job.stdin.flush()
                until = time.monotonic() + wait
                while not select.select([self.job.stdout], [], [], .1)[0]:
                    if stop() or time.monotonic() > until:
                        raise TimeoutError
                return json.loads(self.job.stdout.readline())['dura']
            except (OSError, ValueError, KeyError, TimeoutError):
                self.job.kill()                          # a medias no sirve: la próxima frase empieza de cero
                self.job.wait()
                return 0


hablante = Hablante()


def serve():
    import select
    voice = Voz()
    while select.select([sys.stdin], [], [], IDLE)[0]:
        line = sys.stdin.readline()
        if not line:
            return
        try:
            ask = json.loads(line)
            took = voice.write(ask['texto'][:4000], ask['f'], ask.get('voz', 'lola'))
            print(json.dumps({'dura': took}), flush=True)
        except Exception as error:
            print(json.dumps({'fallo': type(error).__name__}), flush=True)


if __name__ == '__main__':
    if sys.argv[1:2] == ['--sirve']:
        serve()
    else:
        began = time.time()
        v = Voz()
        ready_at = time.time()
        long = v.write(sys.argv[1], sys.argv[2], (sys.argv[3:] or ['lola'])[0])
        print(f'cargar {ready_at - began:.1f} s · decir {time.time() - ready_at:.1f} s · dura {long:.1f} s')
