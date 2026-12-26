"""Cualquier aplicación, hecha vidriera: su icono se separa del fondo y se vuelve a montar en piezas de color.

El dibujo de cada marca se conserva (se reconoce de un vistazo); lo que cambia es la materia.
"""
import hashlib
import math
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QIcon, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

import vitral_ciudad as ciudad

HERE, SIDE, VERSION = Path(__file__).parent, 128, 2
_done = {}
# Las que ya tienen pieza propia en la vidriera de Ágora.
OWN = (('dolphin', 'archivos'), ('nimbo.archivos', 'archivos'), ('konsole', 'terminal'), ('nimbo.terminal', 'terminal'), ('nimbo.navegador', 'navegador'), ('nimbo.visor', 'visor'), ('nimbo.discos', 'discos'), ('nimbo.tiempo', 'tiempo'), ('nimbo.pizarra', 'pizarra'), ('nimbo.emojis', 'emojis'), ('nimbo.cerca', 'cerca'), ('nimbo.correo', 'correo'), ('nimbo.editor', 'editor'), ('nimbo.monitor', 'monitor'), ('nimbo.capturas', 'capturas'), *(('nimbo.' + x, x) for x in ('agenda', 'notas', 'contactos', 'musica', 'fotos', 'hoy')), ('telegram', 'telegram'))


def source(app):
    """El icono de siempre de esa aplicación."""
    app = app.removesuffix('.desktop')
    path = HERE / 'assets/app-icons' / (app + '.desktop.png')
    if path.is_file():
        return QIcon(str(path))
    for name in (app, app.split('.')[-1], app.lower()):
        if name and QIcon.hasThemeIcon(name):
            return QIcon.fromTheme(name)
    try:
        from centro_util import app_info
        info = app_info(app + '.desktop')
        name = info.get_icon().to_string() if info and info.get_icon() else ''
        icon = QIcon(name) if name.startswith('/') else QIcon.fromTheme(name)
        if not icon.isNull():
            return icon
    except Exception:
        pass
    return QIcon()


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


def _shape():
    path = QPainterPath()
    path.addRoundedRect(QRectF(7, 7, SIDE - 14, SIDE - 14), 34, 34)
    return path


def build(icon, seed=0):
    """QPixmap de 128 con la aplicación montada en vidrio."""
    px = _pixels(icon)
    art, plate = _split(px)
    color = _main_color(px, px[..., 3] / 255)
    if plate is not None and plate.hslSaturationF() > .3 and .16 < plate.lightnessF() < .86:
        color = plate
    color = color or QColor('#8fb4c4')
    art = _trim(art)
    glyph = _image(art)
    hue, sat = max(0, color.hslHueF()) * 360, min(92, max(24, color.hslSaturationF() * 100))
    # Si el dibujo es del mismo tono que el vidrio se perdería: el vidrio va hondo y el dibujo, encendido.
    lit = art[..., 3] > 120
    shine = art[lit][:, :3].mean() / 255 if lit.any() else .5
    light = 36 if shine > .42 else 70
    out = QPixmap(SIDE, SIDE)
    out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    shape, box = _shape(), QRectF(7, 7, SIDE - 14, SIDE - 14)
    p.setClipPath(shape)
    turn = (seed % 7 - 3) * 5
    heart = QPointF(58 + turn, 60 - turn * .6)
    rim = [QPointF(7, 7), QPointF(72 + turn, 7), QPointF(121, 7), QPointF(121, 70 - turn), QPointF(121, 121), QPointF(52 - turn, 121), QPointF(7, 121), QPointF(7, 58 + turn)]
    for k, (a, b) in enumerate(zip(rim, rim[1:] + rim[:1])):
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(ciudad.hsla(hue + (k * 37 % 40) - 20, sat, light + 16 - (k * 29 % 27), .93))
        p.drawPolygon(QPolygonF([heart, a, b]))
    p.setPen(QPen(QColor(255, 255, 255, 84), 1.5))
    for a in rim:
        p.drawLine(heart, a)
    side = 74.0
    w, h = glyph.width(), glyph.height()
    k = side / max(w, h, 1)
    place = QRectF(64 - w * k / 2, 64 - h * k / 2, w * k, h * k)
    shadow = art.copy()
    shadow[..., :3] = (6, 18, 40)
    shadow[..., 3] *= .42
    soft = _image(shadow).scaled(20, 20, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    p.drawImage(place.adjusted(-3, 2, 3, 9), soft)
    p.drawImage(place, glyph)
    # la luz que cruza el vidrio por delante del dibujo
    p.setPen(Qt.PenStyle.NoPen)
    sheen = QLinearGradient(0, 0, SIDE * .8, SIDE)
    sheen.setColorAt(0, QColor(255, 255, 255, 120))
    sheen.setColorAt(.36, QColor(255, 255, 255, 26))
    sheen.setColorAt(.37, QColor(255, 255, 255, 0))
    p.setBrush(sheen)
    p.drawRect(box)
    low = QLinearGradient(0, 84, 0, 121)
    low.setColorAt(0, QColor(255, 255, 255, 0))
    low.setColorAt(1, ciudad.hsla(hue + 18, sat, 78, .42))
    p.setBrush(low)
    p.drawRect(box)
    p.setClipping(False)
    edge = QLinearGradient(0, 7, 0, 121)
    edge.setColorAt(0, QColor(255, 255, 255, 235))
    edge.setColorAt(.5, QColor(255, 255, 255, 90))
    edge.setColorAt(1, QColor(255, 255, 255, 150))
    p.setPen(QPen(edge, 2.4))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(shape)
    p.end()
    return out


def app_icon(app):
    """El icono de vidrio de esa aplicación (QIcon). Se calcula una vez y se guarda."""
    app = (app or '').removesuffix('.desktop')
    if app in _done:
        return _done[app]
    low = app.lower()
    own = next((name for part, name in OWN if part in low), None)
    if own:
        result = ciudad.icon(own)
    else:
        path = ciudad.CACHE / 'iconos' / (hashlib.sha1(f'{app}-{VERSION}'.encode()).hexdigest()[:20] + '.png')
        pix = QPixmap(str(path)) if path.is_file() else QPixmap()
        if pix.isNull():
            plain = source(app)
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
