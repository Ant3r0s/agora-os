"""Las notas: archivos .md normales en Documentos/Notas, que abre cualquier programa. Aquí solo se leen, se guardan y se buscan."""
import contextlib
import os
import re
import secrets
import time
from pathlib import Path

HOME = Path.home()
COLORS = {'ambar': '#f5b21d', 'coral': '#ff8f6b', 'mar': '#25c0c8', 'azul': '#5a8df0', 'malva': '#9b6be0', 'verde': '#7cc043'}
HEAD = re.compile(r'\A---\n(.*?)\n---\n?', re.S)
BOX = re.compile(r'^(\s*)[-*] \[( |x|X)\] (.*)$')


def folder():
    return (HOME / 'Documentos' if (HOME / 'Documentos').is_dir() else HOME / 'Documents') / 'Notas'


def bin_():
    return folder() / '.papelera'


def _read(path):
    try:
        raw = path.read_text(encoding='utf-8')
    except UnicodeDecodeError:
        return None
    m = HEAD.match(raw)
    meta = dict(re.findall(r'^(\w+): *(.*)$', m[1], re.M)) if m else {}
    text = raw[m.end():] if m else raw
    return {'ruta': str(path), 'id': meta.get('id') or '', 'color': meta.get('color') if meta.get('color') in COLORS else 'ambar', 'fija': meta.get('fija') == 'si', 'meta': m[0] if m else '', 'titulo': path.stem, 'texto': text.lstrip('\n'), 'at': path.stat().st_mtime,
            'faltan': sum(1 for x in text.splitlines() if (b := BOX.match(x)) and b[2] == ' ')}


def everything(words=''):
    from pedidos import plain
    want, out = plain(words).split(), []
    if folder().is_dir():
        for path in folder().glob('*.md'):
            with contextlib.suppress(OSError):
                if path.stat().st_size < 3_000_000 and (n := _read(path)) and all(w in plain(n['titulo'] + ' ' + n['texto']) for w in want):
                    out.append(n)
    return sorted(out, key=lambda n: (not n['fija'], -n['at']))


def one(ref):
    """Por su número o por su archivo."""
    return next((n for n in everything() if ref in (n['id'], n['ruta'])), None)


def _name(title, but=None):
    name = re.sub(r'[\\/:*?"<>|#^\[\]\x00-\x1f]+', ' ', ' '.join(title.split())).strip(' .')[:80] or 'Nota'
    path, k = folder() / f'{name}.md', 2
    while path.exists() and path != but:
        path, k = folder() / f'{name} {k}.md', k + 1
    return path


def save(note):
    """Guarda y devuelve la nota como ha quedado. Si otro programa la cambió mientras, la suya se conserva al lado."""
    folder().mkdir(parents=True, exist_ok=True)
    old = Path(note['ruta']) if note.get('ruta') else None
    ident, clash = note.get('id') or secrets.token_hex(6), ''
    title = ' '.join(str(note.get('titulo') or '').split()) or next((re.sub(r'^[#\-*\s\[\]x]+', '', x)[:60] for x in note['texto'].splitlines() if x.strip()), '') or 'Nota'
    path = old if old and old.stem == title else _name(title, old)
    if old and old.exists() and note.get('at') and old.stat().st_mtime - note['at'] > .01:
        other = _read(old)
        if other and other['texto'].strip() != note['texto'].strip() and other['texto'].strip() != str(note.get('base', '')).strip():
            twin = _name(f'{old.stem} (la otra versión)')
            twin.write_text(other['texto'], encoding='utf-8')
            clash = twin.name
    keep = [x for x in (HEAD.match(note.get('meta') or '') or [None, ''])[1].splitlines() if x and not re.match(r'(id|color|fija):', x)]     # lo que haya puesto Obsidian u otro no se toca
    head = '\n'.join(['---', *keep, f'id: {ident}', f"color: {note.get('color') or 'ambar'}", *(['fija: si'] if note.get('fija') else []), '---', ''])
    half = path.with_name(f'.{path.stem[:40]}.{os.getpid()}.tmp')
    half.write_text(head + note['texto'].rstrip() + '\n', encoding='utf-8')
    if old and old != path and old.exists():
        old.rename(path)
    half.replace(path)
    done = _read(path)
    if clash:
        done['choque'] = clash
    return done


def bin(ref):
    note = one(ref)
    if not note:
        return None
    bin_().mkdir(parents=True, exist_ok=True)
    away = bin_() / f"{int(time.time())} {Path(note['ruta']).name}"
    Path(note['ruta']).rename(away)
    return str(away), note


def back(away, note):
    path = _name(note['titulo'])
    Path(away).rename(path)
    return str(path)


def add_line(ref, line):
    note = one(ref)
    if note:
        note['texto'] = note['texto'].rstrip() + '\n' + line
        return save(note)
    return None


def pending(most=12):
    """Las casillas sin marcar de todas las notas."""
    return [{'nota': n['id'] or n['ruta'], 'titulo': n['titulo'], 'texto': b[3]} for n in everything() for x in n['texto'].splitlines() if (b := BOX.match(x)) and b[2] == ' ' and b[3].strip()][:most]
