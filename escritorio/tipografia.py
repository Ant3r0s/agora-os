#!/usr/bin/env python3
"""Una letra nueva: verla escrita y, si te gusta, instalarla para ti solo.   tipografia.py archivo.ttf…"""
import shutil
import subprocess
import sys
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QFontDatabase, QKeySequence, QShortcut
from PyQt6.QtWidgets import QHBoxLayout, QLineEdit, QVBoxLayout

import casa
from archivos_piezas import behind
from casa import button, label
from vitral_piezas import column

APP = 'org.nimbo.Tipografia'
KINDS = ('.ttf', '.otf', '.ttc', '.otc')
SAMPLE = 'El pingüino Wenceslao hizo kilómetros bajo exhaustiva lluvia y frío.'


def shelf():
    """Donde van las tuyas, sin ser administrador."""
    return casa.HOME / '.local/share/fonts'


def there(path):
    """El archivo instalado que es ese mismo, si lo hay."""
    path = Path(path)
    if not shelf().is_dir():
        return None
    size = path.stat().st_size
    return next((f for f in shelf().rglob('*') if f.suffix.lower() in KINDS and f.is_file() and f.stat().st_size == size and f.read_bytes() == path.read_bytes()), None)


def install(path):
    path = Path(path)
    if found := there(path):
        return found
    to, k = shelf() / path.name, 2
    shelf().mkdir(parents=True, exist_ok=True)
    while to.exists():
        to, k = shelf() / f'{path.stem}-{k}{path.suffix}', k + 1
    shutil.copyfile(path, to)
    subprocess.run(['fc-cache', str(shelf())], capture_output=True, timeout=60)
    return to


def remove(path):
    """A la papelera, no borrada."""
    found = there(path)
    if found:
        subprocess.run(['gio', 'trash', str(found)], capture_output=True, timeout=20, check=True)
        subprocess.run(['fc-cache', str(shelf())], capture_output=True, timeout=60)


class Ventana(casa.Ventana):
    least = (420, 340)

    def __init__(self, shell, paths):
        super().__init__(shell, 'Tipografía', (680, 520))
        self.paths = [p for p in paths if Path(p).suffix.lower() in KINDS and Path(p).is_file()]
        box = QVBoxLayout(self)
        box.setContentsMargins(22, 18, 22, 16)
        box.setSpacing(10)
        self.name = label('', 'laminaTitulo', True)
        self.what = label('', 'muted', True)
        box.addWidget(self.name)
        box.addWidget(self.what)
        self.words = QLineEdit(SAMPLE)
        self.words.setAccessibleName('Escribe algo para verlo con esta letra')
        self.words.textChanged.connect(self.write)
        box.addWidget(self.words)
        area, self.rows = column()
        box.addWidget(area, 1)
        self.lines = []
        for size in (44, 30, 20, 15):
            line = label('', '', True)
            line.setProperty('alto', size)
            self.lines.append(line)
            self.rows.addWidget(line)
        self.rows.addStretch()
        foot = QHBoxLayout()
        foot.addStretch()
        self.b_go = button('Instalar', self.turn, '', 'primary')
        foot.addWidget(self.b_go)
        box.addLayout(foot)
        for keys in ('Escape', 'Ctrl+W'):
            QShortcut(QKeySequence(keys), self, self.close)
        self.families = []
        for path in self.paths[:20]:
            ident = QFontDatabase.addApplicationFont(path)
            self.families += QFontDatabase.applicationFontFamilies(ident) if ident >= 0 else []
        self.show_state()
        self.write()

    def show_state(self):
        good = bool(self.families)
        self.on = good and all(there(p) for p in self.paths)
        names = list(dict.fromkeys(self.families))
        self.name.setText(', '.join(names[:3]) + ('…' if len(names) > 3 else '') if good else 'Esto no es una letra que se pueda usar')
        self.what.setText(('Ya la tienes instalada.' if self.on else 'Al instalarla podrás elegirla en cualquier programa. Solo para ti.') if good else 'El archivo está dañado o es de otra clase.')
        self.b_go.setText('Quitarla' if self.on else 'Instalar' if len(self.paths) < 2 else f'Instalar las {len(self.paths)}')
        self.b_go.setVisible(good)
        self.words.setVisible(good)

    def write(self, *_):
        text = self.words.text() or SAMPLE
        for k, line in enumerate(self.lines):
            line.setVisible(bool(self.families))
            if self.families:
                size = line.property('alto')
                line.setStyleSheet(f'font-family:"{self.families[0]}";font-size:{size}px;background:transparent;')
                line.setText(text if k else 'Aa Ññ Gg 123')
                line.setAlignment(Qt.AlignmentFlag.AlignLeft)

    def turn(self):
        self.b_go.setEnabled(False)

        def ready(said):
            self.b_go.setEnabled(True)
            if isinstance(said, Exception):
                return self.say('No se ha podido. ' + str(said)[:120])
            self.show_state()
            self.say('Instalada. Los programas que ya estén abiertos la verán al reabrirlos.' if self.on else 'Quitada. Está en la papelera.')
        work = remove if self.on else install
        behind(self, lambda: [work(p) for p in self.paths] and None, ready)


class Programa(casa.Programa):
    app_id, key, name = APP, 'letras', 'Tipografia'

    def open(self, what=()):
        self.add(Ventana(self, [str(w) for w in what]))


if __name__ == '__main__':
    sys.exit(casa.start(Programa))
