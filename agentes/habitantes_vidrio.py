"""Los habitantes, de vidriera: cada uno lleva por cabeza la miniatura de su edificio. Solo dibujo, con cairo; sirve igual en el escritorio y en el vestuario."""
import colorsys
import math

import cairo

# papel: (forma de su edificio, color). Son los de la ciudad de Ágora.
HOMES = {'hq': ('aguja', '#ffc861'), 'seguridad': ('fort', '#4f7fd6'), 'forge': ('sierra', '#f08a24'), 'research': ('esc', '#5a8df0'), 'cuentas': ('templo', '#7cc043'), 'diseno': ('gem', '#ee4f9b'), 'producto': ('aguja', '#29a3e0'),
         'files': ('caja', '#d6457c'), 'datos': ('cil', '#12b5c9'), 'web': ('bov', '#17b39b'), 'redactor': ('esc', '#c79a5b'), 'arquitecto': ('gemelas', '#6fa1c9'), 'media': ('bov', '#c4c21f'), 'pruebas': ('cil', '#ee4438'),
         'system': ('faro', '#22c08f'), 'docker': ('cajas', '#9b6be0'), 'profe': ('templo', '#f5b21d'), 'audit': ('bov', '#3f8fe0'), 'idiomas': ('caja', '#55b86f'), 'redes': ('gem', '#ff5d73'), 'seo': ('aguja', '#19b8a6'),
         'flujos': ('sierra', '#1fbf83'), 'ilustrador': ('esc', '#ff8038'), 'normas': ('templo', '#8c79d8'), 'nuevo': ('bov', '#6cc24a')}
JEWELS = ('#e0344f', '#2f6fe0', '#1faa6b', '#f5b21d', '#8d4fd8')
INK = (.07, .13, .22, 1)


def mix(a, b, k):
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def raw(color):
    return tuple(int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))


def turn(color, hue=0.0, light=0.0):
    h, l, s = colorsys.rgb_to_hls(*color)
    return colorsys.hls_to_rgb((h + hue) % 1, min(.95, max(.05, l + light)), s)


class Glass:
    """Un vidriero con su paleta: corta piezas y las une con junta clara."""

    def __init__(self, c, color, skin='vidriera', t=0.0, dark=False):
        self.c, self.base, self.skin, self.t, self.dark, self.n = c, raw(color), skin, t, dark, 0

    def tone(self, light):
        n, base = self.n, self.base
        wave = math.sin(n * 2.4)
        if self.skin == 'hielo':
            return mix(turn(base, 0, .1), (.87, .97, 1), .62 + .12 * wave)
        if self.skin == 'oro':
            return turn(raw(('#ffcf5a', '#f29a2e', '#ffe9a0')[n % 3]), 0, light * .7)
        if self.skin == 'noche':
            return mix(turn((.09, .12, .34), 0, light * .6), base, .16 + .1 * wave)
        if self.skin == 'roseton':
            return turn(raw(JEWELS[n % len(JEWELS)]), 0, light)
        if self.skin == 'mosaico':
            return turn(base, .5 if n % 3 == 1 else .08 * wave, light + (.12 if n % 2 else 0))
        if self.skin == 'opalo':
            return colorsys.hls_to_rgb((self.t * .07 + n * .11) % 1, .78 + light * .4, .75)
        return turn(base, .035 * wave, light + .05 * wave)

    def pane(self, points, light=0.0, alpha=.9, seam=1.1):
        """Una pieza: degradado de luz, junta blanca."""
        c = self.c
        color = self.tone(light)
        self.n += 1
        if self.dark:
            color = mix(color, (.04, .07, .16), .5)
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        c.new_path()
        for p in points:
            c.line_to(*p)
        c.close_path()
        g = cairo.LinearGradient(min(xs), min(ys), max(xs), max(ys))
        g.add_color_stop_rgba(0, *mix(color, (1, 1, 1), .36), alpha)
        g.add_color_stop_rgba(.55, *color, alpha)
        g.add_color_stop_rgba(1, *mix(color, (0, 0, 0), .16), alpha)
        c.set_source(g)
        c.fill_preserve()
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        c.set_source_rgba(1, 1, 1, .5 if self.dark else .86)
        c.set_line_width(seam)
        c.stroke()

    def rod(self, x, y, a, b, width=3.6):
        c = self.c
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.new_path()
        c.move_to(x, y)
        c.line_to(a, b)
        c.set_source_rgba(1, 1, 1, .8)
        c.set_line_width(width + 1.3)
        c.stroke_preserve()
        c.set_source_rgba(*mix(self.tone(-.1), (.05, .1, .2), .45 if not self.dark else .75), 1)
        c.set_line_width(width)
        c.stroke()

    def block(self, x, w, top, bottom, seam=.12):
        """Dos caras y tapa, como los edificios vistos en esquina."""
        m, k = x + w * .56, 3.4 * min(1, w / 22)
        mid = (top + bottom) / 2
        self.pane(((x, top), (m, top + k), (m, mid + k * .5), (x, mid)), seam)
        self.pane(((x, mid), (m, mid + k * .5), (m, bottom + k * .4), (x, bottom)), 0)
        self.pane(((m, top + k), (x + w, top), (x + w, bottom), (m, bottom + k * .4)), -.13)
        self.pane(((x, top), (x + w * .44, top - k), (x + w, top), (m, top + k)), .2)

    def fan(self, cx, base, w, h, slices=4):
        """Cúpula de gajos."""
        ring = [(cx + math.cos(math.pi - math.pi * i / slices) * w, base - math.sin(math.pi * i / slices) * h) for i in range(slices + 1)]
        for i in range(slices):
            a0, a1 = math.pi * i / slices, math.pi * (i + 1) / slices
            bow = [(cx + math.cos(math.pi - a0 - (a1 - a0) * j / 3) * w, base - math.sin(a0 + (a1 - a0) * j / 3) * h) for j in range(4)]
            self.pane((*bow, (cx + (ring[i + 1][0] - cx) * .12, base), (cx + (ring[i][0] - cx) * .12, base)), .14 - .28 * i / (slices - 1))

    def peak(self, x, w, base, h):
        m = x + w * .56
        self.pane(((x, base), (x + w * .48, base - h), (m, base + 2.4)), .12)
        self.pane(((m, base + 2.4), (x + w * .48, base - h), (x + w, base)), -.1)

    def shine(self, x, y, h):
        c = self.c
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.set_source_rgba(1, 1, 1, .2 if self.dark else .75)
        c.set_line_width(1.7)
        c.move_to(x, y)
        c.line_to(x - 1, y + h)
        c.stroke()


def oval(c, x, y, w, h, color):
    c.save()
    c.translate(x, y)
    c.scale(max(.01, w), max(.01, h))
    c.new_sub_path()
    c.arc(0, 0, 1, 0, 2 * math.pi)
    c.restore()
    c.set_source_rgba(*color)
    c.fill()


def glow(c, x, y, r, color, alpha=.7):
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    g.add_color_stop_rgba(0, *color, alpha)
    g.add_color_stop_rgba(1, *color, 0)
    c.set_source(g)
    c.arc(x, y, r, 0, 2 * math.pi)
    c.fill()


def eyes(c, who, t, y=-34, x=(-3, 7), dark=False):
    """Dos ventanas encendidas que miran."""
    asleep = who.state in ('duerme', 'cuenta') or (t + who.phase) % 3.9 < .13
    for e in x:
        if asleep:
            c.set_line_cap(cairo.LINE_CAP_ROUND)
            c.set_source_rgba(*INK)
            c.set_line_width(1.8)
            c.move_to(e - 2.2, y)
            c.line_to(e + 2.2, y)
            c.stroke()
        else:
            oval(c, e, y, 3.5, 4.6 if who.state != 'cae' else 5.4, (1, .96, .8, 1))
            oval(c, e + .8, y + .3, 2, 3, INK)
            oval(c, e + .1, y - 1, .8, .9, (1, 1, 1, 1))


def head(g, shape, t):
    """La miniatura del edificio, en el sitio de la cabeza (de -25 a -52)."""
    if shape == 'bov':
        g.block(-12, 24, -34, -25)
        g.fan(0, -33, 13, 17)
    elif shape == 'aguja':
        g.block(-12, 24, -41, -25)
        g.peak(-8, 16, -43, 15)
    elif shape == 'gem':
        g.pane(((-13, -39), (-3, -52), (1, -38)), .16)
        g.pane(((-3, -52), (13, -39), (1, -38)), .02)
        g.pane(((-13, -39), (1, -38), (-1, -24)), 0)
        g.pane(((1, -38), (13, -39), (-1, -24)), -.14)
    elif shape == 'templo':
        g.block(-12, 24, -38, -25)
        g.peak(-14, 28, -38, 13)
    elif shape == 'esc':
        g.block(-13, 26, -39, -25)
        g.block(-8, 16, -47, -41)
    elif shape == 'cil':
        g.block(-11, 22, -45, -25)
        oval(g.c, 0, -46, 11, 3.4, (*mix(g.tone(.2), (1, 1, 1), .3), .95))
    elif shape == 'faro':
        g.block(-10, 20, -43, -25)
        glow(g.c, 0, -49, 9, (1, .88, .5), .55 + .35 * math.sin(t * 2.4))
        g.fan(0, -45, 6, 7, 3)
    elif shape == 'sierra':
        g.block(-13, 26, -38, -25)
        for x in (-13, -4.5, 4):
            g.peak(x, 9, -39, 10)
    elif shape == 'fort':
        g.block(-13, 26, -40, -25)
        for x in (-13, -3.5, 6):
            g.block(x, 7, -46, -40)
    elif shape == 'gemelas':
        g.block(-13, 13, -49, -25)
        g.block(0, 13, -42, -25)
    elif shape == 'cajas':
        g.block(-13, 26, -38, -25)
        g.block(-9, 13, -48, -40)
    else:
        g.block(-13, 26, -44, -25)
    g.shine(-9.5, -39, 9)


def light(c, who, skin='vidriera'):
    """El vidrio no hace sombra: tiñe el suelo de su color."""
    color = raw(who.color)
    g = cairo.LinearGradient(-12, 0, 26, 0)
    g.add_color_stop_rgba(0, *color, .55)
    g.add_color_stop_rgba(.5, *turn(color, .12, .1), .34)
    g.add_color_stop_rgba(1, *turn(color, .3, .15), 0)
    c.set_source(g)
    c.move_to(-13, .4)
    c.line_to(12, .4)
    c.line_to(27, 3.6)
    c.line_to(-6, 3.6)
    c.close_path()
    c.fill()


def wings(c, who, t):
    """Para volar, dos alas de cristal en vez de mochila."""
    beat, color = math.sin(t * 26), raw(who.color)
    for k, tilt in ((0, -.5), (1, .05)):
        c.save()
        c.translate(-5, -20)
        c.rotate(tilt + beat * .34 + .2)
        c.move_to(0, 0)
        c.curve_to(-8, -10, -24, -11, -25, -3)
        c.curve_to(-24, 3, -9, 4, 0, 0)
        c.set_source_rgba(*turn(color, .1 + k * .1, .22), .5)
        c.fill_preserve()
        c.set_source_rgba(1, 1, 1, .9)
        c.set_line_width(1)
        c.stroke()
        c.move_to(0, 0)
        c.line_to(-20, -4)
        c.stroke()
        c.restore()


def lantern(c, t):
    """El farolillo del modo reserva."""
    k = .75 + .2 * math.sin(t * 7) * math.sin(t * 3.1)
    glow(c, 17, -11, 17, (1, .78, .36), .62 * k)
    c.set_source_rgba(1, 1, 1, .9)
    c.set_line_width(1.1)
    c.arc(17, -16.5, 2.6, math.pi, 2 * math.pi)
    c.stroke()
    c.rectangle(13.6, -16, 6.8, 9)
    c.set_source_rgba(1, .84, .42, .95)
    c.fill_preserve()
    c.set_source_rgba(1, 1, 1, .95)
    c.stroke()


def body(g, who, t, swing, arms, seated, waist=1.0):
    """Piernas, brazos y un torso de cuatro vidrios."""
    left, right = arms(who.state, t, swing)
    if who.state in seated:
        g.rod(-4, -9, 7, -6)
        g.rod(3, -8, 13, -5)
    else:
        kick = who.state == 'chuta' or (who.trick == 'chilena' and who.state == 'cae' and .25 < who.trick_t / who.trick_len < .6)
        g.rod(-4, -11, -4 + swing, -2)
        g.rod(4, -11, *((13, -6) if kick else (4 - swing, -2)))
    g.rod(-8, -20, *left, 3)
    g.rod(8, -20, *right, 3)
    a, b = 9 * waist, 7 * waist
    g.pane(((-a, -25), (0, -25), (1, -17), (-b - 1, -16)), .12)
    g.pane(((0, -25), (a, -25), (b + 1, -16), (1, -17)), -.02)
    g.pane(((-b - 1, -16), (1, -17), (0, -7), (-b, -9)), 0)
    g.pane(((1, -17), (b + 1, -16), (b, -9), (0, -7)), -.14)


def vecino(g, c, who, t, swing, arms, seated):
    body(g, who, t, swing, arms, seated)
    head(g, HOMES.get(who.home, ('caja',))[0], t)
    eyes(c, who, t, -33)


def pluma(g, c, who, t, swing, arms, seated):
    """Claude: un pájaro de plumas de vidrio."""
    if who.state not in seated:
        g.rod(-4, -9, -4 + swing * .7, -1, 2.2)
        g.rod(5, -9, 5 - swing * .7, -1, 2.2)
    flap = math.sin(t * 18) * .5 if who.state in ('cae', 'vuela', 'saluda', 'saluda2', 'choca', 'rie', 'baila', 'tira', 'agarrado') else math.sin(t * 3) * .05
    for k in range(3):                                   # cola
        c.save()
        c.translate(-9, -17)
        c.rotate(-.55 + k * .34 + math.sin(t * 4) * .06)
        g.pane(((0, -3), (-14, -5), (-20, 0), (-14, 3), (0, 3)), .08 - k * .08)
        c.restore()
    g.fan(0, -21, 15, 18, 5)
    g.pane(((-15, -21), (0, -21), (0, -5), (-10, -9)), .04)
    g.pane(((0, -21), (15, -21), (10, -9), (0, -5)), -.1)
    c.save()                                             # ala
    c.translate(-4, -22)
    c.rotate(flap)
    g.pane(((0, -4), (-11, 2), (-9, 12), (1, 6)), -.12)
    c.restore()
    g.pane(((0, -38), (-5, -50), (3, -45), (7, -52), (6, -38)), .1)
    eyes(c, who, t, -27, (3, 11))
    c.move_to(14, -26)
    c.line_to(23, -22.5)
    c.line_to(13.5, -20)
    c.close_path()
    c.set_source_rgba(1, .8, .35, 1)
    c.fill_preserve()
    c.set_source_rgba(1, 1, 1, .9)
    c.set_line_width(1)
    c.stroke()


def codex(g, c, who, t, swing, arms, seated):
    """ChatGPT: un prisma de seis caras con el cursor dentro."""
    body(g, who, t, swing, arms, seated)
    pts = [(math.cos(math.pi / 6 + i * math.pi / 3) * 15, -38 + math.sin(math.pi / 6 + i * math.pi / 3) * 14) for i in range(6)]
    for i in range(6):
        g.pane(((0, -38), pts[i], pts[(i + 1) % 6]), (-.12, -.05, .05, .16, .12, 0)[i])
    c.new_path()
    for i in range(6):
        a = math.pi / 6 + i * math.pi / 3
        c.line_to(math.cos(a) * 9.6, -38 + math.sin(a) * 8.8)
    c.close_path()
    c.set_source_rgba(.03, .12, .14, .9)
    c.fill()
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_source_rgba(.55, 1, .8, 1)
    c.set_line_width(1.9)
    if who.state in ('duerme', 'cuenta'):
        for x in (-5, 1.5):
            c.move_to(x, -37)
            c.line_to(x + 3.5, -37)
        c.stroke()
        return
    c.move_to(-5.5, -41.5)
    c.line_to(-1.5, -38)
    c.line_to(-5.5, -34.5)
    c.stroke()
    if t % 1 < .58:
        c.move_to(1.5, -34.5)
        c.line_to(6, -34.5)
        c.stroke()


def candil(g, c, who, t, swing, arms, seated):
    """La IA local: una casita con la luz dentro."""
    body(g, who, t, swing, arms, seated)
    glow(c, 0, -34, 22, (1, .8, .42), .42 + .12 * math.sin(t * 5))
    g.block(-12, 24, -38, -25)
    g.peak(-15, 30, -38, 14)
    k = 1 + .12 * math.sin(t * 9)
    c.move_to(1, -48 - 2 * k)
    c.curve_to(5, -44, 4.5, -40, 1, -40)
    c.curve_to(-2.5, -40, -3, -44, 1, -48 - 2 * k)
    c.set_source_rgba(1, .86, .45, 1)
    c.fill()
    eyes(c, who, t, -32)


def gato(g, c, who, t, swing, arms, seated):
    c.save()
    c.translate(-9, -11)
    c.rotate(-.5 + math.sin(t * 3) * .3)
    g.pane(((0, -2), (-12, -6), (-17, -13), (-14, -3), (0, 3)), -.06)
    c.restore()
    body(g, who, t, swing, arms, seated, 1.1)
    g.pane(((-12, -39), (-11, -52), (-2, -44)), .14)
    g.pane(((3, -44), (12, -52), (13, -39)), -.04)
    g.pane(((-12, -39), (0, -46), (0, -34), (-13, -32)), .12)
    g.pane(((0, -46), (13, -39), (13, -32), (0, -34)), 0)
    g.pane(((-13, -32), (0, -34), (0, -23), (-8, -25)), .02)
    g.pane(((0, -34), (13, -32), (9, -25), (0, -23)), -.12)
    eyes(c, who, t, -34, (-4, 6))
    oval(c, 1.4, -28, 1.8, 1.3, (1, .55, .66, 1))


def seta(g, c, who, t, swing, arms, seated):
    body(g, who, t, swing, arms, seated)
    g.block(-7, 14, -33, -25)
    eyes(c, who, t, -29, (-2.5, 4.5))
    g.fan(0, -34, 18, 17, 6)
    for x, y, r in ((-9, -40, 2), (1, -46, 2.4), (9, -39, 1.8)):
        oval(c, x, y, r, r, (1, 1, 1, .85))


def estrella(g, c, who, t, swing, arms, seated):
    body(g, who, t, swing, arms, seated)
    out = [(math.sin(i * math.pi / 5) * (17 if i % 2 == 0 else 8.4), -38 - math.cos(i * math.pi / 5) * (17 if i % 2 == 0 else 8.4)) for i in range(10)]
    for i in range(10):
        g.pane(((0, -38), out[i], out[(i + 1) % 10]), .16 if i % 2 else -.06, seam=.9)
    eyes(c, who, t, -38, (-3.5, 4.5))


KINDS = {'pluma': pluma, 'codex': codex, 'candil': candil, 'gato': gato, 'seta': seta, 'estrella': estrella}


def dweller(c, who, t, swing, arms, seated, dark=False):
    """Con los pies en (0, 0) y mirando a la derecha."""
    skin = who.skin
    g = Glass(c, who.color, skin, t, dark and who.kind != 'candil')
    KINDS.get(who.kind, vecino)(g, c, who, t, swing, arms, seated)
    if skin == 'noche':                                  # estrellas dentro del vidrio
        for i in range(6):
            x, y = math.sin(i * 2.1) * 8, -12 - i * 5.6
            oval(c, x, y, .9, .9, (1, 1, .85, .5 + .5 * math.sin(t * 2.5 + i * 1.7)))
    elif skin == 'oro':
        k = (t * .5) % 1
        oval(c, -10 + 20 * k, -44 + 26 * k, 1.5, 1.5, (1, 1, 1, math.sin(k * math.pi)))
    if dark and who.kind != 'candil' and who.state not in ('cae', 'vuela', 'lleva', 'saluda', 'agarrado'):
        lantern(c, t)


def ball(c, t, spin):
    """El balón, un cristal tallado."""
    g = Glass(c, '#f5f8ff', 'roseton', t)
    c.save()
    c.rotate(spin)
    for i in range(6):
        a, b = i * math.pi / 3, (i + 1) * math.pi / 3
        g.pane(((0, 0), (math.cos(a) * 9, math.sin(a) * 9), (math.cos(b) * 9, math.sin(b) * 9)), .1, seam=.9)
    c.restore()


def house(c, level, lit, t, eroded=0.0):
    """La casa que levantan entre todos: un piso de vidrio por nivel. Al envejecer va perdiendo piezas."""
    g = Glass(c, '#3f8fe0', 'mosaico', t, not lit and False)
    if level == 0:
        g.rod(0, 0, 0, -28, 2.6)
        g.pane(((-24, -46), (24, -46), (24, -28), (-24, -28)), .2)
        return
    floors, wide, y = min(level, 8), 66 - min(level, 8) * 3.5, 0.0
    lost = int(eroded * floors * 2)
    for i in range(floors):
        w, h = wide * (1 - i * .055), 13 if level < 6 else 15
        for k in range(3):
            g.base = raw(JEWELS[(i + k) % 5])
            g.skin = 'vidriera'
            if (i * 3 + k * 5) % (floors * 3) >= lost:
                g.pane(((-w / 2 + w * k / 3, y), (-w / 2 + w * (k + 1) / 3, y), (-w / 2 + w * (k + 1) / 3, y - h), (-w / 2 + w * k / 3, y - h)), .12 - k * .1, .78)
        if lit:
            glow(c, -w / 6 + (i % 3) * w / 6, y - h / 2, 8, (1, .86, .5), .6)
        y -= h
    g.base = raw('#ffc861')
    if eroded < .5:
        g.peak(-wide * .3, wide * .6, y, 18)


class Pose:
    """Un habitante quieto, para el vestuario."""
    state, trick, trick_t, trick_len, phase, home = 'quieto', '', 0.0, 1.0, 0, 'hq'

    def __init__(self, kind, color, skin='vidriera', home='hq'):
        self.kind, self.color, self.skin, self.home = kind, color, skin, home


def portrait(kind, color, skin, home='hq', size=96, t=1.2, dark=False, state='quieto'):
    """(bytes BGRA, lado) para pintarlo con Qt o guardarlo."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    c = cairo.Context(surface)
    c.translate(size / 2, size * .93)
    c.scale(size / 64, size / 64)
    who = Pose(kind, color, skin, home)
    who.state = state
    light(c, who)
    dweller(c, who, t, 0, lambda *_: ((-14, -12), (14, -12)), (), dark)
    surface.flush()
    return bytes(surface.get_data()), size


def strip(kind, color, skin, home='hq', size=144):
    """Tira de 12 dibujos en PNG para el móvil: 6 andando, 4 en el aire y 2 quieto (el segundo parpadea)."""
    import io
    wide = cairo.ImageSurface(cairo.FORMAT_ARGB32, size * 12, size)
    c = cairo.Context(wide)
    for k in range(12):
        c.save()
        c.rectangle(k * size, 0, size, size)
        c.clip()
        c.translate(k * size + size / 2, size * .93)
        c.scale(size / 64, size / 64)
        who = Pose(kind, color, skin, home)
        beat = math.sin(k / 6 * math.tau) if k < 6 else math.sin((k - 6) / 4 * math.tau) if k < 10 else 0
        who.state = 'anda' if k < 6 else 'cae' if k < 10 else 'quieto'
        if 6 <= k < 10:
            hands = ((-16, -27 + beat * 4), (16, -27 - beat * 4))
        else:
            hands = ((-14, -12 + beat * 3.5), (14, -12 - beat * 3.5))
            light(c, who)
            c.translate(0, -abs(beat) * 1.8)
        dweller(c, who, 1.2 if k != 11 else 0.02, beat * 5, lambda *_, h=hands: h, ())
        c.restore()
    out = io.BytesIO()
    wide.write_to_png(out)
    return out.getvalue()
