"""Cualquier aplicación, hecha vidriera: su icono se separa del fondo y se vuelve a montar en piezas de color.

El dibujo de cada marca se conserva (se reconoce de un vistazo); lo que cambia es la materia.
"""
import hashlib
import math
from pathlib import Path

from PyQt6.QtCore import QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QIcon, QImage, QPainter, QPixmap

import vitral_ciudad as ciudad
import vitral_marcas

HERE, SIDE, VERSION = Path(__file__).parent, 128, 3
_done = {}


def source(app):
    """El icono de siempre de esa aplicación."""
    app = app.removesuffix('.desktop')
    try:
        from centro_util import app_info
        info = app_info(app + '.desktop')
        name = info.get_icon().to_string() if info and info.get_icon() else ''
    except Exception:
        name = ''
    if name.startswith('/'):
        icon = QIcon(name)
        if not icon.isNull() and icon.pixmap(64, 64).width():
            return icon
    for name in (name, app, app.split('.')[-1], app.lower()):
        if not name:
            continue
        for base, kinds in (('/usr/share/icons/hicolor', ('scalable', '512x512', '256x256', '128x128', '96x96', '64x64', '48x48')), ('/usr/share/pixmaps', ('',)),
                            *((f'{place}/exports/share/icons/hicolor', ('scalable', '512x512', '256x256', '128x128', '64x64')) for place in ('/var/lib/flatpak', Path.home() / '.local/share/flatpak'))):
            for kind in kinds:
                for ext in ('svg', 'png'):
                    file = Path(base) / kind / ('apps' if kind else '') / f'{name}.{ext}'
                    if file.is_file():
                        return QIcon(str(file))
        if QIcon.hasThemeIcon(name):
            return QIcon.fromTheme(name)
    path = HERE / 'assets/app-icons' / (app + '.desktop.png')      # lo último: los dibujos viejos llevaban placa y alguna «N»
    return QIcon(str(path)) if path.is_file() else QIcon()


def _pixels(icon):
    import numpy as np
    image = icon.pixmap(QSize(SIDE, SIDE)).toImage().scaled(SIDE, SIDE, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation).convertToFormat(QImage.Format.Format_RGBA8888)
    bits = image.constBits()
    bits.setsize(image.sizeInBytes())
    return np.frombuffer(bits, np.uint8).reshape(image.height(), image.bytesPerLine() // 4, 4)[:, :image.width()].astype(np.float32)


def _image(data):
    import numpy as np
    raw = np.clip(data, 0, 255).astype(np.uint8).copy()
    return QImage(raw.data, raw.shape[1], raw.shape[0], raw.shape[1] * 4, QImage.Format.Format_RGBA8888).copy()


def _main_color(px, weight):
    """El tono que manda, pesando más lo saturado."""
    import numpy as np
    rgb = px[..., :3] / 255
    high, low = rgb.max(-1), rgb.min(-1)
    force = (weight * (high - low) ** 1.3 * (.25 + high)).ravel()
    if force.sum() < 25:
        return None
    flat = rgb.reshape(-1, 3)
    hue = np.array([QColor.fromRgbF(*map(float, c)).hslHueF() for c in flat[force > force.max() * .25][::7]])
    part = force[force > force.max() * .25][::7]
    bins = np.bincount((hue.clip(0, .999) * 18).astype(int), part, 18)
    pick = (hue * 18).astype(int) == bins.argmax()
    c = np.average(flat[force > force.max() * .25][::7][pick], axis=0, weights=part[pick])
    return QColor.fromRgbF(*(float(min(1, max(0, v))) for v in c))


def _split(px):
    """(dibujo, color del fondo): si el icono es una placa lisa, se le quita la placa."""
    import numpy as np
    solid = px[..., 3] > 200
    full = solid.mean()
    if full > .55:
        rows, cols = np.where(solid.any(1))[0], np.where(solid.any(0))[0]
        t, b, l, r = rows[0], rows[-1], cols[0], cols[-1]
        inset, mid = max(4, (b - t) // 12), slice((l + r) // 2 - 14, (l + r) // 2 + 14)
        side = slice((t + b) // 2 - 14, (t + b) // 2 + 14)
        edge = [px[t + inset, mid, :3], px[b - inset, mid, :3], px[side, l + inset, :3], px[side, r - inset, :3]]
        means = np.array([e.mean(0) for e in edge])
        if max(e.std(0).max() for e in edge) < 26 and np.abs(means - means.mean(0)).max() < 70 and (r - l) > 70 and .8 < (r - l) / max(1, b - t) < 1.25:
            top, low = means[0], means[1]
            ramp = np.linspace(0, 1, px.shape[0])[:, None, None]
            plate = top * (1 - ramp) + low * ramp
            away = np.sqrt(((px[..., :3] - plate) ** 2).sum(-1))
            mask = np.clip((away - 34) / 60, 0, 1) * px[..., 3] / 255
            rim = np.zeros(mask.shape, bool)
            rim[t + inset:b - inset, l + inset:r - inset] = True
            # Solo se va la placa que toca el borde: el blanco de dentro es del dibujo.
            blank = mask < .5
            out = blank & ~rim
            while True:
                near = out.copy()
                near[1:] |= out[:-1]
                near[:-1] |= out[1:]
                near[:, 1:] |= out[:, :-1]
                near[:, :-1] |= out[:, 1:]
                near &= blank
                if (near == out).all():
                    break
                out = near
            mask = np.where(out, mask, px[..., 3] / 255) * rim
            if .03 < mask.mean() < .5:
                art = px.copy()
                art[..., 3] = mask * 255
                return art, QColor(*(int(v) for v in means.mean(0)))
    return px, None


def _trim(px):
    import numpy as np
    solid = px[..., 3] > 24
    if not solid.any():
        return px
    rows, cols = np.where(solid.any(1))[0], np.where(solid.any(0))[0]
    return px[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]


def _facets(side):
    """El reparto de luz de los cristales: ocho piezas alrededor de un corazón descentrado."""
    import numpy as np
    y, x = np.mgrid[0:side, 0:side] / side
    turn = np.arctan2(y - .46, x - .44)
    piece = ((turn / math.tau * 8 + .35) % 8).astype(int)
    return np.array([1.10, .94, 1.04, .84, .96, 1.12, 1.2, 1.02])[piece], piece


def _soft(field, times):
    for _ in range(times):
        field = (field + _slide(field, 1, 0) + _slide(field, -1, 0) + _slide(field, 0, 1) + _slide(field, 0, -1)) / 5
    return field


def _slide(field, dy, dx):
    import numpy as np
    return np.roll(field, (dy, dx), (0, 1))


def build(icon, seed=0):
    """Un programa que no conozco: su propio dibujo, sin placa, recortado en cristales de color con el plomo entre ellos."""
    import numpy as np
    whole = _pixels(icon)
    art, plate = _split(whole)
    if plate is not None and plate.hslSaturationF() > .2 and plate.lightnessF() < .85:
        art = whole                                      # un fondo con color es parte de la marca; solo sobra la placa blanca
    art = _trim(art)
    glyph = _image(art)
    big = QImage(SIDE, SIDE, QImage.Format.Format_RGBA8888)
    big.fill(Qt.GlobalColor.transparent)
    p = QPainter(big)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    k = (SIDE - 14) / max(glyph.width(), glyph.height(), 1)
    w, h = glyph.width() * k, glyph.height() * k
    p.drawImage(QRectF((SIDE - w) / 2, (SIDE - h) / 2, w, h), glyph)
    p.end()
    px = _pixels(QIcon(QPixmap.fromImage(big)))
    alpha = px[..., 3] / 255
    solid = alpha > .4
    if solid.sum() < 60:
        raise ValueError('sin dibujo')
    rgb = px[..., :3] / 255
    # pocos colores planos: cada uno será una familia de cristales
    dots = rgb[solid]
    rng = np.random.default_rng(seed)
    heart = [dots[rng.integers(len(dots))]]
    for _ in range(4):
        far = np.min([((dots - c) ** 2).sum(1) for c in heart], 0)
        if far.max() < .02:
            break
        heart.append(dots[far.argmax()])
    heart = np.array(heart)
    for _ in range(8):
        near = ((dots[:, None] - heart[None]) ** 2).sum(2).argmin(1)
        heart = np.array([dots[near == n].mean(0) if (near == n).any() else heart[n] for n in range(len(heart))])
    # los bordes, limpios: gana el color que más pesa alrededor
    votes = np.array([_soft((((rgb - c) ** 2).sum(2) == np.min([((rgb - d) ** 2).sum(2) for d in heart], 0)) * alpha, 3) for c in heart])
    kind = votes.argmax(0)
    light, piece = _facets(SIDE)
    glass = []
    for c in heart:                                      # el vidrio deja pasar luz: ni negro ni apagado
        q = QColor.fromRgbF(*(float(min(1, max(0, v))) for v in c))
        gray = q.hslSaturationF() < .14
        glass.append(ciudad.hsla(200 if gray else max(0, q.hslHueF()) * 360, 22 if gray and q.lightnessF() < .8 else 6 if gray else min(92, q.hslSaturationF() * 100 + 14), min(94, max(27, q.lightnessF() * 100 + 5))).getRgbF()[:3])
    glass = np.array(glass)
    out = np.zeros((SIDE, SIDE, 4), np.float32)
    out[..., :3] = np.clip(glass[kind] * light[..., None], 0, 1)
    cover = np.clip((_soft(alpha, 1) - .3) / .4, 0, 1)
    out[..., 3] = cover * .94
    # el plomo: entre colores, entre cristales y por fuera
    edge = np.zeros((SIDE, SIDE), np.float32)
    for field, much in ((kind, .62), (piece, .30)):
        edge = np.maximum(edge, much * ((field != _slide(field, 1, 0)) | (field != _slide(field, 0, 1))))
    border = np.clip(1 - np.abs(_soft(alpha, 2) - .5) * 2.6, 0, 1) * .75
    lead = np.maximum(_soft(edge, 1) * 1.7 * solid, border)[..., None].clip(0, .8)
    out[..., :3] = out[..., :3] * (1 - lead) + lead
    out[..., 3] = np.maximum(out[..., 3], border)
    return QPixmap.fromImage(_image(out * 255))


# Los que tienen varios colores a partes iguales: manda el del centro, que es el que queda sobre el punto.
_mains = {'m_chrome': '#4f8ff5', 'navegador': '#5a8df0', 'apps': '#cfd9da', 'fotos': '#f5b21d', 'juegos': '#f5b21d', 'agora': '#ff8f6b', 'musica': '#ee4f9b'}


def main_color(what):
    """El color que manda en un icono (el de un programa o una pieza de Ágora): el de su punto en la barra y el de su cristal."""
    if what not in _mains:
        try:
            name = what if what in ciudad.ICONS else glass(what)
            _mains[what] = _mains.get(name) or _dominant(ciudad.icon(name) if name else app_icon(what))
        except Exception:                                # sin numpy: el azul de Ágora
            _mains[what] = '#7cc4f0'
    return _mains[what]


def _dominant(icon):
    import numpy as np
    px = _pixels(icon)
    rgb, weight = px[..., :3].reshape(-1, 3) / 255, (px[..., 3] / 255).ravel()
    high, low = rgb.max(1), rgb.min(1)
    vivid = ((high - low) > .16) & (high > .42)          # el vidrio oscuro es el fondo, no el dibujo
    keep = vivid & (weight > .5)
    if keep.sum() < .06 * (weight > .5).sum():           # gris o blanco: un punto claro
        return '#cfd9da'
    flat, span = rgb[keep], (high - low)[keep]
    r, g, b = flat.T
    top = flat.max(1)
    hue = np.where(top == r, ((g - b) / span) % 6, np.where(top == g, (b - r) / span + 2, (r - g) / span + 4)) / 6
    force = weight[keep] * span ** .7
    bins = np.bincount((hue * 24).astype(int) % 24, force, 24)
    best = (bins + .3 * np.roll(bins, 1) + .3 * np.roll(bins, -1)).argmax()
    part = (hue * 24).astype(int) % 24 == best
    c = QColor.fromRgbF(*(float(v) for v in np.average(flat[part], axis=0, weights=force[part] * span[part])))
    return ciudad.hsla(max(0, c.hslHueF()) * 360, min(95, c.hslSaturationF() * 100 + 12), min(74, max(56, c.lightnessF() * 100))).name()


def glass(app):
    """La pieza dibujada de ese programa, o '' si no tiene."""
    return vitral_marcas.known(app, ciudad.ICONS)


def forget(*apps):
    """Se han puesto o quitado programas: que se vuelva a mirar su icono."""
    for app in apps or list(_done):
        _done.pop(app.removesuffix('.desktop'), None)
        _mains.pop(app, None) if app not in ciudad.ICONS and not app.startswith('m_') else None


def _kept(app):
    return ciudad.CACHE / 'iconos' / (hashlib.sha1(f'{app}-{VERSION}'.encode()).hexdigest()[:20] + '.png')


def ready(app):
    """¿Está ya hecho, o hay que tallarlo?"""
    return app in _done or bool(glass(app)) or _kept(app).is_file()


def app_icon(app, like=None):
    """El icono de vidrio de esa aplicación (QIcon). Se calcula una vez y se guarda. like: de qué dibujo sale, si aún no está instalada."""
    app = (app or '').removesuffix('.desktop')
    if app in _done:
        return _done[app]
    own = glass(app)
    if own:
        result = ciudad.icon(own)
    else:
        path = _kept(app)
        pix = QPixmap(str(path)) if path.is_file() else QPixmap()
        if pix.isNull():
            plain = like if like is not None else source(app)
            if plain.isNull():
                result = _done[app] = ciudad.icon('apps')
                return result
            try:
                pix = build(plain, sum(map(ord, app)))
                path.parent.mkdir(parents=True, exist_ok=True)
                pix.save(str(path))
            except Exception as error:                    # sin numpy o con un icono imposible: el de siempre
                print('Ágora: icono de vidrio', app, str(error)[:120], flush=True)
                _done[app] = plain
                return plain
        result = QIcon()
        for size in (24, 48, 96, SIDE):
            result.addPixmap(pix.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
    _done[app] = result
    return result
