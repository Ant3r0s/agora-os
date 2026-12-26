"""Los lazos: lo que une una cita con un correo, una nota con una foto, una persona con todo lo suyo. Se guarda en este PC.

Cada programa manda aquí sus cosas con `une`, y con `de` sabe qué hay al otro lado. Una cosa es (clase, referencia, título).
"""
import contextlib
import json
import sqlite3
import subprocess
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILE = Path.home() / '.local/share/nimbo-lazos/lazos.sqlite'
# clase: (cómo se llama, icono, programa que la abre)
KINDS = {'correo': ('Correo', 'correo', 'correo.py'), 'cita': ('Cita', 'agenda', 'agenda.py'), 'nota': ('Nota', 'notas', 'notas.py'), 'persona': ('Persona', 'contactos', 'contactos.py'),
         'foto': ('Foto', 'fotos', 'fotos.py'), 'cancion': ('Música', 'musica', 'melodia.py'), 'archivo': ('Archivo', 'archivos', 'visor.py'), 'web': ('Web', 'navegador', 'navegador.py'), 'charla': ('Conversación', 'claude', '')}


def _db():
    FILE.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fresh = not FILE.exists()
    db = sqlite3.connect(FILE, timeout=4)
    if fresh:
        FILE.chmod(0o600)
    db.row_factory = sqlite3.Row
    db.executescript('''CREATE TABLE IF NOT EXISTS cosas(clase TEXT, ref TEXT, titulo TEXT, at REAL, PRIMARY KEY(clase, ref));
        CREATE TABLE IF NOT EXISTS lazos(a_clase TEXT, a_ref TEXT, b_clase TEXT, b_ref TEXT, at REAL, quien TEXT, PRIMARY KEY(a_clase, a_ref, b_clase, b_ref));
        CREATE INDEX IF NOT EXISTS por_b ON lazos(b_clase, b_ref);''')
    return db


def good(thing):
    kind, ref, title = (*thing, '')[:3]
    if kind not in KINDS or not ref:
        raise ValueError('No sé qué es eso.')
    return kind, str(ref)[:1200], ' '.join(str(title or '').split())[:200]


def une(a, b, who=''):
    """Un lazo entre dos cosas. Da igual el orden."""
    a, b = good(a), good(b)
    if a[:2] == b[:2]:
        return False
    first, second = sorted((a, b), key=lambda x: x[:2])
    with contextlib.closing(_db()) as db, db:
        for kind, ref, title in (a, b):
            db.execute("INSERT INTO cosas VALUES(?,?,?,?) ON CONFLICT(clase, ref) DO UPDATE SET titulo=CASE WHEN excluded.titulo<>'' THEN excluded.titulo ELSE titulo END", (kind, ref, title, time.time()))
        return db.execute('INSERT OR IGNORE INTO lazos VALUES(?,?,?,?,?,?)', (*first[:2], *second[:2], time.time(), who)).rowcount > 0


def corta(a, b):
    with contextlib.closing(_db()) as db, db:
        for x, y in ((a, b), (b, a)):
            db.execute('DELETE FROM lazos WHERE a_clase=? AND a_ref=? AND b_clase=? AND b_ref=?', (*x[:2], *y[:2]))


def de(kind, ref):
    """Lo unido a esa cosa, lo último primero: [{clase, ref, titulo, at}]."""
    if not FILE.exists():
        return []
    with contextlib.closing(_db()) as db:
        rows = db.execute('''SELECT c.clase, c.ref, c.titulo, l.at FROM lazos l JOIN cosas c ON (c.clase=l.b_clase AND c.ref=l.b_ref) WHERE l.a_clase=? AND l.a_ref=?
            UNION SELECT c.clase, c.ref, c.titulo, l.at FROM lazos l JOIN cosas c ON (c.clase=l.a_clase AND c.ref=l.a_ref) WHERE l.b_clase=? AND l.b_ref=? ORDER BY 4 DESC LIMIT 80''', (kind, ref, kind, ref)).fetchall()
    return [dict(r) for r in rows]


def llama(kind, ref, title):
    """La cosa ha cambiado de nombre."""
    if FILE.exists():
        with contextlib.closing(_db()) as db, db:
            db.execute('UPDATE cosas SET titulo=? WHERE clase=? AND ref=?', (' '.join(title.split())[:200], kind, ref))


def olvida(kind, ref):
    if FILE.exists():
        with contextlib.closing(_db()) as db, db:
            db.execute('DELETE FROM lazos WHERE (a_clase=? AND a_ref=?) OR (b_clase=? AND b_ref=?)', (kind, ref, kind, ref))
            db.execute('DELETE FROM cosas WHERE clase=? AND ref=?', (kind, ref))


def pares(since=0):
    """Cuántos lazos hay entre cada par de clases: los puentes que dibuja la ciudad."""
    if not FILE.exists():
        return {}
    with contextlib.closing(_db()) as db:
        return {(r[0], r[1]): r[2] for r in db.execute('SELECT a_clase, b_clase, COUNT(*) FROM lazos WHERE at>=? GROUP BY 1, 2', (since,))}


# En qué edificio de la ciudad vive cada cosa.
HOME = {'correo': 'redactor', 'cita': 'producto', 'nota': 'research', 'persona': 'redes', 'foto': 'ilustrador', 'cancion': 'media', 'archivo': 'files', 'web': 'web', 'charla': 'plaza'}


def puentes(most=9):
    """[(edificio, edificio, cuántos lazos, clase, clase)], los más usados primero."""
    rows = sorted(pares().items(), key=lambda r: -r[1])
    return [(HOME[a], HOME[b], n, a, b) for (a, b), n in rows if a in HOME and b in HOME and HOME[a] != HOME[b]][:most]


def ultimos(most=12):
    if not FILE.exists():
        return []
    with contextlib.closing(_db()) as db:
        return [dict(r) for r in db.execute('''SELECT a.clase ac, a.ref ar, a.titulo at1, b.clase bc, b.ref br, b.titulo bt, l.at, l.quien FROM lazos l JOIN cosas a ON a.clase=l.a_clase AND a.ref=l.a_ref
            JOIN cosas b ON b.clase=l.b_clase AND b.ref=l.b_ref ORDER BY l.at DESC LIMIT ?''', (most,))]


def _run(args):
    subprocess.Popen(['systemd-run', '--user', '--scope', '--quiet', '--collect', *map(str, args)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def orden(program, what):
    """Una orden a un programa de Ágora: si no está abierto, se abre."""
    _run(['/usr/bin/python', HERE / program, '--orden', json.dumps(what, ensure_ascii=False)])


def abre(kind, ref):
    if kind == 'charla':
        return subprocess.run(['qdbus6', 'org.nimbo.Centro', '/Centro', 'org.nimbo.Centro.Charla', ref], capture_output=True, timeout=6, check=False)
    if kind in ('archivo', 'web'):
        if kind == 'web' and not ref.startswith(('http://', 'https://')):
            raise ValueError('Esa dirección no es de una web.')
        return _run(['/usr/bin/python', HERE / 'navegador.py', ref] if kind == 'web' else ['gio', 'open', ref])
    return orden(KINDS[kind][2], {'abre': ref})


def nueva(kind, first, une_a=None):
    """Una cita, nota o persona nueva a medio rellenar, ya unida a lo que tienes delante."""
    return orden(KINDS[kind][2], {'nueva': first, 'une': list(une_a) if une_a else None})
