"""El concierto del día: cada edificio es un instrumento y cada hora, un acorde.

Con lo que pasó de verdad se compone una pieza de unos 40 segundos y una vidriera. No hay azar: el mismo
día suena y se ve siempre igual, y no hay dos días iguales. Se hace en este PC, sin IA.
"""
import colorsys
import math
import wave

import numpy as np
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QRadialGradient

import vitral_ciudad as ciudad

RATE = 44100
BAR = 1.6                                              # segundos por hora
SECONDS = 24 * BAR + 4
# Re dórico de noche, sol mayor de día: cuatro compases por vuelta, sin choques entre edificios.
NIGHT = ((38, 53, 57, 60, 64), (36, 52, 55, 60, 62), (41, 53, 57, 60, 67), (43, 55, 59, 62, 65))
DAWN = ((43, 55, 59, 62, 69), (40, 55, 59, 64, 66), (36, 55, 60, 64, 67), (38, 57, 62, 66, 69))
SUN = ((43, 59, 62, 67, 71), (38, 57, 62, 66, 73), (40, 59, 64, 67, 74), (36, 60, 64, 67, 71))
DUSK = ((40, 55, 59, 62, 66), (36, 55, 60, 64, 71), (45, 57, 60, 64, 67), (38, 54, 57, 62, 64))
ROW = [a['id'] for a in ciudad.AG]


def chord(hour):
    book = NIGHT if hour < 6 or hour >= 22 else DAWN if hour < 9 else SUN if hour < 18 else DUSK
    return book[int(hour) % 4]


def _hz(note):
    return 440 * 2 ** ((note - 69) / 12)


def _bell(note, long=1.8):
    """ChatGPT: vidrio."""
    t = np.arange(int(long * RATE)) / RATE
    f = _hz(note)
    return np.sin(2 * np.pi * f * t + 2.1 * np.exp(-t * 5) * np.sin(2 * np.pi * f * 3.01 * t)) * np.exp(-t * 2.9)


def _wood(note, long=1.1):
    """Claude: madera cálida."""
    t = np.arange(int(long * RATE)) / RATE
    f = _hz(note)
    return (np.sin(2 * np.pi * f * t) * np.exp(-t * 4.2) + .32 * np.sin(2 * np.pi * f * 3.98 * t) * np.exp(-t * 15) + .1 * np.sin(2 * np.pi * f * 9.6 * t) * np.exp(-t * 38))


def _string(note, long=1.3):
    """La IA local: una cuerda pellizcada, pequeña y cercana."""
    t = np.arange(int(long * RATE)) / RATE
    f = _hz(note)
    return sum(np.sin(2 * np.pi * f * k * t) * np.exp(-t * (2.6 + 2.2 * k)) / k for k in range(1, 7)) * .7


def _pad(note, long):
    t = np.arange(int(long * RATE)) / RATE
    f = _hz(note)
    body = sum(np.sin(2 * np.pi * f * d * t + k) for k, d in enumerate((.997, 1, 1.003))) / 3 + .22 * np.sin(4 * np.pi * f * t + 1)
    rise = np.clip(t / .7, 0, 1) * np.clip((long - t) / 1.1, 0, 1)
    return body * rise * rise * (3 - 2 * rise)


def _boom():
    t = np.arange(int(1.6 * RATE)) / RATE
    return np.sin(2 * np.pi * (46 * t + 9 * (1 - np.exp(-t * 14)))) * np.exp(-t * 3)


def notes(data):
    """[(segundo, nota, instrumento, volumen, lado)] de lo que pasó."""
    out = []
    for r in data['rows']:
        start, side = r['h'] * BAR, 0.0
        if r['kind'] == 'cierre':
            out.append((start, 0, 'golpe', .5, 0))
            continue
        team = [k for k in r['team'] if k in ROW] or ['redactor']
        many = max(len(team) * 2, min(12, round((r['end'] - r['h']) * BAR / .2))) if r['kind'] == 'pedido' else len(team)
        for n in range(many):
            who = ROW.index(team[n % len(team)])
            at = round((start + n * .2) / .1) * .1            # todo cae en la rejilla: suena a música, no a teclado
            tones = chord(at / BAR)[1:]
            note = tones[(who + n) % len(tones)] + (12 if who % 3 else 24 if n % 4 == 3 else 12)
            side = (who % 8) / 3.5 - 1
            out.append((at, note, {'claude': 'madera', 'local': 'cuerda'}.get(r['motor'], 'vidrio'), .30 * (.72 if n else 1), side))
    for k, (h, _path) in enumerate(data['files'][:90]):
        at = round(h * BAR / .1) * .1
        out.append((at, chord(h)[1 + k % 4] + 36, 'chispa', .055, math.sin(k * 1.7)))
    return [n for n in out if n[0] < 24 * BAR + 1]


def compose(data):
    """La pieza: muestras de 16 bits en estéreo."""
    mix = np.zeros((2, int(SECONDS * RATE)))

    def put(at, sound, volume, side=0.0):
        a = int(at * RATE)
        sound = sound[:mix.shape[1] - a] * volume
        angle = (side * .7 + 1) * math.pi / 4
        mix[0, a:a + len(sound)] += sound * math.cos(angle)
        mix[1, a:a + len(sound)] += sound * math.sin(angle)
    last = max(1.0, data['until'])                       # hoy solo suena hasta ahora
    for h in range(24):
        if h < last:
            for k, note in enumerate(chord(h)):
                put(h * BAR, _pad(note, BAR + 1.1), .085 if k else .15, (k - 2) * .35 if k else 0)
    made = {}
    for at, note, kind, volume, side in notes(data):
        key = (note, kind)
        if key not in made:
            made[key] = _boom() if kind == 'golpe' else _wood(note) if kind == 'madera' else _string(note) if kind == 'cuerda' else _bell(note, .5 if kind == 'chispa' else 1.8)
        put(at, made[key], volume, side)
        if kind in ('madera', 'vidrio', 'cuerda'):
            put(min(SECONDS - .5, at + .3), made[key], volume * .24, -side)     # el eco cruza la plaza
    tail = int(1.9 * RATE)
    noise = np.random.default_rng(data['day'].toordinal()).standard_normal((2, tail)) * np.exp(-np.arange(tail) / RATE * 3.1)
    size = 1 << (mix.shape[1] + tail).bit_length()
    room = np.fft.irfft(np.fft.rfft(mix, size) * np.fft.rfft(noise, size), size)[:, :mix.shape[1]]
    mix += room / (np.abs(room).max() + 1e-9) * np.abs(mix).max() * .33
    fade = int(3 * RATE)
    mix[:, -fade:] *= np.linspace(1, 0, fade) ** 1.5
    mix = np.tanh(mix / (np.abs(mix).max() + 1e-9) * 1.25) * .72
    return (mix.T * 32767).astype('<i2')


def save(data, path, start=0):
    """start: hora en la que empieza. Acaba al terminar el día o, si es hoy, ahora mismo."""
    music = compose(data)
    a, b = int(start * BAR * RATE), int((data['until'] * BAR + 4) * RATE)
    music = music[a:b].astype(float)
    rise, fall = int(.4 * RATE), min(len(music), int(3 * RATE))
    music[:rise] *= np.linspace(0, 1, rise)[:, None]
    music[-fall:] *= np.linspace(1, 0, fall)[:, None]
    with wave.open(str(path), 'wb') as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(music.astype('<i2').tobytes())
    return path


# ---------- la vidriera ----------
def _tone(hour, k):
    """El vidrio de esa hora: el color de su cielo, con vetas."""
    from vitral_dia import sky
    c = sky(hour + .5)
    h, s, v = colorsys.rgb_to_hsv(c.redF(), c.greenF(), c.blueF())
    j = ((int(hour) * 37 + k * 53) % 17) / 17
    return QColor.fromHsvF((h + (j - .5) * .075) % 1, min(1, s * (.8 + .4 * j)), min(1, max(.36, v) * (.62 + .36 * j)))


def _lancet(r0, r1, half, tip):
    """Una ventana ojival que apunta hacia arriba; half es medio ángulo."""
    w0, w1, shoulder = r0 * math.tan(half), r1 * math.tan(half) * .93, r1 * (1 - tip)
    path = QPainterPath(QPointF(-w0 * .9, -r0))
    path.lineTo(-w1, -shoulder)
    path.quadTo(QPointF(-w1, -r1 * (1 - tip * .42)), QPointF(0, -r1))
    path.quadTo(QPointF(w1, -r1 * (1 - tip * .42)), QPointF(w1, -shoulder))
    path.lineTo(w0 * .9, -r0)
    path.closeSubpath()
    return path


def _glass(p, path, color, at, reach, lit=False):
    g = QRadialGradient(at, reach)
    g.setColorAt(0, color.lighter(168 if lit else 128))
    g.setColorAt(.55, color.lighter(118 if lit else 104))
    g.setColorAt(1, color)
    p.setBrush(g)
    p.drawPath(path)


def rose(data, size=1400):
    """El rosetón del día: 24 ventanas, una por hora. Cada edificio que trabajó enciende su vidrio."""
    image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(size / 2, size / 2)
    R, ink = size * .465, QColor('#08141c')
    thin, thick = QPen(ink, size * .0034), QPen(ink, size * .0085)
    for pen in (thin, thick):
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    lit, made = {}, [0] * 24
    for r in data['rows']:
        if r['kind'] in ('pedido', 'cable'):
            for h in range(int(r['h']), min(24, int(max(r['h'], r['end'] - 1e-6)) + 1)):
                for who in r['team'] or ['redactor']:
                    if who in ciudad.BY_ID and ciudad.BY_ID[who]['col'] not in lit.setdefault(h, []):
                        lit[h].append(ciudad.BY_ID[who]['col'])
    for h, _path in data['files']:
        made[min(23, int(h))] += 1
    p.setPen(Qt.PenStyle.NoPen)
    halo = QRadialGradient(QPointF(0, 0), size / 2)
    for at, alpha in ((0, 90), (.8, 60), (.93, 70), (1, 0)):
        halo.setColorAt(at, QColor(255, 214, 150, alpha))
    p.setBrush(halo)
    p.drawEllipse(QPointF(0, 0), size / 2, size / 2)
    p.setBrush(QColor('#0d2530'))
    p.drawEllipse(QPointF(0, 0), R, R)
    half = math.pi / 24
    outer = _lancet(R * .43, R * .955, half, .16)
    for h in range(24):                                   # la medianoche arriba, y en el sentido del reloj
        p.save()
        p.rotate(h * 15 + 7.5)
        here, dead = lit.get(h, []), h >= data['until']
        p.save()
        p.setClipPath(outer)
        cuts = [.42, .53, .63, .735, .84, .97]
        for k, (a, b) in enumerate(zip(cuts, cuts[1:])):   # cada banda, partida en dos por un corte al sesgo
            lean = (.035, -.03, .04, -.035, .02, 0)
            wide = R * b * math.tan(half) * 1.1
            low0, low1 = -R * (a + lean[k]), -R * (a - lean[k])
            top0, top1 = -R * (b + lean[k + 1]), -R * (b - lean[k + 1])
            mid = ((h * 5 + k * 3) % 5 - 2) * wide * .13
            for s, pts in enumerate((((-wide, low0), (mid, (low0 + low1) / 2), (-mid, (top0 + top1) / 2), (-wide, top0)), ((mid, (low0 + low1) / 2), (wide, low1), (wide, top1), (-mid, (top0 + top1) / 2)))):
                piece = QPainterPath(QPointF(*pts[0]))
                for q in pts[1:]:
                    piece.lineTo(*q)
                piece.closeSubpath()
                n, on = k * 2 + s, False
                color = QColor('#17323e') if dead else _tone(h, n)
                if here and (n + h) % 3 != 2:              # dos de cada tres trozos son de quienes trabajaron
                    color, on = QColor(here[(n + k) % len(here)]), True
                p.setPen(thin)
                _glass(p, piece, color, QPointF((pts[0][0] + pts[2][0]) / 2, (pts[0][1] + pts[2][1]) / 2), R * .11, on)
        p.restore()
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(thick)
        p.drawPath(outer)
        p.restore()
        p.save()                                            # en la enjuta de cada dos ventanas, la perla de los archivos
        p.rotate(h * 15 + 15)
        at, big = QPointF(0, -R * .945), R * (.021 + min(.013, made[h] * .003))
        p.setPen(thin)
        ball = QPainterPath()
        ball.addEllipse(at, big, big)
        _glass(p, ball, QColor('#ffc861' if made[h] else '#2b5866'), at, big * 1.3, bool(made[h]))
        p.restore()
    faces = [c for h in sorted(lit) for c in lit[h]] or ['#ff8f6b', '#ffd38a', '#8fe9e4']
    faces = list(dict.fromkeys(faces))
    petal = QPainterPath(QPointF(0, -R * .13))              # doce pétalos: los colores del día, por orden de llegada
    petal.cubicTo(QPointF(-R * .115, -R * .22), QPointF(-R * .125, -R * .36), QPointF(0, -R * .425))
    petal.cubicTo(QPointF(R * .125, -R * .36), QPointF(R * .115, -R * .22), QPointF(0, -R * .13))
    for k in range(12):
        p.save()
        p.rotate(k * 30)
        gem = QPainterPath()
        gem.addEllipse(QPointF(0, 0), R * .03, R * .03)
        p.setPen(thick)
        _glass(p, petal, QColor(faces[k % len(faces)]), QPointF(0, -R * .3), R * .17, True)
        p.setPen(thin)
        core = QPainterPath(QPointF(0, -R * .2))
        core.quadTo(QPointF(-R * .05, -R * .29), QPointF(0, -R * .375))
        core.quadTo(QPointF(R * .05, -R * .29), QPointF(0, -R * .2))
        _glass(p, core, QColor(faces[(k + 1) % len(faces)]).lighter(125), QPointF(0, -R * .3), R * .1, True)
        p.rotate(15)
        p.translate(0, -R * .4)
        _glass(p, gem, QColor('#ffe3a8'), QPointF(0, 0), R * .035, True)
        p.restore()
    for k in range(8):
        p.save()
        p.rotate(k * 45)
        p.setPen(thin)
        _glass(p, _lancet(R * .02, R * .135, math.pi / 8, .3), QColor(('#ffd38a', '#ff8f6b')[k % 2]), QPointF(0, -R * .08), R * .09, True)
        p.restore()
    p.setPen(thin)
    p.setBrush(QColor('#fff6e0'))
    p.drawEllipse(QPointF(0, 0), R * .038, R * .038)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(ink, size * .016))
    p.drawEllipse(QPointF(0, 0), R * .995, R * .995)
    p.setPen(QPen(QColor('#d9b46a'), size * .0034))
    p.drawEllipse(QPointF(0, 0), R * 1.008, R * 1.008)
    p.end()
    return image


def poster(data, title, line, wide=1920, tall=1080):
    """La vidriera con su fecha, para guardar o usar de fondo."""
    image = QImage(wide, tall, QImage.Format.Format_RGB32)
    p = QPainter(image)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    back = QRadialGradient(QPointF(wide * .5, tall * .45), wide * .62)
    back.setColorAt(0, QColor('#1f5468'))
    back.setColorAt(1, QColor('#071923'))
    p.fillRect(image.rect(), back)
    side = int(tall * .8)
    p.drawImage(QRectF((wide - side) / 2, tall * .035, side, side), rose(data, side))
    p.setPen(QColor('#fff6e0'))
    p.setFont(ciudad.font(tall * .036, 600))
    p.drawText(QRectF(0, tall * .855, wide, tall * .05), Qt.AlignmentFlag.AlignCenter, title)
    p.setPen(QColor('#b9d3d8'))
    p.setFont(ciudad.font(tall * .021, 500))
    p.drawText(QRectF(0, tall * .91, wide, tall * .04), Qt.AlignmentFlag.AlignCenter, line)
    p.end()
    return image
