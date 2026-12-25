"""Médico de guardia: una aplicación se cierra de golpe y Ágora cuenta por qué, sin gastar IA."""
import json
import re
import subprocess
import time
from pathlib import Path

import nimbo_agente as agente
import nimbo_permisos as policy
import pedidos

FILE = pedidos.HOME / '.local/state/nimbo/medico.json'
SIGNALS = {4: ('una instrucción que el procesador no entiende', 'Suele ser un programa compilado para otro procesador o un archivo dañado.'),
           5: ('una parada de depuración', 'El propio programa se detuvo al detectar algo imposible.'),
           6: ('se paró a sí misma', 'El programa detectó un error interno y prefirió cerrarse.'),
           7: ('un fallo al leer memoria o disco', 'Puede ser un archivo dañado o un disco con problemas.'),
           8: ('una cuenta imposible', 'Dividió entre cero o algo parecido.'),
           11: ('tocó memoria que no era suya', 'Es un error del programa, no tuyo.'),
           31: ('una llamada prohibida', 'Su propio arenero de seguridad la detuvo.')}


def _run(*args, seconds=12):
    try:
        return subprocess.run(args, capture_output=True, text=True, errors='replace', timeout=seconds).stdout
    except (OSError, subprocess.SubprocessError):
        return ''


def book():
    value = agente._read(FILE, {})
    return {'desde': time.time(), 'casos': [], **(value if isinstance(value, dict) else {})}


def _save(value):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    policy._atomic(FILE, value)


def culprit(info):
    """La primera biblioteca de la pila que no es fontanería del sistema."""
    for m in re.finditer(r'#\d+\s+0x[0-9a-f]+ (\S+) \((\S+)', info):
        name, module = m.groups()
        if not re.match(r'(?:libc|libstdc\+\+|libpthread|ld-linux|libgcc_s|linux-vdso)', module):
            return name if name != 'n/a' else '', module
    return '', ''


def package(path):
    m = re.search(r'(\S+) (\S+)$', _run('pacman', '-Qo', path).strip())
    return (m[1], m[2]) if m else ('', '')


def updated(name, days=7, now=None):
    """Cuándo se actualizó ese paquete, si fue hace poco."""
    if not name:
        return ''
    try:
        with open('/var/log/pacman.log', 'rb') as log:
            log.seek(0, 2)
            log.seek(max(0, log.tell() - 600_000))
            text = log.read().decode(errors='replace')
    except OSError:
        return ''
    rows = re.findall(rf'^\[([^\]]+)\] \[ALPM\] upgraded {re.escape(name)} \((.+?)\)', text, re.M)
    if not rows:
        return ''
    at = time.mktime(time.strptime(rows[-1][0][:19], '%Y-%m-%dT%H:%M:%S'))
    return time.strftime('%d/%m', time.localtime(at)) + f' ({rows[-1][1]})' if (now or time.time()) - at < days * 86400 else ''


def examine(row, before=()):
    """De un cierre, lo que se sabe: qué, por qué y qué probar."""
    info = _run('coredumpctl', 'info', str(row['pid']), '--no-pager')
    command = (re.search(r'Command Line: (.+)', info) or ['', ''])[1].strip()
    exe, sig = row.get('exe') or '', int(row.get('sig') or 0)
    name = Path(exe).name
    if re.match(r'(?:python|node|electron|java|bash)', name) and (script := re.search(r'\s(\S+\.(?:py|js|jar|sh))\b', command)):
        name = Path(script[1]).name
    what, why = SIGNALS.get(sig, (f'recibió la señal {sig}', 'No es un cierre normal.'))
    call, module = culprit(info)
    pack, version = package(exe) if exe else ('', '')
    fresh = updated(pack)
    times = sum(c['name'] == name for c in before) + 1
    tips = []
    if fresh:
        tips.append(f'Se actualizó el {fresh}: si antes iba bien, lo más probable es que venga de ahí.')
    if re.search(r'(?:libLLVM|libGL|mesa|radeonsi|amdgpu|vulkan|swrast)', module, re.I):
        tips.append('Falló en la parte de la gráfica. Prueba a abrirla sin aceleración, o mira si hay actualización de Mesa.')
    if times >= 3:
        tips.append(f'Van {times} veces: merece la pena que lo mire la Fortaleza.')
    if not tips:
        tips.append('Vuelve a abrirla. Si se repite, aquí quedará apuntado.')
    return {'id': f"{row['time']}-{row['pid']}", 'at': row['time'] / 1e6, 'name': name or 'Un programa', 'exe': exe, 'sig': sig, 'what': what, 'why': why, 'module': module, 'call': call,
            'package': f'{pack} {version}'.strip(), 'fresh': fresh, 'times': times, 'tips': tips, 'trace': '\n'.join(re.findall(r'^\s*(#\d+ .+)$', info, re.M)[:18])}


def turn():
    """Los cierres nuevos desde la última visita, ya explicados."""
    data = book()
    text = _run('coredumpctl', 'list', '--json=short', '--no-pager', f"--since=@{int(data['desde'])}")
    try:
        found = json.loads(text) if text.strip().startswith('[') else []
    except ValueError:
        found = []
    known = {c['id'] for c in data['casos']}
    fresh = []
    for row in found[-8:]:
        if f"{row['time']}-{row['pid']}" not in known:
            fresh.append(examine(row, data['casos'] + fresh))
    if fresh or not FILE.exists():
        data['casos'] = (data['casos'] + fresh)[-60:]
        data['desde'] = max([data['desde'], *(c['at'] for c in fresh)])
        _save(data)
    return fresh


def prompt(case):
    """Lo que se le cuenta a la Fortaleza si la persona quiere que lo investigue."""
    return (f"La aplicación {case['name']} se ha cerrado de golpe ({time.strftime('%d/%m a las %H:%M', time.localtime(case['at']))}, señal {case['sig']}, paquete {case['package'] or 'desconocido'}). "
            f"Averigua la causa y propón el arreglo más sencillo, sin cambiar nada todavía. Esto es lo que quedó de la pila:\n{case['trace'][:2500]}")
