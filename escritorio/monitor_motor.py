"""Qué programas hay en marcha, cuánto gastan y cómo cerrarlos sin romper nada."""
import contextlib
import os
import re
import signal
import time
from pathlib import Path

import psutil

ME = os.getuid()
# Sin estos no hay escritorio, sonido o sesión: se enseñan, pero no se cierran desde aquí.
BASE = {'systemd', '(sd-pam)', 'kwin_wayland', 'kwin_wayland_wrapper', 'plasmashell', 'startplasma-wayland', 'Xwayland', 'dbus-broker', 'dbus-broker-launch', 'dbus-daemon', 'pipewire', 'pipewire-pulse', 'wireplumber', 'gnome-keyring-daemon', 'ksecretd', 'kwalletd6',
        'ksmserver', 'kded6', 'kaccess', 'polkit-kde-authentication-agent-1', 'org_kde_powerdevil', 'kactivitymanagerd', 'xdg-desktop-portal', 'xdg-desktop-portal-kde', 'xdg-desktop-portal-gtk', 'xdg-document-portal', 'xdg-permission-store', 'at-spi-bus-launcher', 'at-spi2-registryd',
        'gvfsd', 'dconf-service', 'xembedsniproxy', 'gmenudbusmenuproxy', 'sddm-helper', 'kglobalacceld', 'login', 'ydotoold'}
OWN = {'archivos.py': ('Archivos', 'org.nimbo.Archivos'), 'navegador.py': ('Navegador', 'org.nimbo.Navegador'), 'terminal.py': ('Terminal', 'org.nimbo.Terminal'), 'visor.py': ('Visor', 'org.nimbo.Visor'), 'correo.py': ('Correo', 'org.nimbo.Correo'),
       'editor.py': ('Editor', 'org.nimbo.Editor'), 'monitor.py': ('Monitor', 'org.nimbo.Monitor'), 'capturas.py': ('Capturas', 'org.nimbo.Capturas'), 'agenda.py': ('Agenda', 'org.nimbo.Agenda'), 'notas.py': ('Notas', 'org.nimbo.Notas'),
       'contactos.py': ('Contactos', 'org.nimbo.Contactos'), 'melodia.py': ('Música', 'org.nimbo.Musica'), 'fotos.py': ('Fotos', 'org.nimbo.Fotos'), 'hoy.py': ('Hoy', 'org.nimbo.Hoy'),
       'ajustes.py': ('Ajustes', 'org.nimbo.Ajustes'), 'calculadora.py': ('Calculadora', 'org.nimbo.Calculadora'), 'mensajes.py': ('Mensajes', 'org.nimbo.Mensajes'), 'tipografia.py': ('Tipografía', 'org.nimbo.Tipografia'), 'reloj.py': ('Reloj', 'org.nimbo.Reloj'), 'llaves.py': ('Llaves', 'org.nimbo.Llaves'), 'discos.py': ('Discos', 'org.nimbo.Discos'), 'tienda.py': ('Tienda', 'org.nimbo.Tienda'), 'cielo.py': ('El Tiempo', 'org.nimbo.Tiempo'), 'pizarra.py': ('Pizarra', 'org.nimbo.Pizarra'), 'emojis.py': ('Emojis', 'org.nimbo.Emojis'), 'cerca.py': ('Compartir cerca', 'org.nimbo.Cerca'), 'elegir.py': ('Abrir y guardar', 'org.nimbo.Elegir'), 'bienvenida.py': ('Bienvenida', 'org.nimbo.Bienvenida')}
SELF = re.compile(r'nimbo-(centro|isla|gota|habitantes|gestos|espacios|telegram|dia|marea|bandeja)|taller-')
_seen, _names = {}, {}


def desktop_names():
    """{programa: (nombre, icono)} de los lanzadores instalados."""
    if not _names:
        from gi.repository import Gio
        for a in Gio.AppInfo.get_all():
            with contextlib.suppress(Exception):
                exe = os.path.basename(a.get_executable() or '')
                icon = a.get_icon().to_string() if a.get_icon() else ''
                if exe and exe not in ('python', 'python3', 'env', 'sh', 'bash', 'flatpak', 'gtk-launch', 'systemd-run'):
                    _names.setdefault(exe, (a.get_name(), icon))
                _names.setdefault('id:' + (a.get_id() or '').removesuffix('.desktop').lower(), (a.get_name(), icon))
        _names.setdefault('', ('', ''))
    return _names


def _unit(pid):
    with contextlib.suppress(OSError):
        path = Path(f'/proc/{pid}/cgroup').read_text().rpartition('::')[2].strip()
        return re.sub(r'\\x([0-9a-f]{2})', lambda m: chr(int(m[1], 16)), path.rsplit('/', 1)[-1])
    return ''


def _who(p, unit):
    """(clave, nombre, icono, si es del sistema)"""
    names, comm, args = desktop_names(), p['name'] or '?', p['cmdline'] or []
    if SELF.search(unit):
        return 'agora', 'Ágora', 'org.nimbo.Centro', True
    if comm in BASE or unit.startswith(('plasma-', 'dbus-', 'xdg-', 'pipewire', 'gvfs', 'init.scope')):
        return 'escritorio', 'Escritorio', 'plasma', True
    for a in args[:4]:
        if os.path.basename(a) in OWN:
            name, app = OWN[os.path.basename(a)]
            return name.lower(), name, app, False
    m = re.match(r'app-(?:flatpak-)?(.+?)(?:-[0-9a-f]+|@.*)?\.(?:scope|service)$', unit)
    if m:
        found = names.get('id:' + m[1].lower())
        if found:
            return found[0].lower(), *found, False
    found = names.get(comm) or names.get(os.path.basename(args[0]) if args else '')
    if found:
        return found[0].lower(), *found, False
    if comm.startswith('python') and len(args) > 1:
        script = 'Python' if '-c' in args[1:3] else next((os.path.basename(a) for a in args[1:] if not a.startswith('-')), 'Python')
        return 'py:' + script, script, 'text-x-python', False
    return comm, comm, '', False


def look():
    """{'grupos': [...], 'total': {...}}. La CPU es del rato entre dos miradas."""
    now, groups, owner, new = time.monotonic(), {}, {}, {}
    rows = {}
    for p in psutil.process_iter(['pid', 'ppid', 'name', 'cmdline', 'uids', 'create_time', 'cpu_times', 'memory_info']):
        i = p.info
        if i['uids'] and i['uids'].real == ME and i['memory_info'] and i['cpu_times']:
            rows[i['pid']] = i
    for pid, i in rows.items():
        owner[pid] = _who(i, _unit(pid))
    for pid, i in rows.items():
        key, name, icon, base = owner[pid]
        up = i['ppid']                                   # un ayudante sin nombre propio va con quien lo abrió
        if not base and not icon and up in owner and owner[up][0] not in ('escritorio', 'agora'):
            for _ in range(6):
                if up in owner and (owner[up][2] or owner[up][3]):
                    key, name, icon, base = owner[up]
                    break
                up = rows[up]['ppid'] if up in rows else 0
        g = groups.setdefault(key, {'clave': key, 'nombre': name, 'icono': icon, 'base': base, 'memoria': 0, 'comun': 0, 'cpu': 0.0, 'pids': []})
        m, used = i['memory_info'], i['cpu_times'].user + i['cpu_times'].system
        g['memoria'] += max(0, m.rss - m.shared)
        g['comun'] = max(g['comun'], m.shared)
        mark = (pid, i['create_time'])
        old = _seen.get(mark)
        if old and now > old[0]:
            g['cpu'] += max(0, used - old[1]) / (now - old[0]) * 100
        new[mark] = (now, used)
        g['pids'].append([pid, i['create_time']])
    _seen.clear()
    _seen.update(new)
    for g in groups.values():
        g['memoria'] += g.pop('comun')
        g['cpu'] /= os.cpu_count() or 1
        g['ventana'] = 0
    ram, swap = psutil.virtual_memory(), psutil.swap_memory()
    return {'grupos': sorted(groups.values(), key=lambda g: -g['memoria']),
            'total': {'usada': ram.total - ram.available, 'ram': ram.total, 'cambio': swap.used, 'cambio_total': swap.total, 'cpu': psutil.cpu_percent(), 'calor': heat(), 'disco': psutil.disk_usage(str(Path.home())), 'grafica': graphics(), 'bateria': psutil.sensors_battery()}}


def heat():
    with contextlib.suppress(Exception):
        rows = psutil.sensors_temperatures()
        for name in ('k10temp', 'coretemp', 'zenpower', 'acpitz'):
            if rows.get(name):
                return max(t.current for t in rows[name])
    return None


def graphics():
    """(memoria usada, total, carga) de la gráfica, si lo cuenta."""
    for card in Path('/sys/class/drm').glob('card[0-9]/device'):
        with contextlib.suppress(OSError, ValueError):
            busy = card / 'gpu_busy_percent'
            return int((card / 'mem_info_vram_used').read_text()), int((card / 'mem_info_vram_total').read_text()), int(busy.read_text()) if busy.exists() else None
    return None


def end(group, force=False):
    """Pide a sus procesos que acaben. Solo los que se vieron: un número reutilizado por otro programa no cuenta."""
    if group['base']:
        raise ValueError('Es parte del escritorio.')
    alive, mine = [], {os.getpid(), *(p.pid for p in psutil.Process().parents())}
    for pid, born in group['pids']:
        with contextlib.suppress(psutil.Error):
            p = psutil.Process(pid)
            if p.create_time() == born and p.uids().real == ME and pid not in mine:
                alive.append(p)
    pids = {p.pid for p in alive}
    tops = alive if force else [p for p in alive if p.ppid() not in pids] or alive      # al de arriba: él cierra a los suyos y guarda
    for p in tops:
        with contextlib.suppress(psutil.Error):
            p.send_signal(signal.SIGKILL if force else signal.SIGTERM)
    return len(tops)


def left(group):
    out = 0
    for pid, born in group['pids']:
        with contextlib.suppress(psutil.Error):
            p = psutil.Process(pid)
            out += p.create_time() == born and p.status() != psutil.STATUS_ZOMBIE
    return out
