"""Los objetos grandes de los habitantes: casita, ovni, trineo, portería y mesa del telediario. Origen: centro de la base."""
import math
import time

import cairo


def rgb(color, alpha=1.0):
    return [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)] + [alpha]


def shape(c, points, color, edge=None, width=1.6):
    c.new_path()
    for x, y in points:
        c.line_to(x, y)
    c.close_path()
    c.set_source_rgba(*rgb(color))
    if edge:
        c.fill_preserve()
        c.set_source_rgba(*rgb(edge))
        c.set_line_width(width)
        c.stroke()
    else:
        c.fill()


def rect(c, x, y, w, h, color, edge=None):
    shape(c, ((x, y), (x + w, y), (x + w, y + h), (x, y + h)), color, edge)


def oval(c, x, y, w, h, color, alpha=1.0):
    c.save()
    c.translate(x, y)
    c.scale(max(.01, w), max(.01, h))
    c.arc(0, 0, 1, 0, 2 * math.pi)
    c.restore()
    c.set_source_rgba(*rgb(color, alpha))
    c.fill()


def line(c, x, y, a, b, width, color):
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_source_rgba(*rgb(color))
    c.set_line_width(width)
    c.move_to(x, y)
    c.line_to(a, b)
    c.stroke()


def words(c, text, x, y, size, color):
    c.select_font_face('Noto Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(size)
    wide = c.text_extents(text).width
    c.move_to(x - wide / 2, y)
    c.set_source_rgba(*rgb(color))
    c.show_text(text)


def window(c, x, y, w, h, lit):
    if lit:
        oval(c, x + w / 2, y + h / 2, w * 1.3, h * 1.3, '#ffd96b', .28)
    rect(c, x, y, w, h, '#ffe48f' if lit else '#a9cbe3', '#5b4636')
    line(c, x + w / 2, y, x + w / 2, y + h, 1.2, '#5b4636')
    line(c, x, y + h / 2, x + w, y + h / 2, 1.2, '#5b4636')


def smoke(c, x, y, t):
    for i in range(3):
        f = (t * .22 + i / 3) % 1
        oval(c, x + math.sin(f * 5 + i) * 4, y - f * 24, 2.5 + f * 4, 2.5 + f * 4, '#ffffff', .75 * (1 - f))


TOWER = {6: (48, 72), 7: (48, 104), 8: (44, 150)}      # nivel -> (ancho, alto) del bloque/rascacielos


def erode(c, level, eroded, t):
    """Grietas, desconchones y cascotes cuando la casa se va desgastando (eroded 0..1)."""
    if eroded <= 0.02 or level < 1:
        return
    if level >= 6:
        w, hgt = TOWER[level]
        top, half = -hgt, w / 2
    else:
        top = -(56 if level >= 5 else 44 if level >= 3 else 34 if level >= 2 else 46)
        half = 40 if level >= 3 else 34
    # grietas que van apareciendo
    grietas = [((-12, -2), (-6, top * .5), (-14, top * .8)), ((14, -2), (8, top * .45), (16, top * .75)),
               ((-2, top * .9), (4, top * .6), (-3, top * .3))]
    n = int(round(eroded * len(grietas)))
    for g in grietas[:n]:
        c.new_path()
        c.move_to(*g[0])
        for pt in g[1:]:
            c.line_to(*pt)
        c.set_source_rgba(.18, .12, .08, min(.8, eroded + .2))
        c.set_line_width(1.4)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.stroke()
    # desconchones (manchas)
    import random as _r
    rng = _r.Random(level * 7)
    for _ in range(int(eroded * 7)):
        x, y = rng.uniform(-half, half), rng.uniform(top, -4)
        oval(c, x, y, rng.uniform(2, 5), rng.uniform(2, 5), '#6b5540', .35 * eroded + .1)
    # cascotes en el suelo
    for i in range(int(eroded * 6)):
        x = -half + i * (2 * half / 6) + rng.uniform(-3, 3)
        oval(c, x, -1.5, rng.uniform(2, 4), rng.uniform(1.5, 2.5), '#8a6f52', .6)
    # musgo/sombra general que apaga la casa
    if eroded > .5:
        oval(c, 0, top * .5, half, -top * .55, '#3a4a30', .12 * (eroded - .5) * 2)


def tower(c, level, lit, t):
    """Bloque de pisos (6), torre (7) y rascacielos (8): un edificio con rejilla de ventanas."""
    w, h = TOWER[level]
    floors = {6: 4, 7: 6, 8: 9}[level]
    oval(c, 0, -1, w * .8, 4, '#1a2a4a', .2)
    body = '#c6d0dc' if level >= 8 else '#d9cbac'
    rect(c, -w / 2, -h, w, h, body, '#566475')
    fh = (h - 10) / floors
    for fl in range(floors):
        for col in (-1, 0, 1):
            wx, wy = col * (w / 3.3) - 4.5, -h + 7 + fl * fh
            on = lit and (fl * 3 + col) % 4 != 0
            rect(c, wx, wy, 9, min(9, fh - 4), '#ffe48f' if on else '#8fb7d6', '#566475')
    rect(c, -w / 2 - 3, -h - 5, w + 6, 6, '#9aa6b2' if level >= 8 else '#b5533c', '#566475')
    if level >= 7:                                       # depósito/caja de escalera en la azotea
        rect(c, -8, -h - 14, 16, 9, body, '#566475')
    if level >= 8:                                       # antena con luz roja parpadeante
        line(c, 0, -h - 5, 0, -h - 30, 2, '#7a8794')
        if int(t * 1.6) % 2 == 0:
            oval(c, 0, -h - 31, 4.5, 4.5, '#e8574a', .5)
        oval(c, 0, -h - 31, 2.4, 2.4, '#e8574a')


def house(c, level, lit, t, eroded=0.0):
    oval(c, 0, -1, 58, 4, '#1a2a4a', .16)
    if level >= 6:
        tower(c, level, lit, t)
        erode(c, level, eroded, t)
        return
    if level == 0:
        line(c, 0, 0, 0, -30, 4, '#8a5a33')
        rect(c, -27, -50, 54, 22, '#fff8e2', '#8a5a33')
        words(c, 'SE VENDE', 0, -35.5, 9.5, '#7a4a24')
        return
    if level == 1:
        shape(c, ((-40, 0), (0, -46), (40, 0)), '#f08a4b', '#8c4a22')
        shape(c, ((-11, 0), (0, -26), (11, 0)), '#ffd96b' if lit else '#5b3322')
        line(c, 0, -46, 0, -56, 1.6, '#5b4636')
        shape(c, ((0, -56), (11, -52), (0, -48)), '#4881ad')
        return
    big = level >= 3
    w, h = (76, 44) if big else (60, 34)
    rect(c, -w / 2, -h, w, h, '#fbe9cf' if big else '#c98f5a', '#5b4636')
    if not big:
        for i in range(1, 4):
            line(c, -w / 2 + 1, -h * i / 4, w / 2 - 1, -h * i / 4, 1, '#9a6538')
    if big:
        rect(c, 20, -h - 34, 9, 22, '#b5533c', '#5b4636')
        smoke(c, 24.5, -h - 38, t)
    shape(c, ((-w / 2 - 8, -h), (0, -h - (32 if big else 25)), (w / 2 + 8, -h)), '#c9493d' if big else '#7a4a24', '#5b2a22')
    rect(c, -8, -24, 16, 24, '#7a4a24', '#4a2c18')
    oval(c, 4, -12, 1.4, 1.4, '#ffd96b')
    window(c, -w / 2 + 6, -h + 9, 15, 14, lit)
    window(c, w / 2 - 21, -h + 9, 15, 14, lit)
    if level >= 5:
        rect(c, 38, -76, 20, 76, '#f3dcb8', '#5b4636')
        shape(c, ((34, -76), (48, -100), (62, -76)), '#4881ad', '#2c4f6c')
        window(c, 42, -68, 12, 13, lit)
    if level >= 4:
        for i, x in enumerate((-60, -52, -44)):
            line(c, x, 0, x, -13, 3, '#fdfdfd')
            oval(c, x + 4, -4, 3, 3, ('#e8574a', '#f2c23e', '#c977d6')[i])
        line(c, -62, -8, -40, -8, 2, '#fdfdfd')
        oval(c, -51, -16, 0.1, 0.1, '#ffffff')
    erode(c, level, eroded, t)


def ufo(c, beam, t):
    """El platillo va arriba y la luz cae hasta el borde de abajo."""
    top = -92 + math.sin(t * 3) * 1.5
    if beam:
        glow = cairo.LinearGradient(0, top + 10, 0, 0)
        glow.add_color_stop_rgba(0, .75, 1, .55, .75)
        glow.add_color_stop_rgba(1, .75, 1, .55, .12)
        c.new_path()
        for x, y in ((-14, top + 10), (14, top + 10), (36, 0), (-36, 0)):
            c.line_to(x, y)
        c.close_path()
        c.set_source(glow)
        c.fill()
    oval(c, 0, top - 8, 19, 17, '#a8e6ff', .85)
    oval(c, 0, top - 9, 6, 7, '#6fbf5b')
    for x in (-2.6, 2.6):
        oval(c, x, top - 10, 1.6, 2.4, '#12301a')
    oval(c, 0, top + 3, 46, 12, '#8b98ab')
    oval(c, 0, top, 44, 9.5, '#c4cedb')
    for i in range(6):
        oval(c, -34 + i * 13.6, top + 4 + math.sin(i * 1.25) * 1.5, 3, 3, ('#ffd34d', '#ff6f61', '#6fe08a')[(i + int(t * 5)) % 3])


def sleigh(c, t):
    bob = math.sin(t * 4) * 2
    c.scale(.9, .9)
    c.translate(-13, -36 + bob)
    for i, x in enumerate((44, 66)):                    # renos, delante
        k = math.sin(t * 13 + i * 1.6) * 5
        for f in (-6, 5):
            line(c, x + f, 6, x + f + (k if f > 0 else -k), 17, 2.6, '#7a4a24')
        oval(c, x, 2, 11, 6, '#9a6538')
        line(c, x + 8, -1, x + 13, -10, 4, '#9a6538')
        oval(c, x + 15, -11, 5.5, 4, '#9a6538')
        for a in (-3, 3):
            line(c, x + 12, -14, x + 11 + a, -22, 1.6, '#5b3a1e')
            line(c, x + 11 + a * .7, -18, x + 14 + a, -20, 1.4, '#5b3a1e')
        oval(c, x + 20.5, -10.5, 2.2, 2.2, '#e8372c' if i else '#3a2412')
    line(c, 6, 2, 56, 0, 1.4, '#c9a94e')
    c.move_to(-58, 17)
    c.curve_to(-30, 21, -4, 21, 8, 17)
    c.curve_to(15, 13, 13, 6, 8, 6)
    c.set_line_width(3)
    c.set_source_rgba(*rgb('#c9a94e'))
    c.stroke()
    shape(c, ((-56, -10), (-48, 11), (0, 11), (7, -4), (-14, -4), (-20, 1), (-44, 1)), '#c8322b', '#7d1a16')
    oval(c, -40, -8, 14, 13, '#9a6538')
    rect(c, -49, -25, 10, 10, '#4d9d6b', '#2c6a44')
    rect(c, -39, -28, 9, 13, '#4881ad', '#2c4f6c')
    oval(c, -14, -8, 10, 11, '#d8453e')                # Papá Noel
    oval(c, -12, -22, 6.5, 6.5, '#f6cfae')
    oval(c, -11, -18, 7.5, 6, '#ffffff')
    shape(c, ((-19, -25), (-12, -40), (-5, -25)), '#d8453e')
    rect(c, -20, -27.5, 16, 4, '#ffffff')
    oval(c, -12, -40, 2.8, 2.8, '#ffffff')
    oval(c, -9.5, -23, 1, 1.4, '#243d55')
    line(c, -8, -9, 2, -14 + math.sin(t * 8) * 4, 4, '#d8453e')


def goal(c, right):
    if right:
        c.scale(-1, 1)
    c.set_line_width(.8)
    c.set_source_rgba(1, 1, 1, .8)
    for i in range(7):
        c.move_to(-38, -78 + i * 13)
        c.line_to(-6, -78 + i * 13)
        c.move_to(-38 + i * 5.4, -78)
        c.line_to(-38 + i * 5.4, 0)
    c.stroke()
    for a in ((-38, 0, -38, -78), (-38, -78, -6, -78), (-6, -78, -6, 0)):
        line(c, *a, 4, '#33475a')
        line(c, *a, 2.4, '#ffffff')


def desk(c):
    shape(c, ((-35, 0), (-37, -20), (37, -20), (35, 0)), '#2f6f9f', '#1d4a6d')
    rect(c, -38, -23, 76, 5, '#e6f1f9', '#1d4a6d')
    words(c, 'ÁGORA TV', 0, -6.5, 9, '#ffffff')
    line(c, 24, -23, 20, -31, 1.8, '#243d55')
    oval(c, 19.5, -32, 2.6, 2.6, '#243d55')


def draw(c, prop, t=None):
    t = time.monotonic() if t is None else t
    if prop.kind == 'casa':
        house(c, prop.level, prop.lit, t, getattr(prop, 'eroded', 0.0))
    elif prop.kind == 'ovni':
        ufo(c, prop.beam, t)
    elif prop.kind == 'trineo':
        sleigh(c, t)
    elif prop.kind == 'porteria':
        goal(c, prop.lit)
    elif prop.kind == 'mesa':
        desk(c)
    else:
        return False
    return True
