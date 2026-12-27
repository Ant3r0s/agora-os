"""El color de cada carpeta. Va escrito en la propia carpeta: la sigue aunque le cambies el nombre o la muevas,
y lo leen igual Archivos, el escritorio y la ventana de abrir y guardar."""
import errno
import os
import re

MARK, USUAL = 'user.agora.color', '#4f9cf5'
PALETTE = (('Azul, el de siempre', ''), ('Cielo', '#7cc4f0'), ('Turquesa', '#25c0c8'), ('Verde', '#1fbf83'), ('Lima', '#9ccc3c'), ('Ámbar', '#f5b21d'),
           ('Coral', '#ff8f6b'), ('Rojo', '#ee4438'), ('Rosa', '#ee4f9b'), ('Violeta', '#9b6be0'), ('Pizarra', '#7d93a0'))
SIZES = (('pequeno', 'Pequeños'), ('normal', 'Normales'), ('grande', 'Grandes'))


def color_of(path):
    """El suyo, o nada si va con el de siempre."""
    try:
        value = os.getxattr(path, MARK).decode('ascii')
    except (OSError, UnicodeDecodeError):
        return ''
    return value if re.fullmatch('#[0-9a-f]{6}', value) else ''


def paint(paths, color):
    """Pone ese color a las carpetas; vacío, el de siempre. Devuelve lo que no ha podido ser, en palabras."""
    if color and not re.fullmatch('#[0-9a-f]{6}', color):
        raise ValueError('Ese color no vale.')
    failed = []
    for p in paths:
        try:
            if color:
                os.setxattr(p, MARK, color.encode())
            else:
                os.removexattr(p, MARK)
        except OSError as error:
            if error.errno == errno.ENODATA:             # ya iba sin color
                continue
            why = 'ese disco no guarda colores' if error.errno == errno.ENOTSUP else 'no tienes permiso' if error.errno in (errno.EACCES, errno.EPERM, errno.EROFS) else 'ya no está ahí' if error.errno == errno.ENOENT else error.strerror
            failed.append(f'{os.path.basename(p)}: {why}')
    return failed


def menu(parent, paths, chosen, title='Color'):
    """El submenú de vidrios. chosen(color) al elegir."""
    from PyQt6.QtCore import QRectF, Qt
    from PyQt6.QtGui import QIcon, QPainter, QPixmap
    from archivos_piezas import paint_folder
    now, sub = {color_of(p) for p in paths}, parent.addMenu(title)
    for name, color in PALETTE:
        pm = QPixmap(44, 44)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        paint_folder(p, QRectF(2, 2, 40, 40), color or USUAL)
        p.end()
        action = sub.addAction(QIcon(pm), name + ('  ✓' if now == {color} else ''), lambda c=color: chosen(c))
        action.setIconVisibleInMenu(True)
    return sub
