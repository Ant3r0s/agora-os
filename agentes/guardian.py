#!/usr/bin/python
"""Red de seguridad de Nimbo. Solo biblioteca estándar: tiene que funcionar aunque todo lo demás esté roto.

    guardian.py inicio     anota qué versión está arrancando (lo llama Centro al abrirse)
    guardian.py bueno      confirma esa versión tras un rato funcionando
    guardian.py rescatar   lo llama systemd cuando Nimbo no consigue arrancar: vuelve a la última versión buena
La versión que falla no se pierde: queda en una rama «fallo-…» de cada repositorio.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HOME = Path.home()
CODE = HOME / '.local/share'
REPOS = ('taller', 'taller-agentes', 'nimbo-centro')
STATE = HOME / '.local/state/nimbo/guardian'
SELF = HOME / '.config/nimbo/guardian.py'
UNITS = ('taller-agentes', 'nimbo-centro')


def git(repo, *args, check=True):
    done = subprocess.run(['git', '-C', str(CODE / repo), '-c', 'user.name=Nimbo', '-c', 'user.email=nimbo@localhost', *args], capture_output=True, text=True, timeout=60)
    if check and done.returncode:
        raise RuntimeError(f'{repo}: git {args[0]}: {done.stderr.strip()[:200]}')
    return done.stdout.strip()


def snapshot():
    """Versión de cada repositorio, o None si hay cambios sin guardar."""
    now = {}
    for repo in REPOS:
        if git(repo, 'status', '--porcelain'):
            return None
        now[repo] = git(repo, 'rev-parse', 'HEAD')
    return now


def read(name):
    try:
        return json.loads((STATE / name).read_text())
    except (OSError, ValueError):
        return {}


def write(name, data):
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = STATE / (name + '.tmp')
    temporary.write_text(json.dumps(data))
    os.replace(temporary, STATE / name)


def tell(text):
    print(text, flush=True)
    write('aviso.json', {'at': time.time(), 'text': text})
    try:
        subprocess.run(['notify-send', '-a', 'Nimbo', '-u', 'critical', 'Nimbo · red de seguridad', text], timeout=5, capture_output=True)
    except (OSError, subprocess.SubprocessError):
        pass


def start():
    write('arranque.json', {'at': time.time(), 'version': snapshot()})


def good():
    """Se confirma lo que arrancó, no lo que haya ahora en disco."""
    version = read('arranque.json').get('version')
    if version:
        write('bueno.json', {'at': time.time(), 'version': version})
        source = CODE / 'taller/guardian.py'
        if snapshot() == version and source.is_file() and (not SELF.exists() or SELF.read_bytes() != source.read_bytes()):
            temporary = SELF.with_suffix('.tmp')
            temporary.write_bytes(source.read_bytes())
            os.replace(temporary, SELF)
    return version


def rescue(restart=True):
    last = read('rescate.json')
    if time.time() - last.get('at', 0) < 600:
        return tell('Nimbo sigue sin arrancar después de recuperar la versión anterior. Ya no lo reintento: mira «journalctl --user -u nimbo-centro -n 50».')
    write('rescate.json', {'at': time.time()})
    version = read('bueno.json').get('version')
    if not version:
        return tell('Nimbo no arranca y todavía no hay una versión buena anotada.')
    stamp, moved = time.strftime('fallo-%Y%m%d-%H%M%S'), []
    for repo in REPOS:
        dirty, head = git(repo, 'status', '--porcelain'), git(repo, 'rev-parse', 'HEAD')
        if not dirty and head == version[repo]:
            continue
        git(repo, 'cat-file', '-e', version[repo] + '^{commit}')
        if dirty:
            git(repo, 'add', '-A')
            git(repo, 'commit', '-qm', 'Cambios sin guardar cuando Nimbo dejó de arrancar')
        git(repo, 'branch', stamp)
        git(repo, 'reset', '--hard', '-q', version[repo])
        moved.append(repo)
    if restart:
        for unit in UNITS:
            subprocess.run(['systemctl', '--user', 'reset-failed', unit], capture_output=True, timeout=10)
            subprocess.run(['systemctl', '--user', 'restart', '--no-block', unit], capture_output=True, timeout=10)
    return tell(f'El último cambio no arrancaba. He vuelto a la última versión que funcionaba; el cambio queda guardado en la rama «{stamp}» de {", ".join(moved)}.' if moved else
                'Nimbo falló sin que hubiera cambiado su código. Lo he vuelto a arrancar.')


if __name__ == '__main__':
    {'inicio': start, 'bueno': good, 'rescatar': rescue}[sys.argv[1]]()
