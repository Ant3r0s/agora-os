"""Discos y memorias: qué hay enchufado, cuánto queda, sacarlo sin miedo y dejarlo como nuevo.

    discos_motor.py aviso /dev/sdb1     lo que se dice arriba al enchufar una memoria
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KINDS = (('exfat', 'Para todo: Windows, Mac, teles y cámaras'), ('vfat', 'La más compatible, con archivos de hasta 4 GB'), ('ext4', 'Solo Linux, con permisos'))
SHOTS = 'sudo snapper -c root set-config ALLOW_USERS="$USER" SYNC_ACL=yes'
COLS = 'NAME,PATH,LABEL,FSTYPE,SIZE,MOUNTPOINTS,RM,HOTPLUG,TYPE,MODEL,TRAN,RO,UUID'


def run(args, seconds=60):
    return subprocess.run(args, capture_output=True, text=True, timeout=seconds, check=False)


def tree():
    try:
        return json.loads(run(['lsblk', '-J', '-b', '-o', COLS], 8).stdout)['blockdevices']
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        return []


def fold(rows):
    """[{dev, nombre, tamano, sistema, suelto, partes: [{dev, nombre, tipo, tamano, donde, libre}]}] a partir de lo que dice lsblk."""
    out = []
    for d in rows:
        if d.get('type') != 'disk' or (d.get('path') or '').startswith(('/dev/zram', '/dev/loop')) or not d.get('size'):
            continue
        parts, system = [], False
        for x in d.get('children') or [d]:
            spots = [m for m in x.get('mountpoints') or [] if m] + [m for y in x.get('children') or [] for m in y.get('mountpoints') or [] if m]
            mine = any(not m.startswith(('/run/media/', '/media/', '/mnt/')) for m in spots)
            system = system or mine
            if x.get('fstype') or spots:
                parts.append({'dev': x['path'], 'nombre': x.get('label') or '', 'tipo': x.get('fstype') or '', 'tamano': int(x.get('size') or 0), 'donde': '/' if '/' in spots else min(spots, key=len) if spots else '', 'sistema': mine, 'solo_leer': bool(x.get('ro'))})
        loose = not system and (bool(d.get('rm')) or bool(d.get('hotplug')) or d.get('tran') == 'usb')
        out.append({'dev': d['path'], 'nombre': ' '.join((d.get('model') or '').split()) or ('Memoria' if loose else 'Disco'), 'tamano': int(d['size']), 'sistema': system, 'suelto': loose, 'partes': parts})
    return sorted(out, key=lambda d: (not d['suelto'], not d['sistema'], d['dev']))


def disks():
    rows = fold(tree())
    for d in rows:
        for p in d['partes']:
            if p['donde']:
                try:
                    use = shutil.disk_usage(p['donde'])
                    p.update(libre=use.free, usado=use.used, total=use.total)
                except OSError:
                    pass
    return rows


def size(n):
    for unit in ('B', 'kB', 'MB', 'GB', 'TB'):
        if n < 1000 or unit == 'TB':
            return f'{n:.0f} {unit}' if unit in ('B', 'kB', 'MB') or n >= 100 else f'{n:.1f} {unit}'.replace('.', ',')
        n /= 1000
    return ''


def mount(dev):
    done = run(['udisksctl', 'mount', '-b', dev])
    if done.returncode:
        text = done.stderr
        if 'AlreadyMounted' in text or 'already mounted' in text:
            return next((p['donde'] for d in disks() for p in d['partes'] if p['dev'] == dev), '')
        raise ValueError('No se ha podido abrir. Puede que esté dañada o que necesite una contraseña.' if 'NotAuthorized' not in text else 'Hace falta tu permiso para abrir ese disco.')
    found = re.search(r' at (.+?)\.?$', done.stdout.strip())
    return found[1] if found else ''


def known(disk):
    """El disco tal y como está AHORA. Lo que se enseñó hace un rato ya no vale: puede haber otro en su sitio."""
    got = next((d for d in disks() if d['dev'] == disk['dev']), None)
    if not got:
        raise ValueError('Ese disco ya no está enchufado.')
    if (got['nombre'], got['tamano']) != (disk['nombre'], disk['tamano']):
        raise ValueError('En ese sitio hay ahora otro disco. No he tocado nada.')
    return got


def eject(disk):
    """Termina de escribir, lo suelta todo y le quita la corriente."""
    got = known(disk)
    if got['sistema'] or not got['suelto']:
        raise ValueError('Ese disco es del equipo: no se saca.')
    for p in got['partes']:
        if p['donde']:
            done = run(['udisksctl', 'unmount', '-b', p['dev']], 180)      # escribir lo pendiente puede tardar
            if done.returncode:
                raise ValueError('Algo lo está usando. Cierra lo que tengas abierto de ese disco y prueba otra vez.' if 'busy' in done.stderr.lower() else 'No se ha podido soltar. No lo saques todavía.')
    run(['udisksctl', 'power-off', '-b', got['dev']], 40)
    return got['nombre']


def ours(dev):
    """Segundo seguro, por otro camino: ¿algo de lo que usa el equipo ahora mismo vive en ese disco? En la duda, sí."""
    try:
        here = Path('/sys/block', Path(dev).name)
        if (here / 'removable').read_text().strip() != '1' and '/usb' not in str(here.resolve()):
            return True
        used = [line.split() for f in ('/proc/mounts', '/proc/swaps') for line in Path(f).read_text().splitlines()]
    except OSError:
        return True
    return any(r[0].startswith(dev) and not (len(r) > 1 and r[1].startswith(('/run/media/', '/media/', '/mnt/'))) for r in used if r)


def wipe(disk, kind, name):
    """Lo borra TODO y lo deja con una sola partición. Solo memorias y discos de quitar y poner, nunca los del equipo."""
    import dbus
    got = known(disk)
    if got['sistema'] or not got['suelto']:
        raise ValueError('Ese disco es del equipo: no se borra desde aquí.')
    if ours(got['dev']):
        raise ValueError('Ese disco lo está usando el equipo. No he tocado nada.')
    if kind not in dict(KINDS):
        raise ValueError('No conozco ese formato.')
    if not shutil.which({'exfat': 'mkfs.exfat', 'vfat': 'mkfs.vfat', 'ext4': 'mkfs.ext4'}[kind]):
        raise ValueError('A este equipo le falta el programa para ese formato. Elige otro.')
    for p in got['partes']:
        if p['donde'] and run(['udisksctl', 'unmount', '-b', p['dev']], 180).returncode:
            raise ValueError('Algo lo está usando. No he borrado nada.')
    name = re.sub(r'[^\w .-]', '', name).strip()[:11 if kind != 'ext4' else 16]
    bus = dbus.SystemBus()
    path = lambda dev: '/org/freedesktop/UDisks2/block_devices/' + ''.join(c if c.isalnum() and c.isascii() else f'_{ord(c):02x}' for c in dev.rpartition('/')[2])      # noqa: E731
    face = lambda dev, what: dbus.Interface(bus.get_object('org.freedesktop.UDisks2', path(dev)), 'org.freedesktop.UDisks2.' + what)      # noqa: E731
    try:
        face(got['dev'], 'Block').Format('gpt' if kind == 'ext4' else 'dos', dbus.Dictionary({}, signature='sv'), timeout=120)
        opts = dbus.Dictionary({'label': dbus.String(name.upper() if kind == 'vfat' else name), 'take-ownership': dbus.Boolean(kind == 'ext4')}, signature='sv')
        face(got['dev'], 'PartitionTable').CreatePartitionAndFormat(dbus.UInt64(0), dbus.UInt64(0), '', '', dbus.Dictionary({}, signature='sv'), kind, opts, timeout=600)
    except dbus.DBusException as error:
        raise ValueError('No has dado permiso. No he borrado nada.' if 'NotAuthorized' in str(error.get_dbus_name()) else 'Se ha quedado a medias. Vuelve a intentarlo o prueba en otro puerto.') from None
    return name


# ---------- volver atrás ----------
def shots():
    """Los puntos de restauración que guarda el equipo. None si no hay, 'cerrado' si hay pero no se dejan leer."""
    if not shutil.which('snapper') or not Path('/etc/snapper/configs/root').exists():
        return None
    done = run(['snapper', '--jsonout', '-c', 'root', 'list', '--columns', 'number,date,description,cleanup,type'], 20)
    if done.returncode:
        return 'cerrado'
    try:
        rows = json.loads(done.stdout)['root']
    except (ValueError, KeyError):
        return 'cerrado'
    return [{'n': r['number'], 'at': r.get('date') or '', 'que': r.get('description') or '', 'tipo': r.get('type') or ''} for r in rows if r['number']][::-1]


def shot(words):
    if run(['snapper', '-c', 'root', 'create', '-c', 'number', '-d', ' '.join(words.split())[:60] or 'Guardado desde Ágora'], 60).returncode:
        raise ValueError('No se ha podido guardar el punto.')


# ---------- al enchufar ----------
def tell(dev):
    """El aviso de arriba, con sus dos botones."""
    import time
    found = None
    for _ in range(8):                                   # la etiqueta tarda un momento en leerse
        found = next(((d, p) for d in disks() for p in d['partes'] if p['dev'] == dev and d['suelto'] and not p['sistema']), None)
        if found:
            break
        time.sleep(.5)
    if not found:
        return
    disk, part = found
    name = part['nombre'] or disk['nombre']
    got = run(['notify-send', '-a', 'Discos', '-i', 'drive-removable-media', '-t', '12000', '-A', 'abrir=Abrir', '-A', 'sacar=Sacar', '--', name, f"Has enchufado una memoria de {size(part['tamano'])}."], 120).stdout.strip()
    try:
        if got == 'abrir':
            where = mount(dev)
            subprocess.Popen(['systemd-run', '--user', '--scope', '--quiet', '--collect', '/usr/bin/python', str(HERE / 'archivos.py'), where], start_new_session=True)
        elif got == 'sacar':
            eject(disk)
            run(['notify-send', '-a', 'Discos', '-t', '6000', '--', 'Ya puedes sacarla', name], 10)
    except ValueError as error:
        run(['notify-send', '-a', 'Discos', '--', name, str(error)], 10)


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == 'aviso' and re.fullmatch(r'/dev/[\w-]+', sys.argv[2]):
        os.umask(0o077)
        tell(sys.argv[2])
    else:
        print(__doc__)
