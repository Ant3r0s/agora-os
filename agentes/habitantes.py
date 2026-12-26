#!/usr/bin/python
"""Los habitantes de la ciudad, sobre tus ventanas de verdad. Cada uno es una superficie pequeña de layer-shell.

Se apagan solos con vídeo a pantalla completa, en el modo Ahorro y con la sesión bloqueada.
"""
import json
import math
import os
import re
import struct
import subprocess
import sys
import time
from pathlib import Path

import cairo
import gi

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('GtkLayerShell', '0.1')
gi.require_version('PangoCairo', '1.0')
from gi.repository import Gdk, Gio, GLib, Gtk, GtkLayerShell, Pango, PangoCairo  # noqa: E402

import nimbo_agente  # noqa: E402
import nimbo_foco  # noqa: E402
import habitantes_dibujos as dibujos  # noqa: E402
import habitantes_musica as musica  # noqa: E402
import habitantes_vidrio as vidrio  # noqa: E402
import nimbo_vestuario as vestuario  # noqa: E402
import nimbo_juegos as juegos  # noqa: E402
import nimbo_liga as liga  # noqa: E402
import nimbo_telediario as telediario  # noqa: E402
import nimbo_routing  # noqa: E402
import workspace  # noqa: E402
from globo import clear, move_to, surface  # noqa: E402
from habitantes_mundo import FOOT, SCALE, SIZE, Dweller, cast, ledges, walls  # noqa: E402
from habitantes_vida import ALONE, Errand, Fans, Life, News, Prop, Race, Versus  # noqa: E402

HERE = Path(__file__).parent
BUBBLE = 250                                               # ancho máximo del bocadillo (la caja se ajusta al texto)
BUBH = 108                                                 # alto de la superficie: deja sitio para 3-4 líneas
ORDER = juegos.R / 'nimbo-orden-habitantes.json'          # lo que pide Centro: jugar
SONG = juegos.R / 'nimbo-color' / 'musica.json'            # lo que suena en Música, contado por la isla
CITY = juegos.R / 'nimbo-ciudad.json'                      # lo que cuenta Ágora: puertas de los edificios, repisas, entregas y si no hay cuota
ORACLE = ('Sí, pero mañana.', 'Ni se te ocurra.', 'Los píxeles dicen que sí.', 'Pregunta otra vez cuando hayas comido.', 'Claramente sí.', 'Claramente no.', 'Depende. Casi todo depende.', 'Haz una copia antes.', 'El balón dice que sí.', 'Mis fuentes no contestan.', 'Sí, y además te va a gustar.', 'Mejor duerme y lo ves.', 'Rotundamente quizá.', 'Dale a guardar y reza.', 'El caché dice que no.', 'Pregunta al de al lado.')
# Expresiones cortas que saltan sin venir a cuento: pura vida de fondo.
EMOTES = ('¡!', '¿?', '♪', '♫', '♥', '✨', 'zzz…', 'mmm…', 'ñam', '¡uy!', '¡ah!', '¡ja!', '…', '¡hop!', '¡ea!', 'brr', '✓')
# Pensamientos: salen en nube (sin pico), como si lo rumiaran para sí.
THOUGHTS = ('¿Y si el escritorio es redondo?', 'Tengo hambre de bytes.', 'Qué silencio hay hoy en la RAM.', '¿Habré cerrado la ventana?', 'Un día de estos salto al móvil.',
            'Ese cursor va con prisas.', 'Me pregunto qué habrá fuera.', 'Creo que me he enamorado de un icono.', 'Debería hacer ejercicio.', '¿Cuántas pestañas serán demasiadas?',
            'Hoy me siento optimizado.', 'Echo de menos la ciudad.', 'Si cierro los ojos, ¿sigo existiendo?', 'Qué a gusto se está aquí arriba.', 'Mañana madrugo. O no.')


def rgb(color, alpha=1.0, light=1.0):
    return [min(1, int(color[i:i + 2], 16) / 255 * light) for i in (1, 3, 5)] + [alpha]


def oval(c, x, y, w, h):
    c.save()
    c.translate(x, y)
    c.scale(max(.01, w), max(.01, h))
    c.arc(0, 0, 1, 0, 2 * math.pi)
    c.restore()


def box(c, x, y, w, h, r):
    c.new_sub_path()
    for a, b, k in ((x + w - r, y + r, -1), (x + w - r, y + h - r, 0), (x + r, y + h - r, 1), (x + r, y + r, 2)):
        c.arc(a, b, r, k * math.pi / 2, (k + 1) * math.pi / 2)
    c.close_path()


def fill(c, color, edge=None, width=1.4):
    c.set_source_rgba(*color)
    if edge:
        c.fill_preserve()
        c.set_source_rgba(*edge)
        c.set_line_width(width)
        c.stroke()
    else:
        c.fill()


def line(c, x, y, a, b, width, color):
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_source_rgba(*color)
    c.set_line_width(width)
    c.move_to(x, y)
    c.line_to(a, b)
    c.stroke()


def draw(c, who, t, mood=None):
    """Con los pies en (SIZE/2, SIZE-FOOT)."""
    s, mood = who.state, mood or {}
    if who.hidden:
        return
    if who.out:                                        # ya medio fuera del monitor
        c.translate(who.out_way * who.out * SIZE, 0)
    if s == 'pared':                                   # de lado, saliendo de detrás del canto
        c.translate(SIZE / 2, SIZE / 2)
        c.rotate(who.wall * math.pi / 2)
    else:
        c.translate(SIZE / 2, SIZE - FOOT)
    c.scale(SCALE * who.size, SCALE * who.size)        # un pelín más pequeños, alrededor de los pies
    home, trick = c.get_matrix(), who.trick if s == 'cae' else ''
    turn = min(1, who.trick_t / who.trick_len) if trick else 0
    if who.sink > .01:                                 # lo que queda detrás de la ventana no se ve
        c.rectangle(-SIZE, -SIZE * 1.5, SIZE * 2, SIZE * 1.5)
        c.clip()
        c.translate(0, who.sink * 56)
    walk = s in ('anda', 'lleva')
    run = s == 'corre'
    air = s in ('cae', 'agarrado', 'vuela', 'flota')
    if not air and s not in ('sube', 'pared') and who.sink < .01:
        vidrio.light(c, who)
    if s == 'sube':                                    # globo rojo
        line(c, 0, -34, 0, -47, 1.2, (.3, .35, .4, 1))
        oval(c, 0, -52, 7.5, 8)
        fill(c, rgb('#e8604f'))
        oval(c, -2.6, -55, 2, 2.4)
        fill(c, (1, 1, 1, .6))
    if who.flip:
        c.scale(-1, 1)
    if trick:
        c.translate(0, -26)
        c.rotate(2 * math.pi * turn * {'chilena': -1, 'doble': 2}.get(trick, 1))
        c.translate(0, 26)
    if s == 'pino':
        c.translate(math.sin(t * 3) * 1.5, -50)
        c.rotate(math.pi + math.sin(t * 3) * .06)
    if s in SEATED:
        c.translate(0, 5)
    if s == 'agarrado':
        c.rotate(math.sin(t * 9) * .16)
    if s == 'baila':
        kind = mood.get('estilo')
        way = math.sin(t * musica.TEMPO.get(kind, 6.3) + who.phase * (.15 if kind in ('rock', 'electro') else 1))
        if kind == 'rock':                             # a cabezazos
            c.rotate(.08 + abs(way) * .26)
        elif kind == 'latino':                         # caderas
            c.translate(way * 6, 0)
            c.rotate(-way * .1)
        else:
            c.translate(way * 3.5, 0)
            c.rotate(way * (.08 if kind == 'suave' else .13))
    if s == 'corre':
        c.rotate(.12)
    if s == 'mareado':
        c.rotate(math.sin(t * 4) * .12)
    if who.hit:
        c.translate(math.sin(t * 60) * 2, 0)
    if s == 'vuela':
        vidrio.wings(c, who, t)
    pace = 15 if run else 9
    bob = abs(math.sin(t * pace)) * (3 if run else 1.8) if walk or run else abs(math.sin(t * 12.6 + who.phase)) * 4 if s in ('baila', 'rie') else math.sin(t * 2.2) * .7
    c.translate(0, -bob)
    swing = math.sin(t * pace) * (8 if run else 5) if walk or run else math.sin(t * 16) * 4 if air else math.sin(t * 12.6) * 4 if s == 'baila' else 0
    if who.sheet:
        sheet(c, who, t, swing)
    else:
        vidrio.dweller(c, who, t, swing, arms, SEATED, mood.get('apagon', False))
    head = -45 if who.kind != 'pluma' else -39
    if who.sheet:
        pass
    elif mood.get('navidad'):
        c.move_to(-9, head + 3)
        c.curve_to(-6, head - 8, -2, head - 13, 8, head - 9)
        c.curve_to(6, head - 6, 9, head - 2, 10, head + 3)
        c.close_path()
        fill(c, rgb('#d8453e'))
        box(c, -11, head + 1, 22, 4.5, 2)
        fill(c, (1, 1, 1, 1))
        oval(c, 9, head - 8.5, 2.8, 2.8)
        fill(c, (1, 1, 1, 1))
    elif mood.get('lluvia') and not air and s not in ('sube', 'duerme', 'lleva', 'baila', 'rie', 'corre', 'pino', 'asoma', 'pared'):      # paraguas
        line(c, 11, -14, 11, -52, 1.4, rgb('#4a5866'))
        c.move_to(-8, -48)
        c.curve_to(-6, -62, 28, -62, 30, -48)
        c.curve_to(26, -51, 21, -51, 17, -48)
        c.curve_to(13, -51, 8, -51, 4, -48)
        c.curve_to(0, -51, -4, -51, -8, -48)
        fill(c, rgb(who.color, 1, 1.15))
    if mood.get('huelga') and not who.sheet and s in ('quieto', 'anda', 'mira', 'sienta', 'escucha', 'habla'):
        banner(c, who, t)
    if s == 'pesca':
        line(c, 9, -15, 27, -34, 1.6, rgb('#8a5a33'))
        line(c, 27, -34, 27 + math.sin(t * 1.4) * 1.5, 0, .8, (.3, .4, .5, .9))
        oval(c, 27 + math.sin(t * 1.4) * 1.5, 0 + (3 if t % 5 < .3 else 0), 2.2, 2.2)
        fill(c, rgb('#e8604f'))
    if s == 'lee':
        for x, k in ((3, -1), (12, 1)):
            c.move_to(7.5, -13)
            c.line_to(7.5 + 9 * k, -16)
            c.line_to(7.5 + 9 * k, -6)
            c.line_to(7.5, -3)
            c.close_path()
            fill(c, rgb('#fff8e2'), rgb('#b5653f'), 1.3)
    if s == 'mira':
        box(c, 7, -38, 11, 6, 2)
        fill(c, rgb('#33475a'))
        oval(c, 18, -35, 1.8, 3)
        fill(c, rgb('#9fd3f2'))
    if s == 'teclea':                                        # portátil: teclado + pantalla con código verde que parpadea
        box(c, 1, -8, 22, 3, 1)
        fill(c, rgb('#2b3340'), rgb('#161b22'), 1)
        c.save()
        c.translate(3, -9)
        c.rotate(-0.46)
        box(c, 0, -14, 19, 14, 1.5)
        fill(c, rgb('#0c1118'), rgb('#3b4654'), 1)
        for i in range(4):
            w = 3 + (int(t * 3 + i * 1.7) % 5) * 2.6
            c.set_source_rgba(.32, .92, .5, .45 + .4 * ((int(t * 5) + i) % 2))
            c.rectangle(2.5, -12 + i * 3, w, 1.3)
            c.fill()
        c.restore()
    if s == 'analiza':                                       # panel de datos flotante con barras que suben y bajan
        box(c, 5, -41, 22, 16, 2)
        fill(c, rgb('#101722'), rgb('#3b4a5e'), 1)
        for i in range(4):
            bh = 2.5 + (1 + math.sin(t * 2.2 + i * 1.25)) * 4.2
            c.set_source_rgba(.36, .76, .96, .92)
            c.rectangle(8 + i * 4.4, -27.5 - bh, 3, bh)
            c.fill()
        c.set_source_rgba(.95, .78, .35, .9)                 # línea de tendencia
        c.move_to(8.5, -30)
        c.line_to(13, -33 - math.sin(t * 2) * 2)
        c.line_to(17.5, -31)
        c.line_to(22, -36 - math.sin(t * 2 + 1) * 2)
        c.set_line_width(1)
        c.stroke()
    if s == 'mareado':
        for i in range(3):
            a = t * 4 + i * 2.1
            star(c, math.cos(a) * 14, head - 4 + math.sin(a) * 4, 3.2, rgb('#f2b632'))
    if s in ('choca', 'rie') and who.scene is not None:
        for i in range(2):
            f = (t * .8 + i / 2) % 1
            heart(c, 10 + math.sin(f * 6 + i) * 4, head + 4 - f * 14, 3.4, (.92, .35, .45, 1 - f))
    if s == 'baila':
        for i in range(2):
            f = (t * .55 + i / 2 + who.phase * .2) % 1
            x, y = -18 + i * 36 + math.sin(f * 7) * 3, -24 - f * 24
            tint = rgb(who.color, 1 - f)
            oval(c, x, y, 2.6, 2)
            fill(c, tint)
            line(c, x + 2.3, y, x + 2.3, y - 8, 1.3, tint)
            line(c, x + 2.3, y - 8, x + 6, y - 6.5, 1.5, tint)
    if who.hit:
        for i in range(5):
            a = i * 1.26
            k = (.7 - who.hit) * 26
            oval(c, math.cos(a) * k, -30 + math.sin(a) * k, 2, 2)
            fill(c, (1, 1, 1, who.hit / .7))
    if s in ('lleva', 'saluda'):                       # el informe
        c.save()
        c.translate(13, -20 + (math.sin(t * 5) * 2 if s == 'saluda' else 0))
        c.rotate(-.12)
        box(c, -9, -7, 18, 13, 2)
        fill(c, rgb('#fff8e2'), rgb('#c9a94e'), 1.3)
        c.move_to(-9, -6)
        c.line_to(0, 1)
        c.line_to(9, -6)
        c.set_source_rgba(*rgb('#c9a94e'))
        c.stroke()
        c.restore()
    if who.holding:
        c.save()
        c.translate(12, -8)
        gift(c, 15)
        c.restore()
    if s == 'duerme':
        for i in range(3):
            f = (t * .4 + i / 3) % 1
            c.set_source_rgba(.4, .5, .65, 1 - f)
            c.set_font_size(7 + f * 5)
            c.move_to(12 + f * 7, -30 - f * 17)
            c.save()
            if who.flip:
                c.scale(-1, 1)
                c.move_to(-20 - f * 7, -30 - f * 17)
            c.show_text('z')
            c.restore()
    if who.pilot is not None:                          # el tuyo lleva un aro a los pies
        c.reset_clip()
        c.set_matrix(home)
        oval(c, 0, 0, 19 + math.sin(t * 5), 3.6)
        c.set_source_rgba(*rgb('#ffd34d'))
        c.set_line_width(2.4)
        c.stroke()
    if .25 < who.sink < .8:                            # las manos, agarradas al borde
        c.reset_clip()
        c.set_matrix(home)
        for x in (-10, 10):
            oval(c, x, -1, 3.4, 2.6)
            fill(c, rgb(who.color), (1, 1, 1, .9), 1)


SEATED = ('sienta', 'duerme', 'pesca', 'lee', 'teclea')


def star(c, x, y, r, color):
    c.new_path()
    for i in range(10):
        a, k = i * math.pi / 5 - math.pi / 2, r if i % 2 == 0 else r * .45
        c.line_to(x + math.cos(a) * k, y + math.sin(a) * k)
    c.close_path()
    fill(c, color)


def heart(c, x, y, r, color):
    c.new_path()
    c.move_to(x, y + r)
    c.curve_to(x - r * 1.7, y - r * .2, x - r * .9, y - r * 1.4, x, y - r * .4)
    c.curve_to(x + r * .9, y - r * 1.4, x + r * 1.7, y - r * .2, x, y + r)
    fill(c, color)


def gift(c, w):
    box(c, -w / 2, -w * .8, w, w * .8, 2)
    fill(c, rgb('#4d9d6b'))
    box(c, -w / 2 - 1, -w * .95, w + 2, w * .28, 1.5)
    fill(c, rgb('#5cb47d'))
    line(c, 0, -w * .92, 0, 0, w * .14, rgb('#f2c44e'))
    for k in (-1, 1):
        oval(c, k * w * .17, -w * 1.06, w * .17, w * .1)
        fill(c, rgb('#f2c44e'))


def draw_prop(c, prop, t):
    """Con la base en el centro inferior de su superficie."""
    width = Prop.WIDTH[prop.kind]
    c.translate(width / 2, width)
    if dibujos.draw(c, prop, t):
        return
    if prop.kind == 'balon':
        c.translate(0, -width / 2)
        vidrio.ball(c, t, prop.turn)
    elif prop.kind == 'bola':
        oval(c, 0, -width / 2, 5, 5)
        fill(c, (1, 1, 1, 1), (.7, .8, .9, 1), 1)
    elif prop.kind == 'regalo':
        gift(c, 20)
    else:                                              # hoguera
        oval(c, 0, -10, 20, 14)
        fill(c, (1, .7, .25, .16 + math.sin(t * 9) * .04))
        for k, color in ((1, '#f28a2e'), (.66, '#ffc34d'), (.35, '#fff3c4')):
            tip = -30 * k + math.sin(t * 11 + k * 5) * 3
            c.move_to(-9 * k, -4)
            c.curve_to(-10 * k, tip * .6, -2, tip * .7, math.sin(t * 7) * 2, tip)
            c.curve_to(3, tip * .7, 10 * k, tip * .6, 9 * k, -4)
            c.close_path()
            fill(c, rgb(color, .95))
        line(c, -11, -1.5, 9, -5, 4, rgb('#8a5a33'))
        line(c, 11, -1.5, -9, -5, 4, rgb('#734826'))


def arms(s, t, swing):
    """Dónde van las manos en cada postura."""
    wave = math.sin(t * 10) * 3
    return {'saluda': ((-14, -12), (14, -21)), 'saluda2': ((-14, -12), (15 + wave, -30)), 'baila': ((-15, -26 + swing * 1.6), (15, -26 - swing * 1.6)), 'habla': ((-14, -12), (15, -19 + wave)),
            'choca': ((-14, -12), (17, -31)), 'rie': ((-15, -29 + wave), (15, -29 - wave)), 'tira': ((-14, -10), (16, -28 + wave * 2)), 'pesca': ((-4, -13), (10, -15)), 'lee': ((1, -10), (14, -10)),
            'teclea': ((3, -11 + wave * .5), (12, -11 - wave * .5)), 'analiza': ((-12, -12), (15, -34 + wave * .4)),
            'pino': ((-9, -48), (9, -48)), 'cuenta': ((-13, -36), (15, -36)), 'mira': ((-14, -12), (11, -33)), 'cae': ((-16, -27 + swing), (16, -27 - swing)), 'mareado': ((-15, -15 + wave), (15, -15 - wave)), 'escucha': ((-12, -11), (6, -12))
            }.get(s, ((-14, -12 + swing * .7), (14, -12 - swing * .7)))


def banner(c, who, t):
    """La pancarta de la huelga: un vidrio con palo."""
    c.save()
    c.translate(15, -30)
    c.rotate(math.sin(t * 2.4 + who.phase) * .07)
    line(c, 0, 22, 0, -12, 1.6, rgb('#8a5a33'))
    box(c, -17, -34, 34, 22, 3)
    fill(c, rgb(who.color, .92, 1.05), (1, 1, 1, .95), 1.5)
    c.scale(-1 if who.flip else 1, 1)
    c.select_font_face('Adwaita Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(7.6)
    c.set_source_rgba(1, 1, 1, 1)
    for k, word in enumerate((('A LA', 'CAMA'), ('ZZZ', '¡YA!'), ('NO MÁS', 'HORAS'))[len(who.name) % 3]):
        e = c.text_extents(word)
        c.move_to(-e.width / 2, -24.5 + k * 8.6)
        c.show_text(word)
    c.restore()


def sheet(c, who, t, swing):
    """Uno con una sábana por encima. Muy convincente."""
    c.move_to(-15, 0)
    c.curve_to(-17, -30, -14, -52, 0, -52)
    c.curve_to(14, -52, 17, -30, 15, 0)
    for i in range(3):
        x = 15 - i * 10
        c.curve_to(x - 2, -6 + math.sin(t * 6 + i) * 2, x - 7, -6, x - 10, math.sin(t * 6 + i) * 1.5)
    c.close_path()
    fill(c, (1, 1, 1, .95), (.6, .68, .78, 1), 1.3)
    for x in (-3, 7):
        oval(c, x, -34, 2.8, 4.4)
        fill(c, rgb('#243d55'))
    oval(c, 2, -23, 2.6, 3.6 if who.state == 'rie' else 1.6)
    fill(c, rgb('#243d55'))


class Thing:
    """Un objeto: balón, bola, hoguera o regalo. Al balón también le puedes dar tú."""

    def __init__(self, town, prop, monitor):
        self.town, self.prop, self.size, self.g, self.at = town, prop, Prop.WIDTH[prop.kind], monitor.get_geometry(), None
        self.home = prop.area
        # la casita va en la capa de encima para que no se esconda tras una pestaña de Espacios
        self.w = surface(monitor, 'nimbo-habitante-cosa', self.size, self.size, top=(prop.kind == 'casa'))
        self.w.connect('draw', self.paint)
        self.shape, self.grab, self.shards = None, None, None
        if prop.kind == 'balon':
            self.w.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
            self.w.connect('button-press-event', self.kick)
        elif prop.kind == 'casa':
            self.w.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK)
            self.w.connect('button-press-event', self.press)
            self.w.connect('motion-notify-event', self.motion)
            self.w.connect('button-release-event', self.release)
        self.place()
        self.w.show_all()
        if prop.kind != 'balon':
            self.w.input_shape_combine_region(cairo.Region())

    # ----- la casa: clic o botón derecho, su menú; arrastrar, moverla -----
    def press(self, _, event):
        if event.button == 3:
            self.town.house_menu(event)
        elif event.button == 1:
            self.grab = event.x, event.y, False
        return True

    def motion(self, _, event):
        if self.grab:
            x, y, moved = self.grab
            dx, dy = event.x - x, event.y - y
            if moved or abs(dx) + abs(dy) > 8:
                self.grab = x, y, True
                self.prop.x = min(max(self.g.x + self.size / 2, self.prop.x + dx), self.g.x + self.g.width - self.size / 2)
                self.prop.y = min(max(self.g.y + self.size, self.prop.y + dy), self.g.y + self.g.height)
                self.place()
        return True

    def release(self, _, event):
        if self.grab and event.button == 1:
            moved, self.grab = self.grab[2], None
            if moved:
                liga.move_house((self.prop.x - self.g.x) / self.g.width, (self.prop.y - self.g.y) / self.g.height)
                self.town.lift_home()
            else:
                self.town.house_menu(event)
        return True

    def touchable(self):
        """Solo el dibujo recibe clics: lo de alrededor es de la ventana de debajo."""
        key = self.prop.level, liga_house()['casa_pasa'], bool(self.shards)
        if key != self.shape and self.w.get_window():
            self.shape = key
            if key[1] or key[2]:
                return self.w.input_shape_combine_region(cairo.Region())
            picture = cairo.ImageSurface(cairo.FORMAT_ARGB32, self.size, self.size)
            draw_prop(cairo.Context(picture), self.prop, 0)
            self.w.input_shape_combine_region(Gdk.cairo_region_create_from_surface(picture))
        return None

    def crash(self):
        """Se viene abajo en pedazos de vidrio."""
        picture = cairo.ImageSurface(cairo.FORMAT_ARGB32, self.size, self.size)
        draw_prop(cairo.Context(picture), self.prop, time.monotonic())
        rng, side, rows = self.town.life.rng, self.size / 6, []
        for i in range(6):
            for j in range(6):
                x, y = i * side, j * side
                for tri in (((x, y), (x + side, y), (x, y + side)), ((x + side, y), (x + side, y + side), (x, y + side))):
                    rows.append((tri, (x + side / 2 - self.size / 2) * rng.uniform(.4, 1.3), rng.uniform(-90, -10), rng.uniform(-4, 4), (5 - j) * .05 + rng.uniform(0, .12)))
        self.shards = picture, rows, time.monotonic()

    def paint_shards(self, c):
        picture, rows, since = self.shards
        age = time.monotonic() - since
        for tri, vx, vy, spin, wait in rows:
            t = max(0.0, age - wait)
            alpha = max(0.0, 1 - t / 1.3)
            if not alpha:
                continue
            x, y = sum(p[0] for p in tri) / 3, sum(p[1] for p in tri) / 3
            fall = min(self.size - y - 4, vy * t + 420 * t * t)
            c.save()
            c.translate(x + vx * t, y + fall)
            c.rotate(spin * t)
            c.translate(-x, -y)
            c.move_to(*tri[0])
            c.line_to(*tri[1])
            c.line_to(*tri[2])
            c.close_path()
            c.clip()
            c.set_source_surface(picture, 0, 0)
            c.paint_with_alpha(alpha * liga_house()['casa_vidrio'])
            c.restore()

    def kick(self, _, event):
        self.prop.vx, self.prop.vy, self.prop.life = (self.size / 2 - event.x) * 34, -520, max(self.prop.life, 12)
        return True

    def place(self):
        at = (round(min(max(0, self.prop.x - self.g.x - self.size / 2), self.g.width - self.size)), round(min(max(0, self.prop.y - self.g.y - self.size), self.g.height - self.size)))
        if at != self.at:
            self.at = at
            move_to(self.w, *at)
        now = time.monotonic()
        if self.shards or now - self.drawn > (.2 if self.prop.kind == 'casa' else .05) or self.prop.level != self.tall:      # la casa casi no cambia: con cinco veces por segundo sobra
            self.drawn, self.tall = now, self.prop.level
            self.w.queue_draw()

    drawn, tall = 0.0, None

    def paint(self, _, c):
        clear(None, c)
        if self.shards:
            self.paint_shards(c)
        elif self.prop.kind == 'casa' and liga_house()['casa_vidrio'] < 1:
            c.push_group()
            draw_prop(c, self.prop, time.monotonic())
            c.pop_group_to_source()
            c.paint_with_alpha(liga_house()['casa_vidrio'])
        else:
            draw_prop(c, self.prop, time.monotonic())
        return True

    def destroy(self):
        self.w.destroy()


_house = [0.0, None]


def liga_house():
    """Los ajustes de la casa, leídos como mucho una vez por segundo: se piden en cada fotograma."""
    if _house[1] is None or time.monotonic() - _house[0] > 1:
        _house[:] = [time.monotonic(), liga.state()]
    return _house[1]


LIVELY = ('saluda', 'baila', 'rie', 'teclea', 'choca', 'mareado', 'agarrado')
STRIDE, STEPS, _strides = {'anda': 9, 'corre': 15}, 14, {}


def stride(who, k, pace, mood, scale):
    """Un paso ya dibujado. Andar es siempre lo mismo: se dibuja una vez y se repite, y así puede ir mucho más suave."""
    key = who.kind, who.color, who.skin, who.home, who.state, who.flip, who.size, k, scale, *(bool(mood.get(m)) for m in ('apagon', 'navidad', 'lluvia', 'huelga'))
    if key not in _strides:
        if len(_strides) > 220:                          # unos 4 MB como mucho
            for old in list(_strides)[:60]:
                del _strides[old]
        picture = cairo.ImageSurface(cairo.FORMAT_ARGB32, SIZE * scale, SIZE * scale)
        picture.set_device_scale(scale, scale)
        draw(cairo.Context(picture), who, 6 * math.tau / pace + k / STEPS * math.tau / pace, mood)
        _strides[key] = picture
    return _strides[key]


class Skin:
    """La superficie de un habitante y su bocadillo."""

    def __init__(self, town, who, monitor):
        self.town, self.who, self.t0 = town, who, time.monotonic()
        self.g, self.monitor = monitor.get_geometry(), monitor
        self.w = surface(monitor, 'nimbo-habitante', SIZE, SIZE)
        self.w.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK)
        self.w.connect('draw', self.paint)
        self.w.connect('button-press-event', self.press)
        self.w.connect('motion-notify-event', self.motion)
        self.w.connect('button-release-event', self.release)
        self.w.connect('key-press-event', lambda _w, e: self.town.key(self, e, True))
        self.w.connect('key-release-event', lambda _w, e: self.town.key(self, e, False))
        self.b = surface(monitor, 'nimbo-habitante-dice', BUBBLE, BUBH)
        self.b.connect('draw', self.paint_bubble)
        self.b.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.b.connect('button-press-event', self.press_bubble)
        self.reach = None
        self.layout = self.b.create_pango_layout('')
        self.layout.set_width((BUBBLE - 28) * Pango.SCALE)
        self.layout.set_height(-5)
        self.layout.set_ellipsize(Pango.EllipsizeMode.END)
        self.layout.set_wrap(Pango.WrapMode.WORD_CHAR)
        self.layout.set_font_description(Pango.FontDescription('Noto Sans 9'))
        self.drawn = 0.0
        self.at, self.shown, self.grab, self.trail, self.under, self.tip = None, '', None, [], False, BUBBLE / 2
        self.place()
        self.w.show_all()
        self.w.input_shape_combine_region(cairo.Region(cairo.RectangleInt(14, 10, SIZE - 28, SIZE - 10)))      # solo el cuerpo recibe clics

    def settle(self, monitor):
        """Las dos superficies se van a otra pantalla."""
        self.monitor, self.g, self.at = monitor, monitor.get_geometry(), None
        for w in (self.w, self.b):
            shown = w.get_visible()
            w.hide()
            GtkLayerShell.set_monitor(w, monitor)
            if shown:
                w.show_all()
        self.w.input_shape_combine_region(cairo.Region(cairo.RectangleInt(14, 10, SIZE - 28, SIZE - 10)))
        self.b.input_shape_combine_region(cairo.Region())
        self.reach = None
        self.place()

    def place(self):
        # Siempre dentro de la pantalla: una superficie fuera de ella deja de recibir fotogramas y se congela.
        at = (round(min(max(0, self.who.x - self.g.x - SIZE / 2), self.g.width - SIZE)), round(min(max(0, self.who.y - self.g.y - SIZE + FOOT), self.g.height - SIZE)))
        if at != self.at:
            self.at = at
            move_to(self.w, *at)
        if self.who.message:
            x = min(max(4, self.who.x - self.g.x - BUBBLE / 2), self.g.width - BUBBLE - 4)
            y = self.who.y - self.g.y - SIZE - BUBH + (24 if getattr(self.who.scene, 'asking', False) else 40)      # al preguntar, que no le tape la cara
            self.under = y < 0
            move_to(self.b, x, y if y >= 0 else self.who.y - self.g.y + FOOT)
            self.tip = self.who.x - self.g.x - x
        if self.who.message != self.shown:
            self.shown = self.who.message
            if self.shown:
                self.layout.set_text(self.shown, -1)
                if not self.b.get_visible():             # una sola vez: crear una superficie por frase ahogaba a KWin
                    self.b.show_all()
                    self.b.input_shape_combine_region(cairo.Region())
                    self.reach = None
            self.b.queue_draw()
        self.reachable()

    def bubble_box(self):
        """La caja del bocadillo dentro de su superficie."""
        tw, th = self.layout.get_pixel_size()
        bw, bh = max(30, min(BUBBLE - 6, tw + 26)), th + 14
        return min(max(3, self.tip - bw / 2), BUBBLE - 3 - bw), 8 if self.under else BUBH - 12 - bh, bw, bh

    def reachable(self):
        """El bocadillo solo recibe clics cuando pregunta algo; si no, el ratón lo atraviesa."""
        want = tuple(map(round, self.bubble_box())) if self.shown and getattr(self.who.scene, 'asking', False) else None
        if want != self.reach:
            self.reach = want
            high = GtkLayerShell.Layer.OVERLAY if want else GtkLayerShell.Layer.TOP      # las ventanas en su sitio van por encima de lo normal: al preguntar, él más
            if GtkLayerShell.get_layer(self.b) != high:
                for w in (self.b, self.w):
                    GtkLayerShell.set_layer(w, high)
            self.b.input_shape_combine_region(cairo.Region(cairo.RectangleInt(*want)) if want else cairo.Region())

    def press_bubble(self, _, event):
        if getattr(self.who.scene, 'asking', False):
            if event.button == 3:
                self.town.menu(self, event)
            elif event.button == 1:
                self.town.reply(self, 'si')
        return True

    def paint(self, _, c):
        clear(None, c)
        t, who = time.monotonic() - self.t0, self.who
        pace = STRIDE.get(who.state)
        if pace and not (who.out or who.hit or who.trick or who.holding or who.sheet or who.pilot is not None or who.sink > .01 or who.hidden):
            c.set_source_surface(stride(who, int(t * pace / math.tau * STEPS) % STEPS, pace, self.town.life.mood, self.w.get_scale_factor()), 0, 0)
            c.paint()
        else:
            draw(c, who, t, self.town.life.mood)
        return True

    def paint_bubble(self, _, c):
        clear(None, c)
        if not self.shown:
            return True
        bx, y, bw, bh = self.bubble_box()                  # la caja se ciñe al texto
        think = getattr(self.who, 'think', False)
        box(c, bx, y, bw, bh, 14 if think else 9)
        fill(c, (.05, .15, .21, .9), rgb(self.who.color, 1, 1.1), 1.6)
        tip = min(max(self.tip, bx + 14), bx + bw - 14)
        if think:                                          # pensamiento: dos burbujitas hacia el habitante
            base, d = (y, -1) if self.under else (y + bh, 1)
            for rr, gap in ((4.6, 7), (2.7, 15)):
                c.arc(tip - 3, base + d * gap, rr, 0, 6.2832)
                fill(c, (.05, .15, .21, .9), rgb(self.who.color, 1, 1.1), 1.3)
        else:                                              # habla: pico triangular
            edge, far = (y, y - 6) if self.under else (y + bh, y + bh + 6)
            c.move_to(tip - 6, edge)
            c.line_to(tip, far)
            c.line_to(tip + 6, edge)
            fill(c, rgb(self.who.color, 1, 1.1))
        c.set_source_rgba(.95, .98, 1, 1)
        c.move_to(bx + 13, y + 7)
        PangoCairo.show_layout(c, self.layout)
        return True

    def press(self, _, event):
        if event.button == 3:
            self.town.menu(self, event)
        elif event.button == 1:
            self.grab = event.x, event.y, time.monotonic(), False
            self.trail = []
        return True

    def motion(self, _, event):
        if not self.grab:
            return True
        x, y, since, moved = self.grab
        dx, dy = event.x - x, event.y - y
        if moved or abs(dx) + abs(dy) > 7:
            self.grab = x, y, since, True
            self.who.state = 'agarrado'
            self.who.x += dx
            self.who.y += dy
            self.trail = (self.trail + [(time.monotonic(), self.who.x, self.who.y)])[-6:]
            self.place()
        return True

    def release(self, _, event):
        if not self.grab or event.button != 1:
            return True
        moved, self.grab = self.grab[3], None
        if not moved:
            self.town.poke(self)
        else:
            old = [p for p in self.trail if time.monotonic() - p[0] < .18]
            span = max(.03, time.monotonic() - old[0][0]) if old else 1
            self.who.throw((self.who.x - old[0][1]) / span if old else 0, (self.who.y - old[0][2]) / span if old else 0)
            if abs(self.who.vx) + abs(self.who.vy) > 350:
                self.town.life.startle(self.who, [s.who for s in self.town.skins.values()])
        return True

    def destroy(self):
        self.w.destroy()
        self.b.destroy()


class Town:
    JOKES = ('¿Te echo una mano?', 'Bonita ventana.', 'Desde aquí se ve todo.', 'Yo vigilo, tú sigue.', '¡Bájame, que me mareo!', '¡Volando voy!', '¿A dónde me llevas?', '¡Más alto, más alto!', 'Esto es vida.', '¡Suéltame con cuidado!')

    def __init__(self):
        self.display = Gdk.Display.get_default()
        self.eye, self.eye_at, self.eye_wake = None, 0.0, 0.0
        self.boxes, self.skins, self.seen, self.news, self.quiet, self.taken = [], {}, {}, [], False, set()
        self.city, self.shelves = {}, []
        self.life, self.things, self.sound = Life(), {}, None
        self.driver, self.keys, self.touched, self.pad, self.news_at, self.sled = None, set(), 0.0, None, 0.0, time.monotonic() + 90
        self.life.on_match = lambda score, overheads: liga.match(score, overheads)
        self.life.on_event = self.happened
        self.last, self.counter, self.rate = time.monotonic(), 0, 0
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        info = Gio.DBusNodeInfo.new_for_xml('<node><interface name="org.nimbo.Habitantes"><method name="Ventanas"><arg type="s" direction="in"/></method><method name="Ojo"><arg type="s" direction="in"/></method><method name="Ayuda"><arg type="s" direction="in"/><arg type="s" direction="out"/></method></interface></node>')
        self.owner = None
        self.bus.register_object('/Habitantes', info.interfaces[0], self.windows, None, None)
        self.bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'RequestName', GLib.Variant('(su)', ('org.nimbo.Habitantes', 4)), None, 0, 1500)
        Gio.bus_watch_name_on_connection(self.bus, 'org.kde.KWin', Gio.BusNameWatcherFlags.NONE, self.register, None)
        self.locked, self.wake = False, 0.0
        for bus, name, path, iface, signal in ((Gio.BusType.SESSION, 'org.freedesktop.ScreenSaver', '/ScreenSaver', 'org.freedesktop.ScreenSaver', 'ActiveChanged'),
                                               (Gio.BusType.SYSTEM, 'org.freedesktop.login1', '/org/freedesktop/login1', 'org.freedesktop.login1.Manager', 'PrepareForSleep')):
            try:
                link = Gio.bus_get_sync(bus, None)
                link.signal_subscribe(name, iface, signal, path, None, Gio.DBusSignalFlags.NONE, self.curtain)
                self.links = [*getattr(self, 'links', []), link]
            except GLib.Error:
                pass
        self.display.connect('monitor-removed', self.shaken)
        self.display.connect('monitor-added', self.shaken)
        self.look()
        GLib.timeout_add(1500, lambda: self.look())
        self.pace(66)

    def register(self, _conn, _name, owner):
        self.owner = owner
        tool = str(HERE / 'register-kwin-script')
        subprocess.Popen(['sh', '-c', '"$0" --quitar nimbo-habitantes; exec "$0" nimbo-habitantes "$1"', tool, str(HERE / 'habitantes.js')])

    def windows(self, _conn, sender, _path, _iface, method, args, call):
        if method == 'Ayuda':
            call.return_value(GLib.Variant('(s)', (self.errand(args.unpack()[0]),)))
            return
        if method == 'Ojo':
            self.watched(args.unpack()[0])
        elif sender == self.owner:
            try:
                boxes = [b for b in json.loads(args.unpack()[0]) if len(b) == 5][:60]
                if self.boxes and len(boxes) == len(self.boxes) + 1:       # ventana nueva: alguien irá a verla
                    known = [b[:4] for b in self.boxes]
                    fresh = next((b for b in boxes if b[:4] not in known), None)
                    people = [s.who for s in self.skins.values()]
                    area = next((w.area for w in people if fresh and w.area[0] <= fresh[0] + fresh[2] / 2 < w.area[0] + w.area[2]), None)
                    if area:
                        self.life.visitors(people, fresh, area)
                self.boxes = boxes
            except ValueError:
                pass
        call.return_value(None)

    # ----- la mini cámara -----
    def watched(self, text):
        """La mini cámara cuenta dónde está y qué gesto ha visto."""
        try:
            row = json.loads(text)
            box, screen, name = [int(v) for v in row['caja']], tuple(int(v) for v in row['pantalla']), str(row.get('gesto', ''))
        except (ValueError, KeyError, TypeError):
            return
        now, fresh = time.monotonic(), self.eye is None
        self.eye, self.eye_at = ((*box[:4], screen), now) if row.get('on') and len(box) == 4 else (None, now)
        if self.eye is None:
            self.dismiss()
            return
        if fresh or name and name != 'nadie':
            self.eye_wake = now
        scene = self.fans()
        if scene and scene.cast:
            scene.box = self.eye[:4]
            if name:
                scene.react(name)

    def fans(self):
        return next((s for s in self.life.scenes if s.kind == 'ojo' and not s.over), None)

    def dismiss(self):
        scene = self.fans()
        if scene:
            scene.end()

    def crowd(self):
        """Llama a los vecinos a la mini cámara. Los de la otra pantalla vienen corriendo."""
        now = time.monotonic()
        if self.eye and now - self.eye_at > 14:
            self.eye = None
            self.dismiss()
        if not self.eye or now - self.eye_wake > 45 or any(s.kind in ('carrera', 'telediario') for s in self.life.scenes) or self.life.mood.get('foco'):
            return
        there = next((m for m in self.monitors() if self.rect(m)[:2] == self.eye[4]), None)
        if there is None or self.rect(there) in self.taken:
            return
        area, scene = self.rect(there), self.fans()
        if scene and any(w.area != area for w in scene.cast):              # la cámara se ha ido a la otra pantalla
            scene.end()
            scene = None
        for ident, skin in self.skins.items():
            who = skin.who
            if not ident.startswith('vecino') or who.pilot is not None or who.leaving or who.goal is not None or who.trek or not who.on_ground or getattr(skin, 'exit', 0) or getattr(skin, 'beam', 0) or who.scene is scene is not None:
                continue
            if who.scene and who.scene.kind != 'ojo':
                who.scene.end()
            if who.area != area:
                skin.to = there
                gap = area[0] + area[2] / 2 - who.area[0] - who.area[2] / 2
                if abs(gap) > 200:
                    who.trek = 1 if gap > 0 else -1
                    who.say(self.life.rng.choice(('¡Esperadme!', '¡Que me lo pierdo!', '¡Han encendido la cámara!')), 2)
                else:
                    who.state, skin.beam, skin.hop = 'agarrado', now + .4, True
            elif scene is None:
                scene = self.life.start(Fans(self.life, [], self.eye[:4]))
                scene.join(who)
            elif len(scene.cast) < 6:
                scene.join(who)

    def shaken(self, *_):
        """Se ha encendido o apagado una pantalla (la tele por HDMI lo hace al dormirse)."""
        self.wake = time.monotonic() + 4
        self.reset()

    def curtain(self, *args):
        """Sesión bloqueada o PC dormido: todos dentro, sin una sola superficie. Al volver, espera a que las pantallas se asienten."""
        self.locked = bool(args[5].unpack()[0])
        self.wake = time.monotonic() + 6
        self.reset()

    def monitors(self):
        return [self.display.get_monitor(i) for i in range(self.display.get_n_monitors())]

    def reset(self):
        self.park()
        for skin in self.skins.values():
            skin.destroy()
        self.driver, self.skins = None, {}
        for thing in self.things.values():
            thing.destroy()
        self.things = {}
        for scene in self.life.scenes:
            scene.over = True
        self.life.props, self.life.scenes, self.life.home = [], [], None

    def pace(self, ms):
        if ms != self.rate:
            self.rate = ms
            GLib.timeout_add(ms, self.tick, ms)

    # ----- quién sale -----
    def look(self):
        try:
            talks = nimbo_agente.live()
            engine = str(nimbo_routing.desk()).split(':')[0]
            self.hear_city()
            jobs = []
            if self.counter % 3 == 0:
                from nimbo_largo import list_jobs
                self.jobs = list_jobs()[:6]
            jobs = getattr(self, 'jobs', [])
            self.counter += 1
            self.taken = self.busy_screens()
            self.quiet = self.should_hide()
            self.feel(any(t.get('status') == 'ejecutando' for t in talks + jobs))
            if self.quiet:
                if juegos.called():                          # no se le ve salir, pero llega igual
                    star = juegos.STARS.get(engine, 'Codex')
                    juegos.escape('vecino', star, *vestuario.PEOPLE[star][:2])
                self.reset()
                return True
            self.finished(talks + jobs)
            pantallas = len(self.monitors())
            residents = 2 * pantallas if pantallas > 1 else 3    # con la tele por HDMI, 2 por pantalla; a solas en el PC, 3
            wanted = self.travellers(cast(talks, jobs, engine, residents))
            for ident, info in wanted.items():
                skin = self.skins.get(ident)
                if skin:
                    skin.who.skin, skin.who.door = vestuario.wearing(info['name']), self.door(skin)
                if skin and skin.who.kind != info['kind']:
                    skin.who.leaving = True
                    self.skins[ident + '-viejo'] = self.skins.pop(ident)
                    skin = None
                if not skin:
                    skin = self.spawn(ident, info)
                if info['text'] and skin.who.name + ': ' + info['text'] != getattr(skin, 'told', '') and not skin.who.goal:
                    skin.told = skin.who.name + ': ' + info['text']
                    skin.who.say(skin.told[:120], 5)
            for ident, skin in self.skins.items():
                if ident not in wanted and not ident.startswith('informe-') and not getattr(skin, 'beam', 0) and not getattr(skin, 'exit', 0):
                    skin.who.leaving = True
            self.gossip()
            self.move_house()
            self.race(engine)
            self.settle_home()
            self.orders()
            self.sky()
            word = juegos.message()
            teller = next((s.who for i, s in self.skins.items() if i.startswith('vecino') and not s.who.leaving), None)
            if word and teller:
                if teller.scene:
                    teller.scene.end()
                teller.say(word, 14)
        except Exception as error:
            print('habitantes:', type(error).__name__, str(error)[:160], flush=True)
        return True

    # ----- la ciudad de Ágora -----
    def hear_city(self):
        """Dónde están las puertas y las repisas. Si Ágora calla, viven como antes: solo sobre tus ventanas."""
        row = juegos.read(CITY)
        self.city = row if time.time() - row.get('at', 0) < 45 else {}
        self.shelves = [[*map(int, b[:4]), False] for b in self.city.get('repisas', []) if len(b) == 4][:12]

    def door(self, skin):
        g = skin.g
        for screen, doors in self.city.get('puertas', []):
            if abs(screen[0] - g.x) < 4 and abs(screen[1] - g.y) < 4:
                at = doors.get(skin.who.home) or doors.get('*')
                return (at[0], max(at[1], g.y + SIZE)) if at else None
        return None

    def solid(self, area):
        eye = [[*self.eye[:4], False]] if self.eye else []             # la mini cámara también es una repisa
        return [b for b in self.boxes + self.shelves + eye if b[0] < area[0] + area[2] and b[0] + b[2] > area[0] and b[1] < area[1] + area[3] and b[1] + b[3] > area[1]]

    def off_the_bar(self, who, places):
        """Delante de la barra estorban: se suben encima, salvo en carrera o si los llevas tú."""
        who.low_floor = False
        if not who.on_ground or who.support[3] != -1 or who.pilot is not None or who.leaving or (who.scene and who.scene.kind in ('carrera', 'ayuda')):
            return
        top = max((p for p in places if p[3] >= 0 and p[0] < who.x < p[1] and who.y - p[2] < 130 and any(p[2] == b[1] for b in self.shelves)), key=lambda p: p[2], default=None)
        if top:
            who.low_floor = True
            if who.scene:
                who.scene.end()
            who.fly(who.x, top)

    # ----- cosas que pasan -----
    @staticmethod
    def happened(name):
        import nimbo_logros
        nimbo_logros.mark(name)

    def house_lines(self):
        """Lo que sueltan los habitantes sobre la casa, según cómo esté."""
        home = self.life.home
        base = ['¿Habéis visto cómo va la casa?', '¿Quién duerme hoy en la casa?', 'Me pido la habitación de arriba.',
                '¿Subimos a la azotea?', 'La casa está en la tele, ¿vamos?', '¿Cuántos pisos lleva ya la casa?']
        if home and home.eroded > .45:
            return ['La casa tiene grietas…', '¿No se estará cayendo la casa?', 'Habrá que reconstruir esto pronto.',
                    'Esto ya cruje por todos lados.']
        if home and home.level >= 8:
            return ['¡Vivimos en un rascacielos!', '¡Mira qué alto llega la casa!', '¿Habrá ascensor?'] + base
        if home and home.level >= 6:
            return ['La casa ya es un edificio entero.', '¡Cada vez más pisos!'] + base
        return base

    def external_monitor(self):
        """La pantalla por HDMI (la que no es la principal del portátil), o None si no hay."""
        mons = self.monitors()
        for m in mons:                                       # 1º por nombre de conector: la que empiece por HDMI
            try:
                name = (m.get_connector() or m.get_model() or '').upper()
            except Exception:
                name = ''
            if name.startswith('HDMI') or name.startswith('DP') or name.startswith('DISPLAYPORT'):
                return m
        prim = self.display.get_primary_monitor()            # 2º la que no sea la principal del portátil
        ext = [m for m in mons if m is not prim and not m.is_primary()]
        return ext[0] if ext else None

    def settle_home(self):
        """La casita vive en la pantalla por HDMI. Crece, con el tiempo se erosiona y la reconstruyen."""
        row = liga.state()
        monitor = self.external_monitor()
        if not row['casa'] or not self.skins or monitor is None:        # sin HDMI no hay casa
            if self.life.home:
                self.life.home.life, self.life.home = 0, None
            return
        area = self.rect(monitor)
        if self.life.home and self.life.home.area != area:
            self.life.home.life, self.life.home = 0, None
        if self.life.home is None:
            fx, fy = liga.house_pos()
            home = self.life.home = Prop('casa', area[0] + area[2] * fx, area[1] + area[3] * fy, life=9e9)
            home.area = area
            self.life.props.append(home)
        self.lift_home()
        if self.counter % 20 == 1 or not self.life.home.level:
            self._house_age()

    def _house_age(self):
        """La casa evoluciona con el tiempo hasta rascacielos, aguanta en pie, se erosiona y la reconstruyen."""
        REGROW, HOLD, ERODE, TOPE = 40.0, 1200.0, 600.0, liga.state()['casa_tope']   # s por nivel · aguante · desgaste · nivel máximo (rascacielos)
        home = self.life.home
        if self.things.get(home) and self.things[home].shards:
            return
        age = time.time() - liga.house_epoch()
        grown = min(TOPE, 1 + int(age // REGROW))
        eroded = 0.0
        if grown >= TOPE:                                    # ya es rascacielos: empieza a pasar el tiempo
            mature = age - (TOPE - 1) * REGROW
            if mature > HOLD:
                eroded = min(1.0, (mature - HOLD) / ERODE)
        if eroded >= 1.0:                                    # se vino abajo: a construir otra desde cero
            liga.house_rebuild()
            next(iter(self.skins.values())).who.say(self.life.rng.choice(('El rascacielos se ha venido abajo… ¡a reconstruir!', '¡Otra vez a levantar la casa desde cero!')), 4)
            home.level, home.eroded = 1, 0.0
            return
        if grown > home.level > 0:
            subio = {6: '¡Ya es un bloque de pisos!', 7: '¡Una torre entera!', 8: '¡RASCACIELOS! 🏙️'}.get(grown, '¡Hemos ampliado la casa!')
            next(iter(self.skins.values())).who.say(subio, 4)
        home.level, home.eroded = grown, eroded

    def recenter_home(self):
        """Lleva la casita a donde diga liga.house_pos(), sin tocar su nivel."""
        if self.life.home and self.life.home.area:
            area = self.life.home.area
            fx, fy = liga.house_pos()
            self.life.home.x, self.life.home.y = area[0] + area[2] * fx, area[1] + area[3] * fy
            self.lift_home()

    def lift_home(self):
        """La casita no tapa la barra: se levanta encima."""
        home = self.life.home
        if self.things.get(home) and self.things[home].grab:
            return
        for x, y, w, h, _ in self.shelves:
            if x - 60 < home.x < x + w + 60 and y < home.y and y + h > home.y - 80 and h < 120:
                home.y = y

    def sky(self):
        """El 24 y el 25 pasa Papá Noel, cada veinte minutos."""
        now = time.localtime()
        if now.tm_mon == 12 and now.tm_mday in (24, 25) and time.monotonic() > self.sled and self.skins and not self.life.mood.get('foco'):
            self.sled = time.monotonic() + 1200
            self.life.sleigh(self.life.rng.choice([s.who.area for s in self.skins.values()]))

    def orders(self):
        row = juegos.read(ORDER)
        if not row or time.time() - row.get('at', 0) > 20:
            return
        ORDER.unlink(missing_ok=True)
        home = [s for i, s in self.skins.items() if i.startswith('vecino')]
        if row.get('que') == 'jugar' and home:
            self.drive(home[-1])
        elif row.get('que') == 'casa':
            self.settle_home()

    def newsroom(self):
        """Mientras alguien lee el telediario en voz alta, uno lo presenta."""
        row = juegos.read(telediario.LIVE)
        fresh = bool(row) and not row.get('fin') and time.time() - row.get('at', 0) < 60
        self.life.headline = row.get('frase', '') if fresh else None
        if fresh and self.skins and not any(s.kind == 'telediario' for s in self.life.scenes):
            star = next((s.who for i, s in self.skins.items() if i == 'vecino'), None) or next(iter(self.skins.values())).who
            if star.pilot is None and star.on_ground:
                if star.scene:
                    star.scene.end()
                self.life.start(News(self.life, [star]))

    # ----- lo llevas tú -----
    def drive(self, skin):
        """El teclado pasa a este habitante hasta que pulses Escape o lo dejes 40 segundos."""
        self.park()
        who = skin.who
        if who.scene:
            who.scene.end()
        who.trek, who.pilot, self.driver, self.touched = 0, {'x': 0, 'abajo': False}, skin, time.monotonic()
        self.keys = set()
        skin.w.set_accept_focus(True)
        skin.w.set_can_focus(True)
        GtkLayerShell.set_keyboard_mode(skin.w, GtkLayerShell.KeyboardMode.EXCLUSIVE)
        if self.pad is None:
            for path in sorted(Path('/dev/input').glob('js*')):
                try:
                    self.pad = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
                    break
                except OSError:
                    pass
        rivals = [s for i, s in self.skins.items() if s is not skin and i.startswith('vecino') and s.who.goal is None and not s.who.leaving]
        rivals.sort(key=lambda s: s.who.area != who.area)
        if rivals:
            rival = rivals[0]
            if rival.who.area != who.area:
                self.relocate(rival, skin.monitor)
            if rival.who.scene:
                rival.who.scene.end()
            self.life.start(Versus(self.life, [who, rival.who]))
        who.say('← → correr · ↑ saltar (dos veces, voltereta) · Espacio chutar · Esc dejarlo', 7)
        GLib.timeout_add(1800, lambda: (skin is self.driver and not skin.w.is_active() and self.pad is None and who.say('El escritorio no me pasa el teclado. Prueba con un mando, o tócame para dejarlo.', 5), False)[1])

    def park(self):
        skin, self.driver = self.driver, None
        if self.pad is not None:
            os.close(self.pad)
            self.pad = None
        if skin:
            skin.who.pilot = None
            if skin.who.on_ground:
                skin.who.state, skin.who.left = 'quieto', 1
            if skin in self.skins.values():
                GtkLayerShell.set_keyboard_mode(skin.w, GtkLayerShell.KeyboardMode.NONE)
                skin.w.set_accept_focus(False)

    KEYS = {'Left': 'izq', 'a': 'izq', 'A': 'izq', 'Right': 'der', 'd': 'der', 'D': 'der', 'Up': 'salto', 'w': 'salto', 'W': 'salto', 'Down': 'abajo', 's': 'abajo', 'S': 'abajo', 'space': 'tiro', 'Return': 'tiro', 'x': 'tiro'}

    def key(self, skin, event, down):
        if skin is not self.driver:
            return False
        name = Gdk.keyval_name(event.keyval)
        if name == 'Escape':
            if down:
                self.park()
            return True
        if name in self.KEYS:
            self.press(self.KEYS[name], down)
        return True

    def press(self, what, down):
        self.touched = time.monotonic()
        fresh = down and what not in self.keys
        (self.keys.add if down else self.keys.discard)(what)
        who = self.driver.who
        who.pilot['x'], who.pilot['abajo'] = ('der' in self.keys) - ('izq' in self.keys), 'abajo' in self.keys
        if fresh and what == 'salto':
            who.jump()
        elif fresh and what == 'tiro':
            self.life.shoot(who)

    def gamepad(self):
        """Un mando cualquiera: cruceta o palanca, y dos botones."""
        if self.pad is None:
            return
        try:
            while data := os.read(self.pad, 8):
                _, value, kind, number = struct.unpack('IhBB', data)
                if kind == 1:
                    self.press('salto' if number in (0, 3) else 'tiro', bool(value)) if number < 4 else None
                elif kind == 2 and number in (0, 6):
                    for name, on in (('izq', value < -14000), ('der', value > 14000)):
                        if on != (name in self.keys):
                            self.press(name, on)
                elif kind == 2 and number in (1, 7) and (value > 14000) != ('abajo' in self.keys):
                    self.press('abajo', value > 14000)
        except BlockingIOError:
            pass
        except OSError:                                # lo has desenchufado
            os.close(self.pad)
            self.pad = None

    # ----- pantallas -----
    @staticmethod
    def rect(monitor):
        g = monitor.get_geometry()
        return g.x, g.y, g.width, g.height

    def busy_screens(self):
        """Pantallas con algo a pantalla completa: ahí no se molesta."""
        full = [(b[0] + b[2] / 2, b[1] + b[3] / 2) for b in self.boxes if b[4]]
        return {r for r in map(self.rect, self.monitors()) if any(r[0] <= x < r[0] + r[2] and r[1] <= y < r[1] + r[3] for x, y in full)}

    def relocate(self, skin, monitor, side=0, keep=False):
        """Pasa a otra pantalla. side: hacia dónde iba, para entrar por el borde contrario; 0, cae desde arriba."""
        who, area = skin.who, self.rect(monitor)
        if who.scene and not keep:
            who.scene.end()
        who.trick, who.sink, who.wall, who.to = '', 0.0, 0, None
        high = min(max(who.y - who.area[1], SIZE + 30), area[3] - 40)
        who.area = area
        who.x = area[0] + SIZE / 2 + 2 if side > 0 else area[0] + area[2] - SIZE / 2 - 2 if side < 0 else area[0] + area[2] * self.life.rng.uniform(.25, .75)
        who.y = area[1] + (high if side else SIZE + 2)
        who.state, who.vx, who.vy, who.support, who.trek, who.cross, who.trip = 'cae', side * 120, -160 if side else 0, None, 0, 0, None
        skin.settle(monitor)

    def move_house(self):
        """De vez en cuando alguien se va a la otra pantalla, y los que se quedan atrás van a buscarlo."""
        screens = {self.rect(m): m for m in self.monitors()}
        free = {r: m for r, m in screens.items() if r not in self.taken}
        for skin in self.skins.values():
            if skin.who.area not in free and free:
                self.relocate(skin, next(iter(free.values())))
        if len(free) < 2 or any(s.kind == 'carrera' for s in self.life.scenes):
            return
        home = [s for i, s in self.skins.items() if i.startswith('vecino')]
        ready = [s for s in home if s.who in self.life.free([s.who]) and not getattr(s, 'beam', 0)]
        apart = len({s.who.area for s in home}) > 1
        if not ready or any(s.who.trek for s in home) or self.life.rng.random() > (.1 if apart else .05):
            return
        skin = self.life.rng.choice(ready)
        others = [s.who.area for s in home if s.who.area != skin.who.area and s.who.area in free] if apart else [r for r in free if r != skin.who.area]
        if not others:
            return
        there, here = self.life.rng.choice(others), skin.who.area
        gap = (there[0] + there[2] / 2) - (here[0] + here[2] / 2)
        skin.to = free[there]
        skin.who.say(self.life.rng.choice(('¡Esperadme!', '¿Dónde os habéis metido?') if apart else ('Me voy a la otra pantalla.', 'A ver qué ponen allí.', '¡Mudanza!')), 2.5)
        if abs(gap) > 200:
            skin.who.trek = 1 if gap > 0 else -1
        else:                                          # una encima de otra: sale volando
            skin.who.state, skin.beam, skin.hop = 'agarrado', time.monotonic() + .8, True

    # ----- móvil y carreras -----
    def travellers(self, wanted):
        """Quita de aquí a quien está en el móvil y decide si alguien se escapa."""
        gone = juegos.away()
        if gone and not juegos.phone_here(75):         # el móvil se fue: vuelve a casa
            juegos.come_back()
            gone = {}
        if gone:
            self.gone = gone
            return {k: v for k, v in wanted.items() if k != gone['id']}
        if getattr(self, 'gone', None):
            who, self.gone = self.gone, None
            if who['id'] in wanted:
                skin = self.skins.get(who['id']) or self.spawn(who['id'], wanted[who['id']])
                skin.who.leaving = False
                skin.who.say(self.life.rng.choice(('¡Qué pequeño es aquello!', '¡He vuelto! ¿Me has echado de menos?', 'Allí no hay ni ventanas.')), 4)
        elif (called := juegos.called()) or juegos.phone_here() and self.life.rng.random() < .006:
            free = [s for i, s in self.skins.items() if i.startswith('vecino') and s.who.scene is None and i in wanted]
            if called and not free:
                free = [s for i, s in self.skins.items() if i.startswith('vecino')]
            if free:
                self.send_off(self.life.rng.choice(free))
        return wanted

    def send_off(self, skin):
        """Al móvil: corre hasta el canto de la pantalla, sale por él y aparece allí."""
        if juegos.phone_here(40) and not juegos.away():
            who = skin.who
            if who.scene:
                who.scene.end()
            who.say('¡Me voy al móvil!', 3)
            who.goal, skin.exit = None, time.monotonic() + 14
            who.trek = -1 if who.x < who.area[0] + who.area[2] / 2 else 1
        else:
            skin.who.say('No veo ningún móvil cerca.', 3)

    def race(self, engine):
        row = juegos.read(juegos.RACE)
        if row.get('estado') == 'corriendo' and not any(s.kind == 'carrera' for s in self.life.scenes):
            return juegos.finish([])                    # se cortó a medias: se devuelve la apuesta
        if row.get('estado') != 'pedida' or time.time() - row.get('at', 0) > 60:
            return None
        cast_ = [s.who for name in row['corren'] for s in self.skins.values() if s.who.name == name]
        if len(cast_) != len(row['corren']) or any(w.leaving or w.goal is not None for w in cast_):
            return None
        track = next((s.monitor for s in self.skins.values() if s.who is cast_[0]), None)
        for s in list(self.skins.values()):
            if s.who in cast_ and s.who.area != cast_[0].area:
                self.relocate(s, track)
        for w in cast_:
            w.trek = 0
            if w.scene:
                w.scene.end()
            w.state, w.left = ('quieto', 1) if w.on_ground else (w.state, w.left)
        juegos.files._atomic(juegos.RACE, {**row, 'estado': 'corriendo', 'at': time.time()})
        self.life.start(Race(self.life, cast_, cast_[0].area, juegos.finish))
        return None

    def feel(self, working):
        """El ambiente: tiempo, hora, fiestas y si suena música. Centro deja el tiempo en un fichero."""
        now, sky = time.localtime(), {}
        try:
            sky = json.loads((Path(os.environ['XDG_RUNTIME_DIR']) / 'nimbo-ambiente.json').read_text())
            if time.time() - sky.get('at', 0) > 7200:
                sky = {}
        except (OSError, ValueError, KeyError):
            pass
        code = sky.get('code', -1)
        if self.sound is not None and self.sound.poll() is not None:
            self.music, self.other = musica.heard((self.sound.stdout.read() or b'').decode(errors='replace'))
            self.sound = None
        if self.sound is None and self.counter % 3 == 0:
            try:
                self.sound = subprocess.Popen(['playerctl', '-a', 'metadata', '--format', '{{status}}\t{{playerName}}\t{{title}}\t{{artist}}'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            except OSError:
                pass
        song = self.playing()
        self.life.mood = {'musica': bool(song) or getattr(self, 'music', False), 'cancion': song, 'estilo': song.get('estilo', ''), 'lluvia': 51 <= code <= 67 or 80 <= code <= 82 or code >= 95, 'nieve': 71 <= code <= 77 or code in (85, 86),
                          'noche': now.tm_hour >= 21 or now.tm_hour < 7, 'madrugada': now.tm_hour < 6, 'foco': nimbo_foco.state()['fase'] == 'foco', 'navidad': (now.tm_mon, now.tm_mday) >= (12, 8) or (now.tm_mon, now.tm_mday) <= (1, 6), 'trabajo': working, 'apagon': bool(self.city.get('apagon')), 'huelga': bool(self.city.get('huelga'))}

    def playing(self):
        """La canción de ahora. Si es de Música, la isla lo cuenta al momento; la de otros reproductores llega por playerctl."""
        row = juegos.read(SONG)
        if row.get('titulo'):
            return musica.song(row['titulo'], row.get('autor', ''), row.get('radio')) if row.get('suena') else {}
        return getattr(self, 'other', {}) if getattr(self, 'music', False) else {}

    def gossip(self):
        """Cambia la canción, o se apaga: alguien lo comenta. Al saltar varias seguidas, solo de la última."""
        now, before = self.life.mood.get('cancion') or {}, getattr(self, 'told_song', {})
        if now == before:
            self.new_song = None
        elif getattr(self, 'new_song', None) != now:
            self.new_song = now
        elif self.life.song_changed([s.who for s in self.skins.values()], before, now):
            self.told_song = now

    def should_hide(self):
        if self.locked or time.monotonic() < self.wake or workspace.screens_off():
            return True
        if len(self.taken) == len(self.monitors()):
            return True
        try:
            if json.loads((Path.home() / '.config/nimbo/rutina.json').read_text()).get('active') in ('ahorro', 'presentacion'):
                return True
        except (OSError, ValueError, AttributeError):
            pass
        return False

    def finished(self, rows):
        """Al acabar un trabajo, alguien trae el informe. Una vez, y solo si llevaba un rato."""
        for row in rows:
            before, self.seen[row['id']] = self.seen.get(row['id']), row.get('status')
            if before in ('ejecutando', 'preparando') and row.get('status') in ('terminado', 'a medias', 'error', 'no conseguido') and time.time() - row.get('at', 0) > 12:
                good = row['status'] == 'terminado'
                home = row.get('slot') if row.get('slot') in vidrio.HOMES else 'hq'
                info = dict(kind='robot', color=vidrio.HOMES[home][1] if good else '#e8504a', name='', text='', home=home)
                skin = self.spawn('informe-' + row['id'], info)
                area = self.area(skin)
                skin.who.goal = area[0] + area[2] * .5 + (len(self.skins) - 2) * 40
                skin.who.message, skin.who.talk = ('Terminado: ' if good else 'Mira esto, no ha ido bien: ') + ' '.join(row.get('goal', '').split())[:90] + '. Tócame para verlo.', 90
                skin.slot, skin.until, skin.job = row.get('slot') or 'agents', time.monotonic() + 90, row['id']

    def spawn(self, ident, info):
        free = [m for m in self.monitors() if self.rect(m) not in self.taken] or self.monitors()
        mates = [s.monitor for i, s in self.skins.items() if i.startswith('vecino') and s.monitor in free]
        monitor = (mates[0] if mates else free[0]) if ident.startswith('vecino') else free[len(self.skins) % len(free)]      # los vecinos salen juntos y luego se mudan
        g = monitor.get_geometry()
        skin = self.skins[ident] = Skin(self, Dweller(ident, info['kind'], (g.x, g.y, g.width, g.height), color=info['color'], name=info['name']), monitor)
        who = skin.who
        who.home, who.skin = info.get('home', 'hq'), vestuario.wearing(info['name'])
        who.door = self.door(skin)
        if who.door:                                   # sale de su edificio y se posa en lo más cercano que tenga debajo
            area = self.area(skin)
            places = [p for p in ledges(self.solid(area), area) if p[1] - p[0] > 120 and p[2] > who.door[1] + 40]
            who.come_out(who.door, min(places, key=lambda p: max(p[0] - who.door[0], who.door[0] - p[1], 0) + (p[2] - who.door[1]) * .4 + (200 if p[3] < 0 else 0)) if places else (area[0], area[0] + area[2], area[1] + area[3], -1))
        return skin

    def area(self, skin):
        return skin.g.x, skin.g.y, skin.g.width, skin.g.height

    # ----- vida -----
    def tick(self, ms):
        now = time.monotonic()
        dt, self.last = min(.12, now - self.last), now
        busy, maps = False, {}

        def places(area):
            if area not in maps:
                maps[area] = ledges(self.solid(area), area)
            return maps[area]
        for skin in self.skins.values():
            skin.who.step(dt, places(self.area(skin)), self.area(skin))
            if self.shelves and not getattr(skin, 'exit', 0):
                self.off_the_bar(skin.who, places(self.area(skin)))
            skin.who.calm = bool(self.life.mood.get('foco'))
            if skin.who.state in ALONE and not skin.who.calm and skin.who.scene is None and not skin.who.message and self.life.rng.random() < dt * .06:
                if self.life.home and self.life.rng.random() < .22:              # de vez en cuando preguntan por la casa
                    skin.who.say(self.life.rng.choice(self.house_lines()), 3)
                else:
                    skin.who.say(self.life.rng.choice(ALONE[skin.who.state]), 2.6)
            elif (skin.who.scene is None and not skin.who.calm and not skin.who.message
                  and skin.who.state in ('quieto', 'sienta', 'anda', 'asoma', 'mira', 'lee')
                  and self.life.rng.random() < dt * .055):
                if self.life.mood.get('cancion') and self.life.rng.random() < .55:
                    skin.who.say(musica.alone(self.life.mood['cancion'], self.life.rng), 2.4)
                elif self.life.rng.random() < .62:
                    skin.who.say(self.life.rng.choice(EMOTES), 1.4)                 # expresión corta que salta sola
                else:
                    skin.who.say(self.life.rng.choice(THOUGHTS), 3.2, think=True)   # pensamiento en nube
            if skin.who.state == 'pesca' and skin.who.scene is None and self.life.rng.random() < dt * .045:
                kind = juegos.fish(skin.who.name)
                skin.who.say(juegos.FISH[kind][1] + ' ' + juegos.FISH[kind][3], 3.5)
            if skin.who.crashed:
                skin.who.crashed = False
                juegos.count('caidas', skin.who.name or 'Un especialista')
        for skin in self.skins.values():
            if getattr(skin, 'beam', 0) and now > skin.beam:
                skin.who.state, skin.who.support = 'agarrado', None
                skin.who.y -= 800 * dt
                if skin.who.y < skin.g.y + 10:
                    if getattr(skin, 'hop', False):
                        skin.beam, skin.hop = 0, False
                        self.relocate(skin, skin.to)
                    else:
                        skin.who.gone = True
            if getattr(skin, 'exit', 0):
                who = skin.who
                who.trek, who.low_floor = who.trek or (0 if who.out_way else -1 if who.x < who.area[0] + who.area[2] / 2 else 1), True
                if who.cross:
                    who.out_way, who.cross = who.cross, 0
                if who.out_way:
                    who.trek, who.state, who.left, who.flip, who.out = 0, 'corre', 9, who.out_way < 0, who.out + dt * 1.8
                if who.out >= 1 or now > skin.exit:
                    juegos.escape(who.id, who.name, who.kind, who.color)
                    who.gone, skin.exit = True, 0
            if skin.who.cross:                         # con el balón al otro lado, el partido sigue allí
                there = next((m for m in self.monitors() if self.rect(m) == skin.who.to), None)
                self.relocate(skin, there or getattr(skin, 'to', skin.monitor), skin.who.cross, bool(there and skin.who.scene))
        self.life.areas = [r for r in map(self.rect, self.monitors()) if r not in self.taken]
        self.life.walls_of = lambda area: walls(self.solid(area), area)
        if self.driver:
            who = self.driver.who
            who.exits = () if who.scene else tuple(s for s in (-1, 1) if self.life.neighbor(who.area, s))
            if who.cross:
                who.to = self.life.neighbor(who.area, who.cross)
            self.gamepad()
            if who.state in ('agarrado',) or now - self.touched > 40:
                self.park()
        if now > self.news_at:
            self.news_at = now + .35
            self.newsroom()
            self.crowd()
        self.life.step(dt, [s.who for s in self.skins.values()], places)
        self.props()
        busy = any(p.moving for p in self.life.props)
        for ident, skin in list(self.skins.items()):
            if getattr(skin, 'until', None) and now > skin.until:
                skin.who.goal, skin.who.message, skin.who.leaving, skin.until = None, '', True, None
            if skin.who.gone:
                skin.destroy()
                del self.skins[ident]
                continue
            skin.place()
            busy |= skin.who.moving
            if now - skin.drawn > (.055 if skin.who.moving or skin.who.state in LIVELY else .24):      # se mueve en cada paso; el dibujo cambia unas dieciocho veces por segundo
                skin.drawn = now
                skin.w.queue_draw()
        wanted = 25 if self.driver or busy else 130
        if wanted != ms:
            self.pace(wanted)
            return False
        return True

    def props(self):
        """Una superficie por objeto del escenario."""
        for prop in self.life.props:
            there = next((m for m in self.monitors() if self.rect(m) == prop.area), None)
            if prop in self.things and there and self.things[prop].home != prop.area:      # el balón ha cambiado de pantalla
                self.things.pop(prop).destroy()
            if prop not in self.things and there:
                self.things[prop] = Thing(self, prop, there)
        for prop, thing in list(self.things.items()):
            if prop not in self.life.props:
                thing.destroy()
                del self.things[prop]
            else:
                thing.place()
                if prop.kind == 'casa':
                    thing.touchable()

    # ----- ayudar en tus programas -----
    def errand(self, text):
        """El Centro pide que alguien vaya a ofrecerte algo. Devuelve 'ok' si alguien puede ir."""
        try:
            row = json.loads(text)
            order = {'id': str(row['id'])[:40], 'texto': str(row['texto'])[:220], 'sitio': [float(v) for v in row['sitio'][:2]], 'segundos': min(60, max(5, float(row.get('segundos', 25)))), 'casa': str(row.get('casa', ''))}
            x, y = order['sitio']
        except (ValueError, KeyError, TypeError):
            return 'no'
        if self.should_hide() or self.life.mood.get('foco') or any(s.kind == 'ayuda' for s in self.life.scenes):
            return 'no'
        there = next((m for m in self.monitors() if (r := self.rect(m))[0] <= x < r[0] + r[2] and r[1] <= y <= r[1] + r[3]), None)
        if there is None or self.rect(there) in self.taken:
            return 'no'
        able = [s for s in self.skins.values() if s is not self.driver and s.who.goal is None and not s.who.leaving and not s.who.trek and not getattr(s, 'exit', 0) and not getattr(s, 'beam', 0) and s.who.state not in ('agarrado', 'vuela')]
        if not able:
            return 'no'
        area = self.rect(there)
        skin = min(able, key=lambda s: ((s.who.home != order['casa']) if order['casa'] else 0, s.who.area != area, abs(s.who.x - x) + abs(s.who.y - y)))
        if skin.who.area != area:                          # viene de la otra pantalla y cae desde arriba
            self.relocate(skin, there)
        if skin.who.scene:
            skin.who.scene.end()
        self.life.start(Errand(self.life, skin.who, lambda a: ledges(self.solid(a), a), order))
        return 'ok'

    def reply(self, skin, what):
        """Has contestado al que preguntaba."""
        scene = skin.who.scene
        order = scene.order
        scene.end()
        skin.who.say({'si': '¡Marchando!', 'no': 'Vale, ahora no.', 'nunca': 'Entendido, de esto no digo nada más.'}[what], 2.4)
        subprocess.Popen(['qdbus6', 'org.nimbo.Centro', '/Centro', 'org.nimbo.Centro.Ayuda', order['id'], what], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def poke(self, skin):
        who = skin.who
        if getattr(who.scene, 'asking', False):
            return self.reply(skin, 'si')
        if skin is self.driver:                        # tocarlo también lo suelta
            self.park()
            return
        if who.goal is not None:
            slot, made = getattr(skin, 'slot', 'agents'), self.city.get('entregas', {}).get(str(getattr(skin, 'job', '')))
            order = ['OpenPath', made] if made else ['Conversation', slot if re.fullmatch(r'[\w-]+', slot) else 'agents']      # si dejó un archivo, te lo abre
            subprocess.Popen(['qdbus6', 'org.nimbo.Centro', '/Centro', 'org.nimbo.Centro.' + order[0], order[1]], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            who.goal, who.message, who.leaving, skin.until = None, '', True, None
        else:
            if who.scene:
                who.scene.end()
            who.say(who.rng.choice(self.JOKES), 3)
            who.throw(0, -430)

    SPOTS = [('Abajo a la izquierda', .12, 1.0), ('Abajo en el centro', .42, 1.0), ('Abajo a la derecha', .85, 1.0),
             ('Arriba a la izquierda', .12, .18), ('Arriba a la derecha', .85, .18), ('En el centro', .5, .55)]

    def menu(self, skin, event):
        if getattr(skin.who.scene, 'asking', False):
            return self.popup([('Sí, por favor', lambda: self.answer_late(skin, 'si')), ('Ahora no', lambda: self.answer_late(skin, 'no')), ('No me ofrezcas esto más', lambda: self.answer_late(skin, 'nunca'))], event)
        house = liga.state()
        self.popup([('Jugar con él', lambda: self.drive(skin)), ('Pregúntale al oráculo', lambda: self.oracle(skin)), ('El edificio', self.house_rows()) if house['casa'] else ('Poner el edificio', lambda: self.put_house(True)),
                    ('Abrir Ágora', self.poke_home), ('Mandarlo al móvil', lambda: self.send_off(skin)), ('Que duerma un rato', lambda: (setattr(skin.who, 'state', 'duerme'), setattr(skin.who, 'left', 600))), ('Todos a casa', self.home)], event)

    def answer_late(self, skin, what):
        if getattr(skin.who.scene, 'asking', False):   # el menú pudo quedarse abierto más que la pregunta
            self.reply(skin, what)

    def popup(self, rows, event):
        """(texto, acción) | (texto, [filas]) | (texto, acción, marcado) | None como raya."""
        def fill_in(menu, rows):
            for row in rows:
                if row is None:
                    item = Gtk.SeparatorMenuItem()
                elif len(row) > 2:
                    item = Gtk.CheckMenuItem(label=row[0])
                    item.set_draw_as_radio(True)
                    item.set_active(bool(row[2]))
                else:
                    item = Gtk.MenuItem(label=row[0])
                if row and isinstance(row[1], list):
                    sub = Gtk.Menu()
                    fill_in(sub, row[1])
                    item.set_submenu(sub)
                elif row:
                    item.connect('activate', lambda _i, a=row[1]: a())
                menu.append(item)
        menu = Gtk.Menu()
        fill_in(menu, rows)
        menu.show_all()
        self.open_menu = menu
        menu.popup_at_pointer(event)

    def house_menu(self, event):
        self.popup(self.house_rows(), event)

    def house_rows(self):
        """Todo lo que se puede hacer con el edificio, desde él o desde un habitante."""
        row = liga.state()

        def tune(**what):
            liga.tune_house(**what)
            _house[1] = None
            if 'tope' in what and self.life.home:
                self.life.home.level = 0
                self.settle_home()
        glass = [(name, lambda v=v: tune(vidrio=v), abs(row['casa_vidrio'] - v) < .06) for name, v in (('Sólido', 1.0), ('Un poco translúcido', .7), ('Translúcido', .4), ('Casi invisible', .18))]
        tall = [(name, lambda v=v: tune(tope=v), row['casa_tope'] == v) for name, v in (('Una cabaña', 2), ('Una casa', 3), ('Una casa con torre', 5), ('Un rascacielos', 8))]
        return [('Translúcido', glass), ('Moverlo', [(name, lambda x=fx, y=fy: (liga.move_house(x, y), self.recenter_home())) for name, fx, fy in self.SPOTS] + [None, ('O arrástralo con el ratón', lambda: None)]), ('Que crezca hasta', tall),
                ('El ratón lo atraviesa' if not row['casa_pasa'] else 'Que se pueda tocar', lambda: tune(**{'pasa': not row['casa_pasa']})), None, ('Destruirlo', self.wreck), ('Quitarlo', lambda: self.put_house(False))]

    def put_house(self, on):
        liga.show_house(on)
        _house[1] = None
        self.settle_home()
        if not on and self.skins:
            next(iter(self.skins.values())).who.say('Fuera el edificio. Si lo echas de menos, botón derecho en mí.', 5)

    def wreck(self):
        """Se cae a pedazos y empiezan otro desde el solar."""
        home = self.life.home
        thing = self.things.get(home)
        if not thing or thing.shards:
            return
        thing.crash()
        for skin in list(self.skins.values())[:3]:
            if skin.who.area == home.area and abs(skin.who.x - home.x) < 260 and skin.who.pilot is None:
                skin.who.throw((skin.who.x - home.x) * 2 or 80, -420)

        def done():
            liga.house_rebuild()
            thing.shards, home.level, home.eroded = None, 0, 0.0
            self.settle_home()
            if self.skins:
                next(iter(self.skins.values())).who.say(self.life.rng.choice(('¡Mi habitación!', 'Vale… empezamos de cero.', '¡BUM! ¿Otra vez a poner ladrillos?')), 4)
            return False
        GLib.timeout_add(1900, done)

    def oracle(self, skin):
        skin.who.say('Piensa la pregunta… Mmm…', 2)
        GLib.timeout_add(2300, lambda: (skin.who.say(self.life.rng.choice(ORACLE), 4), False)[1])

    def poke_home(self):
        subprocess.Popen(['qdbus6', 'org.nimbo.Centro', '/Centro', 'org.nimbo.Centro.Open', 'agents'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def farewell(self):
        """Los han apagado: cada uno vuela a su edificio y se cierra la puerta."""
        self.look = lambda: False
        self.park()
        for skin in self.skins.values():
            if skin.who.scene:
                skin.who.scene.end()
            skin.who.goal, skin.who.message, skin.who.leaving = None, '', True
        GLib.timeout_add(2600 if self.skins else 10, Gtk.main_quit)
        return False

    def home(self):
        import nimbo_extras
        nimbo_extras.files._atomic(nimbo_extras.PATH, {**nimbo_extras.read(), 'habitantes': False})
        subprocess.Popen(['systemctl', '--user', 'disable', '--now', 'nimbo-habitantes'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == '__main__':
    os.environ.setdefault('GDK_BACKEND', 'wayland')
    town = Town()
    try:
        gi.require_version('GLibUnix', '2.0')
        from gi.repository import GLibUnix
        GLibUnix.signal_add(GLib.PRIORITY_HIGH, 15, town.farewell)
    except (ImportError, ValueError):
        GLib.unix_signal_add(GLib.PRIORITY_HIGH, 15, town.farewell)
    if '--prueba' in sys.argv:
        GLib.timeout_add_seconds(int(sys.argv[sys.argv.index('--prueba') + 1]), Gtk.main_quit)
    Gtk.main()
