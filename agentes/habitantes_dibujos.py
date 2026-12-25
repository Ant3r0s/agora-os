"""Los objetos grandes de los habitantes: casita, ovni, trineo, portería y mesa del telediario. Origen: centro de la base."""
import math
import time

import habitantes_vidrio as vidrio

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
        vidrio.house(c, prop.level, prop.lit, t, getattr(prop, 'eroded', 0.0))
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
