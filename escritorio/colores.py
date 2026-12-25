"""El cuentagotas: coger un color de cualquier punto de la pantalla y saber usarlo."""
import colorsys
import re
import subprocess

NAMES = (('negro', '#000000'), ('blanco', '#ffffff'), ('gris', '#808080'), ('gris claro', '#c8ccce'), ('gris oscuro', '#3c4245'), ('rojo', '#d92b2b'), ('granate', '#7a1f2b'), ('coral', '#ff8f6b'),
         ('naranja', '#ff8c1a'), ('marrón', '#7a4a26'), ('beige', '#e8d9bd'), ('ámbar', '#f5b21d'), ('amarillo', '#ffe234'), ('verde lima', '#a6d934'), ('verde', '#2ea043'), ('verde bosque', '#1f4d2e'),
         ('esmeralda', '#1fbf83'), ('turquesa', '#25c0c8'), ('celeste', '#7cc4f0'), ('azul', '#2563eb'), ('azul marino', '#14284b'), ('petróleo', '#155e6b'), ('violeta', '#8a5cf0'), ('morado', '#6b2fa0'),
         ('lila', '#c9b1f0'), ('magenta', '#ee4f9b'), ('rosa', '#ffb3cf'))


def rgb(color):
    if not re.fullmatch(r'#[0-9a-fA-F]{6}', color):
        raise ValueError('Color no válido')
    return tuple(int(color[k:k + 2], 16) for k in (1, 3, 5))


def hexa(r, g, b):
    return '#%02x%02x%02x' % tuple(max(0, min(255, round(v))) for v in (r, g, b))


def pick(run=subprocess.run):
    """Espera a que la persona pulse un punto. '' si cancela."""
    import nimbo_permisos
    nimbo_permisos.require('pantalla', 'Cuentagotas')
    done = run(['busctl', '--user', '--timeout=90', 'call', 'org.kde.KWin', '/ColorPicker', 'org.kde.kwin.ColorPicker', 'pick'], capture_output=True, text=True, timeout=95)
    if done.returncode:
        if 'ancel' in done.stderr:
            return ''
        raise RuntimeError('KWin no ha dado ningún color')
    return hexa(*(int(done.stdout.split()[-1]) >> k & 255 for k in (16, 8, 0)))


def name(color):
    at = rgb(color)
    return min(NAMES, key=lambda row: sum(w * (a - b) ** 2 for w, a, b in zip((3, 4, 2), at, rgb(row[1]))))[0]


def light(color):
    parts = [v / 255 for v in rgb(color)]
    parts = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in parts]
    return .2126 * parts[0] + .7152 * parts[1] + .0722 * parts[2]


def contrast(one, two):
    a, b = sorted((light(one), light(two)), reverse=True)
    return (a + .05) / (b + .05)


def forms(color):
    r, g, b = rgb(color)
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    return color, f'rgb({r}, {g}, {b})', f'hsl({round(h * 360) % 360}, {round(s * 100)}%, {round(l * 100)}%)'


def shades(color):
    """Seis vidrios del mismo color, de claro a oscuro."""
    h, _l, s = colorsys.rgb_to_hls(*(v / 255 for v in rgb(color)))
    return [hexa(*(v * 255 for v in colorsys.hls_to_rgb(h, l, s))) for l in (.90, .75, .60, .45, .30, .16)]


def friends(color):
    """Los que casan con él: vecinos, tríada y opuesto."""
    h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in rgb(color)))
    return [hexa(*(v * 255 for v in colorsys.hls_to_rgb((h + d / 360) % 1, l, s))) for d in (-30, 30, 120, 180, 240)]
