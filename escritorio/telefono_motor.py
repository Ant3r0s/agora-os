"""Hablar con el móvil por el cable o la depuración inalámbrica. Sin Qt."""
import re
import subprocess

SPOT = r'(?:\d{1,3}\.){3}\d{1,3}:\d{2,5}'


def adb(*args, wait=8, text=None):
    try:
        done = subprocess.run(['adb', *args], input=text, capture_output=True, text=True, timeout=wait)
    except FileNotFoundError:
        raise ValueError('Falta «adb» en este PC.') from None
    except subprocess.TimeoutExpired:
        raise ValueError('El móvil no contesta. Mira que siga en la misma red y con la pantalla encendida.') from None
    return done.stdout + done.stderr


def phones():
    """{serie: (estado, nombre)} y los que se anuncian en la red con la depuración inalámbrica puesta."""
    rows = {}
    for line in adb('devices', '-l').splitlines():
        m = re.match(r'(\S+)\s+(device|unauthorized|offline|recovery|no permissions)\b(.*)', line)
        if m:
            name = re.search(r'model:(\S+)', m[3])
            rows[m[1]] = (m[2], name[1].replace('_', ' ') if name else m[1])
    near = [] if any(s == 'device' for s, _n in rows.values()) else re.findall(r'_adb-tls-connect\._tcp\.?\s+(' + SPOT + ')', adb('mdns', 'services'))
    return {'moviles': rows, 'cerca': list(dict.fromkeys(near))}
