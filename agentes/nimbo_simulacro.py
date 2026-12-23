"""Sandbox visual: elige herramienta y objetivo, y ves en vivo lo que hace, animado.

No es un juego aparte: es la misma herramienta real, corriendo contra un objetivo que el candado de
alcance ya aprobó (nimbo_seguridad.allowed), con su salida real leída línea a línea y traducida a
un dibujo que se entiende de un vistazo: una araña que explora rutas, un radar que hace ping a
puertos, un ejército que prueba contraseñas, o rayos X que buscan fallos.
"""
import re

import nimbo_seguridad as seg

# estilo de animación por herramienta
STYLE = {
    'nmap': 'radar', 'dnsrecon': 'radar', 'whois': 'radar',
    'gobuster': 'arana', 'ffuf': 'arana', 'whatweb': 'arana',
    'nikto': 'rayosx', 'sqlmap': 'rayosx', 'wpscan': 'rayosx',
    'hydra': 'ejercito',
}

# las que tiene sentido lanzar en vivo (lo demás sigue estando en Herramientas y Auditar)
SANDBOX_TOOLS = ('nmap', 'gobuster', 'ffuf', 'whatweb', 'nikto', 'sqlmap', 'wpscan', 'dnsrecon', 'whois', 'hydra')

# lista mínima para la demo de fuerza bruta contra TU PROPIO laboratorio DVWA (nunca contra otra cosa)
_WORDLIST = ('password', '123456', 'admin', 'letmein', 'qwerty', 'dvwa', 'test', 'root', 'changeme', '12345678')


def _dvwa_hydra(target):
    host = seg.host_of(target)
    port = 8080 if ':8080' in target or True else 80
    user_list = '/tmp/.nimbo-legacy-users'
    pass_list = '/tmp/.nimbo-legacy-pass'
    try:
        from pathlib import Path
        Path(user_list).write_text('admin\n')
        Path(pass_list).write_text('\n'.join(_WORDLIST) + '\n')
    except OSError:
        return None
    form = '/vulnerabilities/brute/:username=^USER^&password=^PASS^&Login=Login:Login failed'
    return ['hydra', '-L', user_list, '-P', pass_list, '-s', '8080', host, 'http-get-form', form]


def plan(exe, target):
    """{'ok','motivo','argv','style'} — la orden real (sin terminal) lista para ejecutar y animar."""
    style = STYLE.get(exe, 'pulso')
    if exe not in SANDBOX_TOOLS:
        return {'ok': False, 'motivo': 'Esa herramienta no tiene demo visual todavía. Lánzala desde Herramientas.', 'argv': [], 'style': style}
    if exe == 'hydra':
        ok, why = seg.allowed(target, 'exploit')
        if not ok:
            return {'ok': False, 'motivo': '🔒 ' + why, 'argv': [], 'style': style}
        if 'dvwa' not in target and '8080' not in target:
            return {'ok': False, 'motivo': 'Hydra necesita saber el formulario de login. La demo está armada para tu laboratorio DVWA: levántalo en Campo de tiro y elige su dirección (127.0.0.1:8080).', 'argv': [], 'style': style}
        cmd = _dvwa_hydra(target)
        if not cmd:
            return {'ok': False, 'motivo': 'No he podido preparar la lista de contraseñas.', 'argv': [], 'style': style}
        return {'ok': True, 'motivo': 'Lanzando la demo de fuerza bruta contra tu DVWA…', 'argv': cmd, 'style': style}
    out = seg.raw(exe, target)
    return {**out, 'style': style}


def events(exe, line):
    """Traduce una línea de salida real a un evento de animación, o None si no dice nada nuevo.

    kind: 'hit' (algo encontrado/golpe en el objetivo), 'attempt' (un intento, aún sin resultado),
    'success' (ha funcionado), 'fail' (ha fallado), 'tick' (sigue vivo, sin novedad)."""
    line = line.strip()
    if not line:
        return None
    if exe == 'nmap':
        m = re.search(r'Discovered open port (\d+)/(tcp|udp)', line)
        if m:
            return {'kind': 'hit', 'label': f'{m.group(1)}/{m.group(2)}'}
        if 'Nmap done' in line:
            return {'kind': 'done', 'label': line}
        return {'kind': 'tick', 'label': ''}
    if exe in ('gobuster', 'ffuf'):
        m = re.search(r'(/\S*)\s*\(Status:\s*(\d+)', line) or re.search(r'^(/\S+)', line)
        if m and (len(m.groups()) < 2 or m.group(2) not in ('404',)):
            return {'kind': 'hit', 'label': m.group(1)}
        return {'kind': 'tick', 'label': ''}
    if exe == 'whatweb':
        return {'kind': 'hit', 'label': line[:60]}
    if exe == 'nikto':
        if line.startswith('+ '):
            return {'kind': 'hit', 'label': line[2:70]}
        return {'kind': 'tick', 'label': ''}
    if exe == 'sqlmap':
        low = line.lower()
        if 'is vulnerable' in low or 'parameter:' in low or 'might be injectable' in low:
            return {'kind': 'hit', 'label': line[:70]}
        if 'testing' in low:
            return {'kind': 'attempt', 'label': ''}
        return {'kind': 'tick', 'label': ''}
    if exe == 'wpscan':
        if line.startswith('[+]'):
            return {'kind': 'hit', 'label': line[3:70]}
        return {'kind': 'tick', 'label': ''}
    if exe == 'dnsrecon':
        if re.search(r'\b(A|AAAA|MX|TXT|NS|CNAME|SOA)\b', line):
            return {'kind': 'hit', 'label': line[:70]}
        return {'kind': 'tick', 'label': ''}
    if exe == 'whois':
        return {'kind': 'hit', 'label': line[:70]}
    if exe == 'hydra':
        low = line.lower()
        if 'login:' in low and 'password:' in low:
            return {'kind': 'success', 'label': line[:80]}
        if 'attempt' in low or '[attempt]' in low or 'head : attempt' in low:
            return {'kind': 'attempt', 'label': ''}
        if '1 of 1 target' in low and 'finished' in low:
            return {'kind': 'done', 'label': line}
        return {'kind': 'tick', 'label': ''}
    return {'kind': 'tick', 'label': ''}
