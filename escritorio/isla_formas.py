"""Las formas de la isla: vidrios, cantos redondos y el trozo de vidriera de cada cosa."""
import math


def rgb(color, light=0.0):
    r, g, b = (int(color[k:k + 2], 16) / 255 for k in (1, 3, 5))
    return tuple(c + (1 - c) * light if light >= 0 else c * (1 + light) for c in (r, g, b))


def rounded(c, x, y, w, h, r):
    r = max(0, min(r, w / 2, h / 2))
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    c.close_path()


def spring(t):
    t = min(1, max(0, t))
    return 1 + 1.9 * (t - 1) ** 3 + .9 * (t - 1) ** 2


def leaded(c, x, y, s, color, alpha=1):
    """El trozo de vidriera de cada aviso: cinco vidrios del color de su programa, con su plomo."""
    c.save()
    rounded(c, x, y, s, s, s * .3)
    c.clip()
    m = (x + s * .46, y + s * .56)
    edge = [(x, y), (x + s * .62, y), (x + s, y + s * .3), (x + s, y + s), (x + s * .3, y + s), (x, y + s * .7)]
    for k, light in enumerate((.42, .2, 0, -.18, .1, .3)):
        c.move_to(*m)
        c.line_to(*edge[k])
        c.line_to(*edge[(k + 1) % 6])
        c.close_path()
        c.set_source_rgba(*rgb(color, light), alpha)
        c.fill_preserve()
        c.set_source_rgba(1, 1, 1, .8 * alpha)
        c.set_line_width(1.1)
        c.stroke()
    c.restore()
