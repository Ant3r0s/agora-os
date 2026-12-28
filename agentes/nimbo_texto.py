"""Copiar el texto de cualquier trozo de pantalla: marcas con el ratón y va al portapapeles. Todo en este PC."""
import os
import subprocess
import tempfile
from pathlib import Path

import nimbo_permisos as policy
import nimbo_recuerdos

R = Path(os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}'))


def bigger(path):
    """Las letras de pantalla son pequeñas para el lector: al doble acierta más."""
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QImage
    image = QImage(str(path))
    if image.isNull():
        raise RuntimeError('No llegó la captura')
    if image.width() < 2200:
        image.scaledToWidth(image.width() * 2, Qt.TransformationMode.SmoothTransformation).save(str(path))


def clip(text):
    done = subprocess.run(['qdbus6', 'org.kde.klipper', '/klipper', 'org.kde.klipper.klipper.setClipboardContents', text], capture_output=True, timeout=5)
    if done.returncode:
        subprocess.run(['wl-copy'], input=text.encode(), timeout=5, check=True)


def tidy(text):
    """Une los renglones cortados a mitad de frase y respeta listas y párrafos."""
    out = []
    for line in (x.strip() for x in text.splitlines()):
        if out and line and out[-1] and line[0].islower() and out[-1][-1] not in '.:;!?' and len(out[-1]) > 34:
            out[-1] = out[-1][:-1] + line if out[-1].endswith('-') else out[-1] + ' ' + line
        else:
            out.append(line)
    return '\n'.join(out).strip()


def pick(shot):
    """El selector de vidrio de Ágora."""
    import sys
    home = str(Path(__file__).resolve().parents[1] / 'nimbo-centro')
    if home not in sys.path:
        sys.path.append(home)
    from recorte_llamada import pick as ask
    return ask(shot)


def copy():
    """Devuelve el texto copiado, o '' si la persona cancela."""
    policy.require('pantalla', 'Copiar texto de la pantalla')
    need = nimbo_recuerdos.missing()
    if need:
        raise RuntimeError('Falta el lector de texto: ' + need)
    with tempfile.TemporaryDirectory(prefix='nimbo-texto-', dir=R) as folder:
        shot = Path(folder) / 'trozo.png'
        if not pick(shot):
            return ''
        bigger(shot)
        text = tidy(nimbo_recuerdos.read_text(shot))
    if not text:
        raise RuntimeError('Ahí no encuentro texto')
    clip(text)
    return text
