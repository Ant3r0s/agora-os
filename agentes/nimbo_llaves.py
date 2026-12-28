"""Edificios con llave: ese especialista solo ve las carpetas que le has dado.

No es una petición a la IA: el motor se lanza dentro de bubblewrap y lo demás de tu carpeta personal, para él,
no existe. A cambio pierde las herramientas de Ágora y del escritorio, que le dejarían salir por otra puerta.
Vale cuando hablas con ese edificio; si lo lanza otro para ayudarle, manda la llave de quien le llama.
"""
import json
import os
import re
import shutil
from pathlib import Path

import nimbo_permisos as policy
from nimbo_equipo import TEAM

HOME = Path.home()
FILE = HOME / '.config/nimbo/llaves.json'
RUN = Path(os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}'))
# Lo oculto que un motor necesita para funcionar. Lo que no esté aquí, tampoco existe para él.
NEEDS = ('.claude', '.claude.json', '.codex', '.npm-global', '.bun', '.cargo', '.gitconfig', '.config/git', '.local/bin', '.local/lib', '.local/share/claude', '.local/share/taller', '.local/share/nimbo-centro')
WRITES = ('.claude', '.claude.json', '.codex', '.local/state/nimbo/copias')


def rows():
    try:
        value = json.loads(FILE.read_text())
        return {k: [str(f) for f in v] for k, v in value.items() if k in TEAM and isinstance(v, list)}
    except (OSError, ValueError, AttributeError):
        return {}


def folders(slot):
    """Las carpetas de ese edificio, o None si no tiene llave."""
    return rows().get(slot)


def put(slot, chosen):
    """Lista de carpetas: echa la llave. None: la quita."""
    if slot not in TEAM:
        raise ValueError('Ese especialista no existe')
    value = rows()
    if chosen is None:
        value.pop(slot, None)
    else:
        for f in chosen:
            path = Path(f)
            if not path.is_dir():
                raise ValueError('Esa carpeta no existe: ' + str(f))
            if HOME.is_relative_to(path.resolve()):
                raise ValueError('Con esa carpeta lo vería todo. Elige una más concreta.')
            if any(p.startswith('.') for p in path.resolve().relative_to(HOME).parts) if path.resolve().is_relative_to(HOME) else False:
                raise ValueError('Las carpetas ocultas guardan claves y ajustes. Elige otra.')
        value[slot] = [str(Path(f).resolve()) for f in dict.fromkeys(chosen)]
    FILE.parent.mkdir(parents=True, exist_ok=True)
    policy._atomic(FILE, value)


def strip(args):
    """Sin el servidor de Ágora: maneja el escritorio y lanza encargos fuera de la llave."""
    out, k = [], 0
    while k < len(args):
        a = args[k]
        if a == '--mcp-config':
            out += [a, '{"mcpServers":{}}']
            k += 2
        elif a == '-c' and k + 1 < len(args) and str(args[k + 1]).startswith('mcp_servers.'):
            k += 2
        else:
            out.append(a)
            k += 1
    return out


def wrap(args, cwd, allowed, files=()):
    """La orden, encerrada. Lanza un error si no se puede encerrar: nunca se ejecuta sin llave."""
    exe = shutil.which('bwrap')
    if not exe:
        raise RuntimeError('No puedo echar la llave: falta bubblewrap.')
    cmd = [exe, '--ro-bind', '/', '/', '--dev', '/dev', '--proc', '/proc', '--unshare-pid', '--unshare-ipc', '--die-with-parent', '--tmpfs', '/tmp', '--tmpfs', '/var/tmp', '--tmpfs', str(HOME), '--tmpfs', '/run/user']
    for place in ('/media', '/mnt', '/run/media'):
        if Path(place).is_dir():
            cmd += ['--tmpfs', place]
    for name in NEEDS:
        path = HOME / name
        if path.exists() and name not in WRITES:
            cmd += ['--ro-bind', str(path), str(path)]
    for name in WRITES:
        path = HOME / name
        if name.endswith('copias'):
            path.mkdir(mode=0o700, parents=True, exist_ok=True)
        if path.exists():
            cmd += ['--bind', str(path), str(path)]
    for path in dict.fromkeys([*allowed, str(cwd)]):
        if Path(path).is_dir() and not HOME.is_relative_to(Path(path).resolve()):
            cmd += ['--bind', str(path), str(path)]
    for path in files:                                    # lo que adjuntas a mano sí lo ve
        if Path(path).is_file():
            cmd += ['--ro-bind', str(path), str(path)]
    return cmd + ['--unsetenv', 'DBUS_SESSION_BUS_ADDRESS', '--unsetenv', 'WAYLAND_DISPLAY', '--unsetenv', 'DISPLAY', '--unsetenv', 'SSH_AUTH_SOCK', '--chdir', str(cwd), '--', *map(str, strip(args))]


def guard(turn):
    """Le echa la llave a un turno si su edificio la tiene."""
    allowed = folders(turn.conv['slot'])
    if allowed is None:
        return turn
    spawn, home = turn.spawn, str(HOME / 'Documents/Taller/Especialistas' / turn.conv['slot'])

    def locked(args, env):
        cwd = str(Path(turn.conv['cwd']).resolve())
        inside = [*allowed, str(Path(home).resolve())]
        if not any(Path(cwd).is_relative_to(a) for a in inside):      # trabajaba fuera de su llave: a su taller
            Path(home).mkdir(parents=True, exist_ok=True)
            cwd = inside[-1]
            turn.conv['cwd'] = cwd
        return spawn(wrap(args, cwd, inside, turn.files), env)
    turn.spawn = locked
    turn.context = '\n'.join(filter(None, (turn.context, 'Trabajas con llave: de los archivos de la persona solo existen para ti estas carpetas: ' + ', '.join(allowed + [home]) + '. Si te piden algo de fuera, dilo y sugiere que te den esa carpeta en el botón Llave.')))
    return turn
