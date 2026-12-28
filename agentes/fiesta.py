#!/usr/bin/python
"""Nochevieja: reloj, cuartos, doce campanadas con sus uvas y fuegos artificiales sobre tus ventanas.

fiesta.py            espera a la medianoche (Centro lo lanza a las 23:58 del 31 de diciembre)
fiesta.py --ensayo   lo mismo, empezando ya
"""
import math
import os
import random
import struct
import subprocess
import sys
import time
import wave
from pathlib import Path

R = Path(os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}'))
EVERY, QUARTERS = 3.0, (-24, -18, -12, -6)            # segundos respecto a la primera campanada
LAST, PARTY = 12 * EVERY, 50
W, H = 640, 420


def midnight(now=None):
    t = time.localtime(now or time.time())
    return time.mktime((t.tm_year + 1, 1, 1, 0, 0, 0, 0, 0, -1))


def bell(path, note, seconds=2.8, twice=False):
    """Una campana: parciales inarmónicos que se apagan a distinto ritmo."""
    rate, parts = 22050, ((.5, .5, 1.2), (1, 1, 1.6), (1.19, .6, 2.1), (1.5, .45, 2.6), (2, .5, 3), (2.74, .25, 4.5), (3.8, .15, 6))
    n = int(rate * seconds)
    data = [0.0] * n
    for start, pitch in ((0, note), *(((.45, note * .8),) if twice else ())):
        shift = int(start * rate)
        for k, much, fade in parts:
            w = 2 * math.pi * note * k / rate if pitch == note else 2 * math.pi * pitch * k / rate
            for i in range(n - shift):
                data[i + shift] += much * math.sin(w * i) * math.exp(-fade * i / rate)
    top = max(map(abs, data))
    with wave.open(str(path), 'wb') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(b''.join(struct.pack('<h', int(v / top * 21000)) for v in data))
    return path


def moment(t):
    """Qué toca en el segundo t: ('espera'|'cuartos'|'campanadas'|'fiesta'|'fin', campanadas dadas)."""
    if t < QUARTERS[0]:
        return 'espera', 0
    if t < 0:
        return 'cuartos', 0
    if t < LAST:
        return 'campanadas', int(t // EVERY) + 1
    return ('fiesta' if t < LAST + PARTY else 'fin'), 12


class Rockets:
    def __init__(self):
        self.sparks, self.next = [], 0.0

    def step(self, dt, t):
        if t > self.next:
            self.next = t + random.uniform(.35, .9)
            x, y, tint = random.uniform(60, W - 60), random.uniform(50, H * .5), random.choice(((1, .8, .3), (1, .4, .4), (.5, .9, 1), (.7, 1, .5), (.95, .6, 1)))
            for i in range(26):
                a, v = i / 26 * 2 * math.pi, random.uniform(70, 125)
                self.sparks.append([x, y, math.cos(a) * v, math.sin(a) * v, 1.5, tint])
        for s in self.sparks:
            s[0] += s[2] * dt
            s[1] += s[3] * dt
            s[2] *= 1 - 1.1 * dt
            s[3] = s[3] * (1 - 1.1 * dt) + 60 * dt
            s[4] -= dt
        self.sparks = [s for s in self.sparks if s[4] > 0][-260:]


def paint(c, t, rockets, year):
    import cairo
    phase, struck = moment(t)

    def say(text, y, size, color=(1, 1, 1)):
        c.select_font_face('Noto Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        c.set_font_size(size)
        wide = c.text_extents(text).width
        c.move_to((W - wide) / 2, y)
        c.text_path(text)
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        c.set_source_rgba(.05, .1, .25, .85)
        c.set_line_width(size * .2)
        c.stroke_preserve()
        c.set_source_rgb(*color)
        c.fill()
    for x, y, _, _, left, tint in rockets.sparks:
        c.arc(x, y, 1.6 + left, 0, 7)
        c.set_source_rgba(*tint, min(1, left))
        c.fill()
    if phase == 'fiesta':
        say(f'¡Feliz {year}!', 190, 64 + math.sin(t * 5) * 3, (1, .86, .35))
        return
    x, y, r = W / 2, 150, 92                            # el reloj
    c.arc(x, y, r + 10, 0, 7)
    c.set_source_rgba(.35, .22, .12, .96)
    c.fill()
    c.arc(x, y, r, 0, 7)
    c.set_source_rgb(1, .98, .9)
    c.fill()
    for i in range(12):
        a = i * math.pi / 6
        c.set_line_width(5 if i % 3 == 0 else 2.5)
        c.move_to(x + math.sin(a) * r * .84, y - math.cos(a) * r * .84)
        c.line_to(x + math.sin(a) * r * .95, y - math.cos(a) * r * .95)
        c.set_source_rgb(.2, .2, .25)
        c.stroke()
    left = max(0, -t)
    for turn, long, thick in ((-left / 43200, .5, 7), (-left / 3600, .74, 5), (-left / 60 if t < 0 else 0, .8, 2)):
        a = turn * 2 * math.pi
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.set_line_width(thick)
        c.move_to(x, y)
        c.line_to(x + math.sin(a) * r * long, y - math.cos(a) * r * long)
        c.set_source_rgb(*((.78, .2, .17) if thick == 2 else (.2, .2, .25)))
        c.stroke()
    say(f'Faltan {int(left // 60)}:{int(left % 60):02d}' if phase == 'espera' else '¡Los cuartos! Todavía no…' if phase == 'cuartos' else f'{struck}', 296, 24 if phase != 'campanadas' else 34, (1, .86, .35) if phase == 'campanadas' else (1, 1, 1))
    for i in range(12):                                # las uvas
        gone = i < struck
        gx, gy = W / 2 - 209 + i * 38, 340
        c.arc(gx, gy, 15, 0, 7)
        c.set_source_rgba(.55, .78, .3, .22 if gone else 1)
        c.fill_preserve()
        c.set_source_rgba(.25, .42, .12, .4 if gone else 1)
        c.set_line_width(1.6)
        c.stroke()
        if not gone:
            c.arc(gx - 5, gy - 5, 3.6, 0, 7)
            c.set_source_rgba(1, 1, 1, .65)
            c.fill()


def main(rehearsal=False):
    os.environ.setdefault('GDK_BACKEND', 'wayland')
    import cairo
    import gi
    gi.require_version('Gtk', '3.0')
    gi.require_version('Gdk', '3.0')
    from gi.repository import Gdk, GLib, Gtk
    from globo import clear, move_to, surface
    zero = time.time() + 32 if rehearsal else midnight()
    year = time.localtime(zero + 3600).tm_year if not rehearsal else time.localtime().tm_year + 1
    big, small = bell(R / 'nimbo-campana.wav', 196), bell(R / 'nimbo-cuarto.wav', 392, 1.8, True)
    display, views, rockets = Gdk.Display.get_default(), [], Rockets()
    done, last = set(), [time.monotonic()]

    def draw(_, c):
        clear(None, c)
        paint(c, time.time() - zero, rockets, year)
        return True
    for i in range(display.get_n_monitors()):
        m = display.get_monitor(i)
        g = m.get_geometry()
        w = surface(m, 'nimbo-fiesta', W, H)
        w.connect('draw', draw)
        move_to(w, (g.width - W) / 2, 40)
        w.show_all()
        w.input_shape_combine_region(cairo.Region())
        views.append(w)

    def tick():
        now, t = time.monotonic(), time.time() - zero
        dt, last[0] = min(.1, now - last[0]), now
        for at in (*QUARTERS, *(i * EVERY for i in range(12))):
            if at <= t < at + 1 and at not in done:
                done.add(at)
                try:
                    subprocess.Popen(['pw-play', str(small if at < 0 else big)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                except OSError:
                    pass                               # sin sonido, pero con uvas
        phase = moment(t)[0]
        if phase == 'fin':
            Gtk.main_quit()
            return False
        if phase == 'fiesta':
            rockets.step(dt, now)
        for w in views:
            w.queue_draw()
        return True
    GLib.timeout_add(50, tick)
    Gtk.main()


if __name__ == '__main__':
    main('--ensayo' in sys.argv)
