"""La ciudad en una imagen: el fondo del mando del móvil y las tarjetas de Telegram.

Se dibuja con QPainter sobre la misma imagen que ya usa el escritorio. No lleva nada privado: ni títulos ni textos de tus trabajos.
"""
import time

from PyQt6.QtCore import QBuffer, QIODevice, QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient

import vitral_ciudad as ciudad

W, H = 1200, 630


def jpeg(image, quality=82):
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, 'JPG', quality)
    return bytes(buffer.data())


def backdrop(hour):
    """La ciudad entera, sin nadie, para que el móvil le ponga encima lo que se mueve."""
    return jpeg(ciudad.city(hour).scaled(1920, 1080, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation))


def plate(p, box, hour, soft):
    """Una lámina de vidrio: lo de detrás borroso, un velo y el canto claro."""
    t, path = ciudad.HOURS[hour], QPainterPath()
    path.addRoundedRect(box, 26, 26)
    p.save()
    p.setClipPath(path)
    p.drawImage(QRectF(0, 0, W, H), soft)
    p.fillPath(path, QColor.fromRgbF(*t['glass'], .62))
    shine = QLinearGradient(box.topLeft(), box.bottomRight())
    shine.setColorAt(0, QColor(255, 255, 255, 60))
    shine.setColorAt(.4, QColor(255, 255, 255, 0))
    p.fillPath(path, shine)
    p.restore()
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(255, 255, 255, 150), 2))
    p.drawPath(path)


def card(hour, title, line='', bars=(), lit=(), focus=''):
    """Una tarjeta. bars: [(nombre, queda 0-100 o None, color)]; lit: edificios encendidos; focus: edificio que se mira de cerca."""
    city = ciudad.city(hour)
    if focus in ciudad.BY_ID:
        a = ciudad.BY_ID[focus]
        w = 760
        src = QRectF(a['x'] - w * .68, a['y'] - a['h'] * .7 - w * H / W * .5, w, w * H / W)
    else:
        src = QRectF(130, 130, 2300, 2300 * H / W)
    src.moveLeft(min(max(0, src.x()), ciudad.WW - src.width()))
    src.moveTop(min(max(0, src.y()), ciudad.WH - src.height()))
    image = QImage(W, H, QImage.Format.Format_RGB32)
    p = QPainter(image)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    p.drawImage(QRectF(0, 0, W, H), city, src)
    p.setPen(Qt.PenStyle.NoPen)
    for ident in {*lit, focus} & set(ciudad.BY_ID):
        a, z = ciudad.BY_ID[ident], W / src.width()
        at, r = QPointF((a['x'] - src.x()) * z, (a['y'] - a['h'] * .45 - src.y()) * z), 150 * z
        light = QRadialGradient(at, r)
        c = QColor(a['col']).lighter(125)
        c.setAlpha(190 if ident in lit else 90)
        light.setColorAt(0, c)
        c.setAlpha(0)
        light.setColorAt(1, c)
        p.setBrush(light)
        p.drawEllipse(at, r, r)
    p.end()
    soft = image.scaled(W // 24, H // 24, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation).scaled(W, H, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    ink = QColor('#f4f7f6' if ciudad.HOURS[hour]['dark'] else '#17323d')
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    tall = 132 + (24 if line else 0) + (58 if bars else 0)
    box = QRectF(34, H - tall - 34, 560 if focus else W - 68, tall)
    plate(p, box, hour, soft)
    ciudad.seal(p, QPointF(box.x() + 62, box.y() + 66), 34, .4, .5, ink.name())
    p.setPen(ink)
    p.setFont(ciudad.font(46, ciudad.QFont.Weight.Bold))
    p.drawText(QRectF(box.x() + 118, box.y() + 22, box.width() - 140, 62), Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextSingleLine, title)
    p.setFont(ciudad.font(25))
    p.drawText(QRectF(box.x() + 118, box.y() + 80, box.width() - 140, 40), Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextSingleLine, line)
    wide = (box.width() - 60 - 24 * (len(bars) - 1)) / max(1, len(bars))
    for k, (name, left, color) in enumerate(bars):
        x, y = box.x() + 30 + k * (wide + 24), box.bottom() - 74
        p.setPen(ink)
        p.setFont(ciudad.font(22))
        p.drawText(QRectF(x, y, wide, 30), Qt.AlignmentFlag.AlignVCenter, name + (f': queda {left:.0f} %' if left is not None else ''))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 70) if ciudad.HOURS[hour]['dark'] else QColor(20, 60, 70, 40))
        p.drawRoundedRect(QRectF(x, y + 36, wide, 14), 7, 7)
        if left:
            p.setBrush(QColor(color))
            p.drawRoundedRect(QRectF(x, y + 36, max(14, wide * min(100, left) / 100), 14), 7, 7)
    p.end()
    return image


VIEWS = {'panel': 'Ágora', 'motor': 'Quién piensa contigo', 'jobs': 'Trabajo en curso', 'jobs2': 'Tus encargos', 'pc': 'Tu PC', 'media': 'Sonido y brillo', 'open': 'Abrir en el PC', 'timed': 'Tareas programadas', 'memory': 'Memoria',
         'routine': 'Rutinas', 'perms': 'Permisos', 'city': 'La ciudad'}


def for_telegram(hub, view):
    """La tarjeta de una vista del bot, guardada en la carpeta privada de la sesión. '' si esa vista no lleva imagen."""
    import os
    from pathlib import Path

    import nimbo_routing
    import vitral
    name, _, extra = view.partition(':')
    hour, state = vitral.hour(), hub.state
    working = [k for k in hub.city_work(state) if k in ciudad.BY_ID]
    left = {k: next((w['remaining'] for w in (state.get(k + '_limits') or {}).get('windows', []) if w.get('minutes') == 300), None) for k in ('claude', 'codex')}
    if name == 'e' and extra in ciudad.BY_ID:
        a = ciudad.BY_ID[extra]
        image = card(hour, a['lugar'], a['hace'], (), working, extra)
    elif name in VIEWS:
        jobs = sum(j.get('status') in ('ejecutando', 'preparando') for j in (state.get('conversaciones') or []) + (state.get('encargos') or []))
        line = 'En reserva: no queda cuota' if hub.dark else f"Piensa con {nimbo_routing.label(nimbo_routing.selected())}. " + (f"{jobs} {'trabajo' if jobs == 1 else 'trabajos'} en marcha" if jobs else 'Todo en calma')
        if name == 'pc':
            s = state.get('sample') or {}
            bars = [('Memoria libre', 100 - s.get('mem', 0), '#22c08f'), ('Disco libre', 100 - s.get('disk', 0), '#4f7fd6')] + ([('Batería', s['battery'], '#f5b21d')] if s.get('battery') is not None else [])
        else:
            bars = [('Claude', left['claude'], ciudad.CLAUDE), ('ChatGPT', left['codex'], ciudad.GPT)] if name in ('panel', 'motor') else []
        image = card(hour, VIEWS[name], line, bars, working)
    else:
        return ''
    home = Path(os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}')) 
    for old in home.glob('nimbo-postal-*.jpg'):             # las que el bot no llegó a recoger
        if time.time() - old.stat().st_mtime > 60:
            old.unlink(missing_ok=True)
    path = home / f'nimbo-postal-{time.time_ns()}.jpg'
    path.touch(mode=0o600)
    path.write_bytes(jpeg(image, 86))
    return str(path)
