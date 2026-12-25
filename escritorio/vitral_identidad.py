"""La cara de Ágora: foto, icono, fondos, bloqueo, arranque y acceso, todo desde la misma ciudad.

  python3 vitral_identidad.py            redibuja assets/, sddm/agoraia/ y arranque/
  python3 vitral_identidad.py --aplicar  y además lo pone en tu usuario (foto, icono, arranque)

Lo del acceso (SDDM) es del sistema: sddm/instalar.sh, con sudo.
"""
import os
import shutil
import sys
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QGuiApplication, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient

from vitral_ciudad import CX, CY, city, seal

HERE = Path(__file__).resolve().parent
HOUR = 'tarde'


def crop(width, height, zoom=1.0, dx=0, dy=0):
    """La ciudad encuadrada con la plaza en el centro."""
    src = city(HOUR)
    scale = max(width / src.width(), height / src.height()) * zoom
    w, h = width / scale, height / scale
    x = min(max(0, CX + dx - w / 2), src.width() - w)
    y = min(max(0, CY + dy - h / 2), src.height() - h)
    out = QImage(width, height, QImage.Format.Format_RGB32)
    p = QPainter(out)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.drawImage(QRectF(0, 0, width, height), src, QRectF(x, y, w, h))
    p.end()
    return out


def soften(image, times=16):
    """Desenfoque barato: reducir y volver a ampliar."""
    w, h = image.width(), image.height()
    smooth = Qt.TransformationMode.SmoothTransformation
    keep = Qt.AspectRatioMode.IgnoreAspectRatio
    small = image
    while small.width() > w // times:
        small = small.scaled(max(1, small.width() // 2), max(1, small.height() // 2), keep, smooth)
    while small.width() < w:
        small = small.scaled(min(w, small.width() * 2), min(h, small.height() * 2), keep, smooth)
    return small.scaled(w, h, keep, smooth).convertToFormat(QImage.Format.Format_RGB32)


def lock(width, height):
    """Para el bloqueo: el centro en penumbra, que ahí van el reloj y la contraseña de Plasma."""
    out = crop(width, height)
    blur = soften(out, 32).convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(blur)
    p.fillRect(blur.rect(), QColor(8, 26, 38, 120))
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
    veil = QRadialGradient(QPointF(0, 0), 1)
    veil.setColorAt(0, QColor(0, 0, 0, 255))
    veil.setColorAt(.62, QColor(0, 0, 0, 235))
    veil.setColorAt(1, QColor(0, 0, 0, 0))
    p.translate(width / 2, height * .47)
    p.scale(width * .46, height * .66)
    p.fillRect(QRectF(-3, -3, 6, 6), veil)
    p.end()
    p = QPainter(out)
    p.drawImage(0, 0, blur)
    p.end()
    return out


def face(size, shape='foto'):
    """El sello en su gota de vidrio. La foto es redonda; el icono, un cuadrado suave."""
    s = size * 4 if size < 128 else size * 2
    out = QImage(s, s, QImage.Format.Format_ARGB32_Premultiplied)
    out.fill(0)
    p = QPainter(out)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    m = s * (.015 if shape == 'foto' else .05)
    box = QRectF(m, m, s - 2 * m, s - 2 * m)
    path = QPainterPath()
    path.addEllipse(box) if shape == 'foto' else path.addRoundedRect(box, s * .24, s * .24)
    p.setClipPath(path)
    if size >= 128:
        p.drawImage(QRectF(0, 0, s, s), soften(crop(512, 512, 1.5), 16))
    base = QLinearGradient(0, 0, s, s)
    base.setColorAt(0, QColor(13, 74, 92, 225))
    base.setColorAt(.55, QColor(74, 62, 104, 205))
    base.setColorAt(1, QColor(205, 104, 78, 215))
    p.fillRect(QRectF(0, 0, s, s), base)
    seal(p, QPointF(s / 2, s / 2), s * .35, 1.2, .25, 'vidrio')
    light = QLinearGradient(0, 0, 0, s * .5)
    light.setColorAt(0, QColor(255, 255, 255, 70))
    light.setColorAt(1, QColor(255, 255, 255, 0))
    gloss = QPainterPath()
    gloss.addEllipse(QRectF(-s * .2, -s * .62, s * 1.4, s))
    p.fillPath(gloss, light)
    p.setClipping(False)
    rim = QLinearGradient(0, 0, s, s)
    for at, color in ((0, '#ffffff'), (.35, '#8fe9ff'), (.65, '#ffb3d1'), (1, '#ffe0a8')):
        rim.setColorAt(at, QColor(color))
    p.setBrush(Qt.BrushStyle.NoBrush)
    w = s * .016
    p.setPen(QPen(rim, w))
    box.adjust(w / 2, w / 2, -w / 2, -w / 2)
    p.drawEllipse(box) if shape == 'foto' else p.drawRoundedRect(box, s * .23, s * .23)
    p.end()
    return out.scaled(size, size, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)


def draw():
    assets, login, boot = HERE / 'assets', HERE / 'sddm/agoraia', HERE / 'arranque/contents/splash'
    for folder in (assets, login, boot):
        folder.mkdir(parents=True, exist_ok=True)
    crop(1920, 1080).save(str(assets / 'vitral-1080.png'))
    crop(1366, 768).save(str(assets / 'vitral-768.png'))
    lock(1920, 1080).save(str(assets / 'vitral-bloqueo.png'))
    face(512).save(str(assets / 'avatar.png'))
    crop(1920, 1080).save(str(login / 'login-bg.png'))
    soften(crop(1920, 1080), 32).save(str(login / 'login-blur.png'))
    crop(1920, 1080).save(str(boot / 'ciudad.jpg'), 'JPG', 90)
    for size in (32, 48, 64, 128, 256, 512):
        face(size, 'icono').save(str(assets / f'agoraia-{size}.png'))


def put(source, target):
    """Copia sin perder lo anterior: la primera vez guarda el original al lado."""
    target.parent.mkdir(parents=True, exist_ok=True)
    old = target.with_name(target.name + '.antes-de-vitral')
    if target.exists() and not old.exists():
        shutil.copy2(target, old)
    fresh = target.with_name(target.name + '.nuevo')
    shutil.copyfile(source, fresh)
    os.replace(fresh, target)


def apply():
    home, assets = Path.home(), HERE / 'assets'
    for name in ('.face', '.face.icon'):
        put(assets / 'avatar.png', home / name)
    for size in (32, 48, 64, 128, 256, 512):
        put(assets / f'agoraia-{size}.png', home / f'.local/share/icons/hicolor/{size}x{size}/apps/agoraia.png')
    boot = home / '.local/share/plasma/look-and-feel/org.agoraia.habitat'
    for source in sorted((HERE / 'arranque').rglob('*')):
        if source.is_file():
            put(source, boot / source.relative_to(HERE / 'arranque'))


if __name__ == '__main__':
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    app = QGuiApplication(sys.argv[:1])
    draw()
    if '--aplicar' in sys.argv:
        apply()
        print('Foto, icono y arranque puestos.')
