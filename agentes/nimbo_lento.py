"""«¿Por qué va lento?»: mira un segundo y lo dice en una frase. Solo deja parar programas tuyos que no sostienen el escritorio."""
import os
import signal
import time

from nimbo_caja import gigas, heat, pressure

SYSTEM = {'systemd', '(sd-pam)', 'kwin_wayland', 'kwin_wayland_wrapper', 'plasmashell', 'Xwayland', 'kded6', 'ksmserver', 'startplasma-wayland', 'dbus-broker', 'dbus-broker-launch', 'dbus-daemon', 'pipewire', 'pipewire-pulse', 'wireplumber', 'sddm', 'sddm-helper',
          'org_kde_powerdevil', 'polkit-kde-authentication-agent-1', 'xdg-desktop-portal', 'xdg-desktop-portal-kde', 'kglobalacceld', 'kactivitymanagerd', 'gvfsd', 'kwalletd6', 'ksecretd', 'bash', 'fish', 'zsh', 'sh', 'sudo', 'login'}
NICE = {'chrome': 'Chrome', 'google-chrome': 'Chrome', 'chromium': 'Chromium', 'firefox': 'Firefox', 'claude': 'Claude', 'codex': 'Codex', 'electron': 'Una app de Electron', 'llama-server': 'La IA local', 'python': 'Python', 'python3': 'Python', 'node': 'Node', 'wine64-preloader': 'Un juego de Windows', 'baloo_file_extractor': 'El buscador de archivos de KDE',
        'baloo_file': 'El buscador de archivos de KDE', 'mpv': 'El reproductor de vídeo', 'Isolated Web Co': 'Firefox', 'Web Content': 'Firefox', 'firefox-bin': 'Firefox'}


def group(p):
    """Nombre legible. Los programas de Nimbo se distinguen por su guion."""
    name = p.info['name'] or '?'
    if name.startswith('python') or name.endswith('.py'):
        line = p.info.get('cmdline') or []
        script = next((os.path.basename(a) for a in line[1:] if a.endswith('.py')), '')
        if any('/taller' in a or '/nimbo-centro/' in a for a in line):
            return 'Nimbo · ' + script.removesuffix('.py').removeprefix('nimbo_')
        return 'Python · ' + script if script else 'Python'
    return NICE.get(name, name)


def measure(wait=1.0):
    import psutil
    fields = ['pid', 'name', 'cmdline', 'uids', 'memory_info']
    first = {}
    for p in psutil.process_iter(fields):
        try:
            first[p.pid] = (p, sum(p.cpu_times()[:2]))
        except psutil.Error:
            pass
    time.sleep(wait)
    rows = {}
    for p, spent in first.values():
        try:
            cpu = (sum(p.cpu_times()[:2]) - spent) / wait * 100
            row = rows.setdefault(group(p), {'nombre': group(p), 'cpu': 0.0, 'ram': 0, 'pids': [], 'parar': True})
            row['cpu'] += cpu
            row['ram'] += p.info['memory_info'].rss if p.info['memory_info'] else 0
            row['pids'].append((p.pid, p.create_time()))
            if not p.info['uids'] or p.info['uids'].real != os.getuid() or p.info['name'] in SYSTEM or p.pid == os.getpid() or row['nombre'] in ('Nimbo · centro', 'Python'):
                row['parar'] = False
        except psutil.Error:
            pass
    memory = psutil.virtual_memory()
    return {'filas': sorted(({**r, 'cpu': round(r['cpu']), 'ram': round(r['ram'] / 2**20)} for r in rows.values()), key=lambda r: -(r['cpu'] * 12 + r['ram']))[:12], 'libre': round(memory.available / 2**20), 'total': round(memory.total / 2**20), 'nucleos': psutil.cpu_count() or 1,
            'espera': {k: pressure(k) for k in ('cpu', 'memory', 'io')}, 'grados': heat()}


def explain(m):
    """La frase. Primero lo que más se nota: memoria, luego disco, luego CPU, luego calor."""
    fat, hot = max(m['filas'], key=lambda r: r['ram'], default=None), max(m['filas'], key=lambda r: r['cpu'], default=None)
    if fat and (m['libre'] < 700 or m['espera']['memory'] > 10):
        return f"Falta memoria: quedan {gigas(m['libre'])}. {fat['nombre']} es quien más ocupa, {gigas(fat['ram'])}."
    if m['espera']['io'] > 20:
        return f"El disco no da abasto: los programas pasan el {round(m['espera']['io'])} % del tiempo esperándolo. Suele ser una copia, una descarga o una actualización."
    if hot and hot['cpu'] > 60 * m['nucleos'] or hot and m['espera']['cpu'] > 25 and hot['cpu'] > 80:
        return f"{hot['nombre']} se está comiendo el procesador: usa {hot['cpu'] / 100:.1f} de tus {m['nucleos']} núcleos.".replace('.', ',', 1) if hot['cpu'] % 100 else f"{hot['nombre']} se está comiendo el procesador."
    if m['grados'] and m['grados'] >= 90:
        return f"Está muy caliente, {m['grados']} °C, y el procesador frena para no quemarse. Mira que no tenga tapadas las rejillas."
    if hot and hot['cpu'] > 80:
        return f"{hot['nombre']} tiene un núcleo entero ocupado, pero al resto le sobra sitio."
    return f"Ahora mismo va sobrado: {gigas(m['libre'])} de RAM libre y el procesador tranquilo. Dale otra vez justo cuando lo notes lento."


def stop(row):
    """Les pide que se cierren, por las buenas. Comprueba que siguen siendo los mismos procesos."""
    import psutil
    if not row['parar']:
        raise ValueError('Ese sostiene el escritorio; no lo paro')
    count = 0
    for pid, born in row['pids']:
        try:
            p = psutil.Process(pid)
            if abs(p.create_time() - born) < .01 and p.uids().real == os.getuid() and p.name() not in SYSTEM:
                p.send_signal(signal.SIGTERM)
                count += 1
        except psutil.Error:
            pass
    return count


# ----- batería -----
def battery(base='/sys/class/power_supply'):
    from pathlib import Path
    for b in sorted(Path(base).glob('BAT*')):
        def read(name, b=b):
            try:
                return (b / name).read_text().strip()
            except OSError:
                return ''
        full, design = (read('energy_full') or read('charge_full')), (read('energy_full_design') or read('charge_full_design'))
        try:
            return {'carga': int(read('capacity')), 'estado': read('status'), 'salud': round(int(full) / int(design) * 100) if full and design and int(design) else None, 'ciclos': int(read('cycle_count') or 0)}
        except ValueError:
            return None
    return None


class Care:
    """Avisa una vez al pasar de 85 % enchufado y otra al bajar de 20 % sin enchufar."""

    def __init__(self):
        self.told = ''

    def turn(self, b):
        if not b:
            return ''
        if b['estado'] in ('Charging', 'Full', 'Not charging') and b['carga'] >= 85:
            say = 'alta'
        elif b['estado'] == 'Discharging' and b['carga'] <= 20:
            say = 'baja'
        else:
            if 25 < b['carga'] < 80:
                self.told = ''
            return ''
        if say == self.told:
            return ''
        self.told = say
        return f"Batería al {b['carga']} %. Puedes desenchufarlo: así dura más años." if say == 'alta' else f"Batería al {b['carga']} %. Enchúfalo cuando puedas."
