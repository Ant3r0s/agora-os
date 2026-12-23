"""Taller en paralelo: Codex y Claude hacen lo mismo a la vez, cada uno en su copia del proyecto. Tú eliges cuál se queda.

Tu proyecto no se toca hasta que eliges, y se puede deshacer. Gasta cuota de los dos.
"""
import json
import re
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path

import nimbo_agente as agente
import nimbo_permisos as policy

STATE = Path.home() / '.local/state/nimbo/duelos'
ENGINES = ('codex', 'claude')
LEAVE = {'.git', 'node_modules', '.venv', 'venv', '__pycache__', 'dist', 'build', '.next', 'target', '.cache'}
SIZE, COUNT = 300_000_000, 20_000


def git(folder, *args, data=None, ok=True):
    done = subprocess.run(['git', '-c', 'safe.directory=*', '-c', 'core.hooksPath=/dev/null', '-c', 'commit.gpgsign=false', '-c', 'core.autocrlf=false', '-C', str(folder), *args], input=data, capture_output=True, timeout=120)
    if ok and done.returncode:
        raise RuntimeError('Git: ' + done.stderr.decode(errors='replace').strip()[:240])
    return done.stdout if ok else done


def contents(project):
    """Archivos del proyecto: los que Git conoce o conocería; sin dependencias ni compilados."""
    project = Path(project)
    if git(project, 'rev-parse', '--is-inside-work-tree', ok=False).returncode == 0:
        names = [n for n in git(project, 'ls-files', '-coz', '--exclude-standard').decode(errors='surrogateescape').split('\0') if n]
    else:
        names, todo = [], [project]
        while todo:
            for p in todo.pop().iterdir():
                if p.is_symlink():
                    continue
                if p.is_dir():
                    if p.name not in LEAVE:
                        todo.append(p)
                else:
                    names.append(str(p.relative_to(project)))
                if len(names) > COUNT:
                    raise ValueError('Esa carpeta tiene demasiados archivos. Elige la del proyecto.')
    files = [n for n in dict.fromkeys(names) if (project / n).is_file() and not (project / n).is_symlink()]
    if len(files) > COUNT or sum((project / n).stat().st_size for n in files) > SIZE:
        raise ValueError('El proyecto pasa de 300 MB. Elige una carpeta más pequeña.')
    return files


class Solo(agente.Turn):
    """Un turno que no se releva: si uno se queda sin cuota, el otro no hace su parte."""
    def relay(self, why):
        raise RuntimeError(why)


def load(ident):
    if not re.fullmatch(r'd[0-9a-f]{12}', str(ident)):
        raise ValueError('Duelo no válido')
    return json.loads((STATE / ident / 'duelo.json').read_text())


LOCK = threading.Lock()


def update(ident, engine=None, **changes):
    with LOCK:
        row = load(ident)
        (row['partes'][engine] if engine else row).update(changes)
        policy._atomic(STATE / ident / 'duelo.json', row)
    return row


def listing():
    rows = []
    for path in STATE.glob('d*/duelo.json'):
        try:
            rows.append(json.loads(path.read_text()))
        except (OSError, ValueError):
            pass
    return sorted(rows, key=lambda r: -r['at'])[:20]


RUNNING = {}


def start(project, task, changed=lambda: None, turn=Solo):
    project, task = Path(project).expanduser().resolve(), task.strip()
    if not project.is_dir() or project == Path.home() or project in Path.home().parents:
        raise ValueError('Elige la carpeta de un proyecto, no toda tu carpeta personal')
    if not task:
        raise ValueError('Escribe qué quieres que hagan')
    if any(p['estado'] == 'trabajando' and (r['id'], e) in RUNNING for r in listing() for e, p in r['partes'].items()):
        raise ValueError('Ya hay un duelo en marcha')
    files = contents(project)
    if not files:
        raise ValueError('Esa carpeta está vacía')
    ident = 'd' + uuid.uuid4().hex[:12]
    home = STATE / ident
    home.mkdir(mode=0o700, parents=True)
    parts = {}
    for engine in ENGINES:
        copy = home / engine / project.name
        for name in files:
            target = copy / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(project / name, target)
        git(copy, 'init', '-q')
        git(copy, 'add', '-A', '-f')
        git(copy, '-c', 'user.name=Nimbo', '-c', 'user.email=nimbo@localhost', 'commit', '-q', '--allow-empty', '-m', 'Punto de partida')
        conv = agente.create('forge', copy, actual=False)
        agente.configure(conv['id'], mode='editar', title=('Codex' if engine == 'codex' else 'Claude') + ' · ' + ' '.join(task.split())[:50])
        parts[engine] = {'estado': 'trabajando', 'carpeta': str(copy), 'conv': conv['id'], 'texto': '', 'archivos': [], 'mas': 0, 'menos': 0, 'segundos': 0}
    policy._atomic(home / 'duelo.json', {'id': ident, 'proyecto': str(project), 'tarea': task[:4000], 'at': time.time(), 'elegido': '', 'partes': parts})

    def work(engine):
        part, t0 = parts[engine], time.monotonic()
        job = turn(agente.load(part['conv']), task + '\n\nTrabaja solo dentro de esta carpeta: es una copia del proyecto para este encargo. Las dependencias no están instaladas. '
                   'Al terminar, explica en pocas frases qué has hecho, cómo lo has comprobado y qué dudas quedan.', route=engine)
        RUNNING[ident, engine] = job
        try:
            answer, state = job.run(), 'terminado'
        except Exception as error:
            answer, state = str(error)[:400], 'fallo'
        if job.stopped.is_set():
            state = 'detenido'
        RUNNING.pop((ident, engine), None)
        update(ident, engine, estado=state, texto=answer[:6000], segundos=round(time.monotonic() - t0), **measure(part['carpeta']))
        changed()
    for engine in ENGINES:
        threading.Thread(target=work, args=(engine,), daemon=True).start()
    return ident


def measure(folder):
    git(folder, 'add', '-A')
    rows = [r.split('\t') for r in git(folder, 'diff', '--cached', '--numstat', 'HEAD').decode(errors='replace').splitlines()]
    return {'archivos': [r[-1] for r in rows][:200], 'mas': sum(int(r[0]) for r in rows if r[0].isdigit()), 'menos': sum(int(r[1]) for r in rows if r[1].isdigit())}


def patch(ident, engine, binary=True):
    folder = load(ident)['partes'][engine]['carpeta']
    git(folder, 'add', '-A')
    return git(folder, 'diff', '--cached', '--no-renames', '--no-ext-diff', *(['--binary'] if binary else []), 'HEAD')


def stop(ident):
    for (which, _), job in list(RUNNING.items()):
        if which == ident:
            job.stop()


def alive(row):
    """Marca como interrumpido lo que quedó a medias al cerrar Nimbo."""
    for engine, part in row['partes'].items():
        if part['estado'] == 'trabajando' and (row['id'], engine) not in RUNNING and time.time() - row['at'] > 20:
            part['estado'] = 'interrumpido'
    return row


def choose(ident, engine):
    """Lleva los cambios del elegido a tu proyecto. Si el proyecto ha cambiado y chocan, no toca nada."""
    row = load(ident)
    if engine not in ENGINES or row['elegido']:
        raise ValueError('Este duelo ya está decidido')
    project, change = Path(row['proyecto']), patch(ident, engine)
    if not change.strip():
        raise ValueError('No cambió ningún archivo')
    names = [n for n in git(row['partes'][engine]['carpeta'], 'diff', '--cached', '--no-renames', '--name-only', '-z', 'HEAD').decode(errors='surrogateescape').split('\0') if n]
    env_free = ['git', '-c', 'core.autocrlf=false', 'apply', '--binary', '--whitespace=nowarn']
    # Fuera del repositorio de la persona: así «git apply» trabaja con rutas de la carpeta elegida, sea o no la raíz.
    env = {'PATH': '/usr/bin:/bin:/usr/local/bin', 'GIT_CEILING_DIRECTORIES': str(project.parent), 'GIT_DIR': '/dev/null/no'}
    if subprocess.run([*env_free, '--check'], cwd=project, input=change, capture_output=True, timeout=60, env=env).returncode:
        raise RuntimeError('Tu proyecto ha cambiado desde que empezó el duelo y los cambios chocan. Las copias siguen ahí: ábrelas y elige a mano.')
    before = STATE / ident / 'antes'
    for name in names:
        if (project / name).is_file():
            (before / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(project / name, before / name)
    done = subprocess.run([*env_free], cwd=project, input=change, capture_output=True, timeout=60, env=env)
    if done.returncode:
        raise RuntimeError('No pude aplicar los cambios: ' + done.stderr.decode(errors='replace')[:200])
    update(ident, elegido=engine, tocados=names)
    return names


def undo(ident):
    row = load(ident)
    if not row['elegido']:
        raise ValueError('No hay nada que deshacer')
    project, before, after = Path(row['proyecto']), STATE / ident / 'antes', Path(row['partes'][row['elegido']]['carpeta'])
    for name in row['tocados']:            # si lo has tocado después, no se pisa
        now, then = project / name, after / name
        if now.is_file() != then.is_file() or now.is_file() and now.read_bytes() != then.read_bytes():
            raise RuntimeError(f'Has cambiado {name} después. No lo deshago para no perder tu trabajo.')
    for name in row['tocados']:
        if (before / name).is_file():
            (project / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(before / name, project / name)
        else:
            (project / name).unlink(missing_ok=True)
    update(ident, elegido='', tocados=[])


def forget(ident):
    row = load(ident)
    if any((ident, e) in RUNNING for e in ENGINES):
        raise ValueError('Detén antes el duelo')
    shutil.rmtree(STATE / row['id'])
