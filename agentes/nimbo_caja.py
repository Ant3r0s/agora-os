"""Caja negra: cada 10 segundos apunta cómo va el PC. Tras un cuelgue, dice qué pasaba justo antes.

Solo nombres de programas y números. Unas 20 horas, unos 3 MB. A KWin se le pregunta «¿estás?», sin cargarle nada.
"""
import json
import os
import time
from pathlib import Path

HOME = Path.home()
PATH = HOME / '.local/state/nimbo/caja.jsonl'
MOST = 1_500_000
SLOW = 2500                                           # ms sin contestar para llamarlo ahogo


def boot():
    try:
        return Path('/proc/sys/kernel/random/boot_id').read_text().strip()[:8]
    except OSError:
        return ''


def pressure(kind):
    """Cuánto tiempo, en %, hay programas parados esperando memoria, CPU o disco (media de 10 s)."""
    try:
        return float(Path('/proc/pressure/' + kind).read_text().split('avg10=')[1].split()[0])
    except (OSError, IndexError, ValueError):
        return 0.0


def heat():
    import psutil
    try:
        rows = [t.current for name, group in psutil.sensors_temperatures().items() for t in group if name in ('k10temp', 'coretemp', 'zenpower', 'cpu_thermal', 'amdgpu')]
        return round(max(rows)) if rows else None
    except (AttributeError, OSError):
        return None


def ping(wait=4000):
    """Milisegundos que tarda KWin en contestar; -1 si no contesta."""
    from gi.repository import Gio, GLib
    start = time.monotonic()
    try:
        Gio.bus_get_sync(Gio.BusType.SESSION).call_sync('org.kde.KWin', '/KWin', 'org.freedesktop.DBus.Peer', 'Ping', None, None, Gio.DBusCallFlags.NO_AUTO_START, wait, None)
    except GLib.Error as error:
        if 'NoReply' in str(error) or 'imeout' in str(error).lower() or 'agotado' in str(error).lower() or time.monotonic() - start > wait / 1000 - .2:
            return -1
        return None                                   # aquí no hay KWin
    return round((time.monotonic() - start) * 1000)


def look(count=3):
    """Los que más RAM y CPU gastan, sumando los procesos de cada programa. La CPU sale de la vuelta anterior."""
    import psutil
    now, groups, fresh = time.monotonic(), {}, {}
    old, span = getattr(look, 'old', {}), now - getattr(look, 'at', now)
    for p in psutil.process_iter(['pid', 'name', 'memory_info', 'cpu_times']):
        info = p.info
        if not info['memory_info']:
            continue
        spent = sum(info['cpu_times'][:2]) if info['cpu_times'] else 0
        fresh[info['pid']] = spent
        row = groups.setdefault(info['name'] or '?', [0, 0.0])
        row[0] += info['memory_info'].rss
        if span > 1 and info['pid'] in old:
            row[1] += max(0, spent - old[info['pid']]) / span * 100
    look.old, look.at = fresh, now
    ram = sorted(groups.items(), key=lambda g: -g[1][0])[:count]
    cpu = sorted(groups.items(), key=lambda g: -g[1][1])[:count]
    return [[n, round(v[0] / 2**20)] for n, v in ram], [[n, round(v[1])] for n, v in cpu if v[1] >= 5]


def sample(asked=ping):
    import psutil
    memory, swap = psutil.virtual_memory(), psutil.swap_memory()
    ram, cpu = look()
    return {'at': round(time.time()), 'arranque': boot(), 'libre': round(memory.available / 2**20), 'swap': round(swap.used / 2**20), 'carga': round(os.getloadavg()[0], 1), 'espera': [pressure('cpu'), pressure('memory'), pressure('io')],
            'grados': heat(), 'kwin': asked(), 'ram': ram, 'cpu': cpu}


def bad(row):
    return row.get('kwin') == -1 or (row.get('kwin') or 0) > SLOW or row['libre'] < 350 or row['espera'][1] > 25


def write(row):
    PATH.parent.mkdir(parents=True, exist_ok=True)
    if PATH.exists() and PATH.stat().st_size > MOST:
        os.replace(PATH, PATH.with_suffix('.anterior.jsonl'))
    with open(PATH, 'a') as f:
        f.write(json.dumps(row, separators=(',', ':')) + '\n')
        if bad(row):                                  # si la cosa va mal, que llegue al disco ya
            f.flush()
            os.fsync(f.fileno())


def rows():
    out = []
    for path in (PATH.with_suffix('.anterior.jsonl'), PATH):
        try:
            for line in path.read_text(errors='replace').splitlines():
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass                               # la línea cortada por el apagón
        except OSError:
            pass
    return out


def gigas(mb):
    return f'{mb / 1024:.1f} GB'.replace('.', ',') if mb >= 1024 else f'{mb} MB'


def verdict(tail):
    """En una o dos frases, qué pasaba en esos minutos."""
    if not tail:
        return 'No tengo datos de ese momento.'
    last, says = tail[-1], []
    stuck = [r for r in tail if r.get('kwin') == -1 or (r.get('kwin') or 0) > SLOW]
    if stuck:
        says.append(f"KWin, que dibuja las ventanas, dejó de contestar a las {time.strftime('%H:%M:%S', time.localtime(stuck[0]['at']))}.")
    if min(r['libre'] for r in tail) < 350 or max(r['espera'][1] for r in tail) > 25:
        low = min(tail, key=lambda r: r['libre'])
        says.append(f"Quedaban {gigas(low['libre'])} de RAM libre. El que más tenía era {low['ram'][0][0]}, con {gigas(low['ram'][0][1])}." if low['ram'] else 'Se quedó sin RAM.')
    hot = max((r['grados'] or 0) for r in tail)
    if hot >= 92:
        says.append(f'El procesador llegó a {hot} °C.')
    busy = {}
    for r in tail:
        for name, much in r['cpu']:
            busy[name] = busy.get(name, 0) + much / len(tail)
    top = max(busy.items(), key=lambda b: b[1], default=None)
    if top and top[1] > 70:
        says.append(f'{top[0]} estaba usando {round(top[1])} % de un núcleo de forma seguida.')
    if not says:
        says.append(f"Todo parecía normal: {gigas(last['libre'])} de RAM libre y KWin contestando. Si se apagó de golpe, mira corriente, batería o un cierre forzado.")
    return ' '.join(says)


def before(minutes=10, data=None, now_boot=None):
    """Lo último del arranque anterior: {'cuando', 'filas', 'frase', 'mal'}."""
    data, now_boot = rows() if data is None else data, now_boot or boot()
    old = [r for r in data if r.get('arranque') != now_boot]
    if not old:
        return {'cuando': 0, 'filas': [], 'frase': 'Todavía no hay un apagado anterior que mirar.', 'mal': False}
    end = old[-1]
    tail = [r for r in old if r['arranque'] == end['arranque'] and r['at'] > end['at'] - minutes * 60]
    return {'cuando': end['at'], 'filas': tail, 'frase': verdict(tail), 'mal': any(bad(r) for r in tail[-6:])}


class Recorder:
    """Una muestra por vuelta. Si KWin se ahoga tres veces seguidas, aparta a los habitantes un rato."""

    def __init__(self, run=None):
        import subprocess
        self.run = run or (lambda *a: subprocess.run(['systemctl', '--user', *a], capture_output=True, text=True, timeout=10))
        self.stuck, self.fine, self.parked, self.times = 0, 0, False, 0

    def turn(self, row=None):
        """Devuelve 'aparta' o 'vuelve' cuando hace algo."""
        row = row or sample()
        write(row)
        slow = row.get('kwin') == -1 or (row.get('kwin') or 0) > SLOW
        self.stuck, self.fine = (self.stuck + 1, 0) if slow else (0, self.fine + 1)
        if self.stuck == 3 and not self.parked and self.times < 3 and self.run('is-active', 'nimbo-habitantes').stdout.strip() == 'active':
            self.run('stop', 'nimbo-habitantes')
            self.parked, self.times = True, self.times + 1
            return 'aparta'
        if self.parked and self.fine >= 18:            # tres minutos sin un tirón
            self.parked = False
            import nimbo_extras
            if nimbo_extras.on('habitantes'):
                self.run('start', 'nimbo-habitantes')
                return 'vuelve'
        return ''
