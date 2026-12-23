"""Lo que cada especialista ha aprendido. Se guarda solo con el visto bueno de la persona y se puede olvidar."""
import json
import re
import shutil
import time
from pathlib import Path

HOME = Path.home()
ROOT = HOME / '.config/nimbo/habilidades'
TOOLS = HOME / '.local/share/nimbo-habilidades'      # programas instalados por cada especialista, separados del sistema


def _name(text):
    from nimbo_capacidades import plain
    return re.sub(r'[^a-z0-9]+', '-', plain(text)).strip('-')[:50]


def folder(key):
    from nimbo_equipo import TEAM
    if key not in TEAM and key != 'centro':
        raise ValueError('Ese especialista no existe')
    return ROOT / key


def learned(key):
    rows = []
    for path in sorted(folder(key).glob('*.md')):
        text = path.read_text(errors='replace')
        info = re.match(r'<!--(.*?)-->', text, re.S)
        try:
            meta = json.loads(info[1]) if info else {}
        except ValueError:
            meta = {}
        rows.append({'id': path.stem, 'nombre': meta.get('nombre', path.stem), 'fuente': meta.get('fuente', ''), 'at': meta.get('at', 0), 'para': meta.get('para', ''),
                     'text': re.sub(r'^<!--.*?-->\s*', '', text, flags=re.S)})
    return rows


def save(key, nombre, para, instrucciones, fuente=''):
    ident = _name(nombre)
    if not ident or len(instrucciones.strip()) < 20:
        raise ValueError('La habilidad necesita un nombre y unas instrucciones')
    if len(instrucciones) > 12000:
        raise ValueError('Resume la habilidad: máximo 12.000 caracteres')
    base = folder(key)
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    meta = json.dumps({'nombre': nombre[:80], 'para': para[:200], 'fuente': fuente[:300], 'at': time.time()}, ensure_ascii=False).replace('-->', '')
    (base / (ident + '.md')).write_text(f'<!--{meta}-->\n{instrucciones.strip()}\n')
    return ident


def forget(key, ident):
    path = folder(key) / (_name(ident) + '.md')
    trash = ROOT / '.olvidadas'
    if path.is_file():
        trash.mkdir(parents=True, exist_ok=True)
        shutil.move(path, trash / f'{key}-{path.stem}-{int(time.time())}.md')
