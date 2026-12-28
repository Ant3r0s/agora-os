"""El volumen y el brillo de las teclas, en la isla: antes los enseñaba el escritorio de KDE en su propia ventana.

Quien los cambia (los atajos de sonido, la energía) sigue llamando a org.kde.osdService; aquí se le escucha con ese mismo nombre (concha.py)."""
import math
import time

import cairo
import gi

gi.require_version('PangoCairo', '1.0')
from gi.repository import PangoCairo  # noqa: E402

from isla_formas import rgb, rounded, spring  # noqa: E402

STAY = 1.7
WIDE = 268
# (método, firma): lo que se oye
SAID = (('volumeChanged', 'i'), ('volumeChanged', 'ii'), ('microphoneVolumeChanged', 'i'), ('screenBrightnessChanged', 'issi(iiii)'), ('brightnessChanged', 'i'), ('keyboardBrightnessChanged', 'i'),
        ('mediaPlayerVolumeChanged', 'iss'), ('kbdLayoutChanged', 's'), ('virtualDesktopChanged', 's'), ('touchpadEnabledChanged', 'b'), ('wifiEnabledChanged', 'b'), ('bluetoothEnabledChanged', 'b'),
        ('wwanEnabledChanged', 'b'), ('virtualKeyboardEnabledChanged', 'b'), ('powerManagementInhibitedChanged', 'b'), ('powerProfileChanged', 's'), ('showText', 'ss'), ('hide', ''))
TONE = {'volumen': '#25c0c8', 'micro': '#f5a11d', 'sol': '#ffc43d', 'teclas': '#9b6be0', 'texto': '#4f9fe6'}
YES_NO = {'touchpadEnabledChanged': 'Panel táctil', 'wifiEnabledChanged': 'Wifi', 'bluetoothEnabledChanged': 'Bluetooth', 'wwanEnabledChanged': 'Datos móviles', 'virtualKeyboardEnabledChanged': 'Teclado en pantalla',
          'powerManagementInhibitedChanged': 'Pantalla siempre encendida'}
PROFILE = {'power-saver': 'Ahorro', 'balanced': 'Equilibrado', 'performance': 'Rendimiento'}


def xml():
    """La cara del servicio, con los nombres de KDE."""
    def pieces(sign):
        out, k = [], 0
        while k < len(sign):
            end = sign.index(')', k) + 1 if sign[k] == '(' else k + 1
            out.append(sign[k:end])
            k = end
        return out
    rows = ''.join(f'<method name="{name}">' + ''.join(f'<arg type="{p}" direction="in"/>' for p in pieces(sign)) + '</method>' for name, sign in SAID)
    return f'<node><interface name="org.kde.osdService">{rows}<signal name="osdProgress"><arg type="s"/><arg type="i"/><arg type="i"/><arg type="s"/></signal><signal name="osdText"><arg type="s"/><arg type="s"/></signal></interface></node>'


def read(name, args):
    """{dibujo, nivel de 0 a 1 o None, tope, texto} de lo que dicen; None si es callarse."""
    def level(kind, value, most=100, text=''):
        value = max(0, int(value))
        return {'kind': kind, 'level': value / 100, 'most': max(100, int(most or 100)) / 100, 'text': text}
    if name == 'volumeChanged':
        return level('volumen', args[0], args[1] if len(args) > 1 else 100)
    if name == 'microphoneVolumeChanged':
        return level('micro', args[0])
    if name == 'screenBrightnessChanged':
        return level('sol', args[0], text=str(args[2])[:28])
    if name == 'brightnessChanged':
        return level('sol', args[0])
    if name == 'keyboardBrightnessChanged':
        return level('teclas', args[0])
    if name == 'mediaPlayerVolumeChanged':
        return level('volumen', args[0], text=str(args[1])[:28])
    if name in YES_NO:
        return {'kind': 'texto', 'level': None, 'most': 1, 'text': YES_NO[name] + (': sí' if args[0] else ': no')}
    if name in ('kbdLayoutChanged', 'powerProfileChanged', 'virtualDesktopChanged'):
        return {'kind': 'texto', 'level': None, 'most': 1, 'text': PROFILE.get(str(args[0]), str(args[0]))[:46]}
    if name == 'showText':
        return {'kind': 'texto', 'level': None, 'most': 1, 'text': str(args[1])[:46]}
    return None


class Nivel:
    """Lo que se enseña ahora. Si la tecla sigue pulsada no vuelve a salir: solo se mueve."""

    def __init__(self):
        self.now, self.born, self.last, self.shown = None, 0, 0, 0.0

    def hear(self, name, args):
        said = read(name, args)
        now = time.monotonic()
        if said is None:
            self.last = min(self.last, now - STAY)
            return
        if not self.alive(now):
            self.born, self.shown = now, said['level'] or 0
        elif not self.now or self.now['kind'] != said['kind'] or self.now['level'] is None:
            self.shown = said['level'] or 0
        self.now, self.last = said, now

    def alive(self, now=None):
        now = now or time.monotonic()
        return bool(self.now) and now - self.last < STAY + .22

    def size(self, now, still=False):
        """De 0 a 1: cuánto ha salido."""
        if not self.alive(now):
            return 0.0
        if still:
            return 1.0
        gone = now - self.last - STAY
        return max(0.0, 1 - gone / .2) if gone > 0 else max(.01, spring((now - self.born) / .28))

    def draw(self, isla, c, mid, y, h, now):
        """La cápsula con el dibujo, la vidriera que se llena y el número."""
        d, grown = self.now, self.size(now, isla.still)
        tone = TONE[d['kind']]
        words = isla.text(c, d['text'], 13, True, 170 if d['level'] is not None else 300) if d['text'] else None
        long = words.get_pixel_size()[0] if words else 0
        bar = d['level'] is not None
        room = min(WIDE - 94, 370 - 94 - (long + 12 if words else 0))      # con letrero, la vidriera es más corta
        high = h + 6
        wide = 44 + (long + 12 if words else 0) + (room + 50 if bar else 6)
        w = high + (wide - high) * min(1.04, grown)
        x = mid - w / 2
        isla.glass(c, x, y, w, high, high / 2, tone, min(1, grown * 1.6))
        if grown < .55:
            return y + high + 8
        c.save()
        rounded(c, x, y, w, high, high / 2)
        c.clip()
        c.push_group()
        left, line = mid - wide / 2, y + high / 2
        self.sign(c, left + 21, line, d, isla.ink(), tone)
        at = left + 40
        if words:
            c.move_to(at, line - words.get_pixel_size()[1] / 2)
            c.set_source_rgb(*isla.ink())
            PangoCairo.show_layout(c, words)
            at += long + 12
        if bar:
            self.shown += (d['level'] - self.shown) * (1 if isla.still else .35)
            self.gauge(c, at, line - 5, room, 10, d, tone, isla.dark)
            number = isla.text(c, f"{round(d['level'] * 100)}", 13, True, 40)
            c.move_to(left + wide - 16 - number.get_pixel_size()[0], line - number.get_pixel_size()[1] / 2)
            c.set_source_rgb(*isla.ink())
            PangoCairo.show_layout(c, number)
        c.pop_group_to_source()
        c.paint_with_alpha(min(1, (grown - .55) / .3))
        c.restore()
        return y + high + 8

    def gauge(self, c, x, y, w, h, d, tone, dark):
        """Diez vidrios con su plomo que se encienden de izquierda a derecha."""
        most, lit = d['most'], w * min(1, self.shown / d['most'])
        for part in (0, 1):
            c.save()
            rounded(c, x, y, w, h, h / 2)
            c.clip()
            if part:
                c.rectangle(x, y, lit, h)
                c.clip()
            for k in range(10):
                lean = 3 if k else 0
                a, b = x + w * k / 10, x + w * (k + 1) / 10
                c.move_to(a + lean, y)
                c.line_to(b + 3, y)
                c.line_to(b - 3, y + h)
                c.line_to(a - lean, y + h)
                c.close_path()
                over = most > 1 and (k + .5) / 10 * most > 1            # por encima del 100 %: forzado
                c.set_source_rgba(*(rgb('#ee4f6b' if over else tone, (.28, .08, .2, 0)[k % 4]) if part else ((1, 1, 1) if dark else (.05, .2, .27))), 1 if part else .13)
                c.fill_preserve()
                c.set_source_rgba(1, 1, 1, .6 if part else .16)
                c.set_line_width(1)
                c.stroke()
            c.restore()

    def sign(self, c, x, y, d, ink, tone):
        c.set_source_rgb(*ink)
        c.set_line_width(1.8)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        kind, level = d['kind'], d['level'] or 0
        if kind == 'volumen':
            c.move_to(x - 8, y - 2.6)
            for px, py in ((-5, -2.6), (-1, -6.4), (-1, 6.4), (-5, 2.6), (-8, 2.6)):
                c.line_to(x + px, y + py)
            c.close_path()
            c.fill()
            if not level:
                for s in (1, -1):
                    c.move_to(x + 3, y - 3 * s)
                    c.line_to(x + 9, y + 3 * s)
                c.stroke()
            for k, least in enumerate((.01, .34, .67)):
                if level >= least:
                    c.arc(x - 1, y, 4 + 3.3 * k, -.75, .75)
                    c.stroke()
        elif kind == 'micro':
            rounded(c, x - 3, y - 8, 6, 10, 3)
            c.fill()
            c.arc(x, y - 1, 5.8, .1, math.pi - .1)
            c.move_to(x, y + 5)
            c.line_to(x, y + 8)
            c.stroke()
            if not level:
                c.move_to(x - 7, y - 7)
                c.line_to(x + 7, y + 7)
                c.stroke()
        elif kind == 'sol':
            c.arc(x, y, 3.8, 0, 6.2832)
            c.fill()
            for k in range(8):
                a = k * math.pi / 4
                c.move_to(x + 6.3 * math.cos(a), y + 6.3 * math.sin(a))
                far = 7 + 2.2 * level
                c.line_to(x + far * math.cos(a), y + far * math.sin(a))
            c.stroke()
        elif kind == 'teclas':
            rounded(c, x - 9, y - 5.5, 18, 11, 3)
            c.stroke()
            for px, py in ((-5, -1.8), (-1.6, -1.8), (1.8, -1.8), (5.2, -1.8)):
                c.arc(x + px, y + py, 1, 0, 6.2832)
                c.fill()
            c.move_to(x - 4, y + 2.2)
            c.line_to(x + 4, y + 2.2)
            c.stroke()
        else:
            c.arc(x, y, 4.2, 0, 6.2832)
            c.set_source_rgb(*rgb(tone, .1))
            c.fill()
