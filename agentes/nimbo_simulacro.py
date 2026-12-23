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
        real = ''
        try:
            import nimbo_diccionarios
            real = nimbo_diccionarios.best_path('contraseñas')
        except Exception:
            real = ''
        if real and Path(real).exists():
            # con la lista real: nos quedamos con las primeras 500 para que la demo no eternice
            palabras = Path(real).read_text(errors='replace').splitlines()[:500]
            if 'password' not in palabras:
                palabras.insert(0, 'password')
            Path(pass_list).write_text('\n'.join(palabras) + '\n')
        else:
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


def explica(exe, hits, muestra=''):
    """Una frase que explica qué acaba de pasar, para que el aprendizaje se quede. muestra: un hallazgo de ejemplo."""
    ej = (' Por ejemplo: ' + muestra[:80]) if muestra else ''
    if exe == 'nmap':
        if hits:
            return f'Nmap llamó a la puerta de cada puerto. {hits} respondieron: hay un programa escuchando ahí.{ej} Un puerto abierto es una posible vía de entrada.'
        return 'Nmap no encontró puertos abiertos: o el objetivo no respondió, o tiene todo cerrado (buena señal defensiva).'
    if exe in ('gobuster', 'ffuf'):
        if hits:
            return f'Probó muchos nombres de ruta de un diccionario. {hits} existían de verdad.{ej} Son páginas o ficheros que no estaban enlazados a la vista: material que el dueño quizá no quería público.'
        return 'Ninguna ruta del diccionario existía. Prueba con un diccionario más grande (hay más en Diccionarios).'
    if exe == 'whatweb':
        return f'WhatWeb leyó las pistas que la web deja (cabeceras, scripts, cookies) y dedujo qué tecnologías usa.{ej} Saber la versión exacta es el primer paso para buscar fallos conocidos.'
    if exe == 'nikto':
        if hits:
            return f'Nikto comparó el servidor contra su base de configuraciones peligrosas conocidas y marcó {hits}.{ej} Cada una es algo que revisar o cerrar.'
        return 'Nikto no marcó nada llamativo. Un servidor bien configurado da pocos resultados.'
    if exe == 'sqlmap':
        if hits:
            return f'sqlmap metió comillas y lógica en los parámetros y la base de datos reaccionó distinto: eso delata una inyección SQL.{ej} Desde aquí se puede leer la base de datos entera.'
        return 'sqlmap no vio inyección en esos parámetros. En DVWA, baja el nivel de seguridad a "low" y reintenta.'
    if exe == 'wpscan':
        return f'WPScan comparó el WordPress contra su base de versiones y plugins vulnerables.{ej}'
    if exe == 'dnsrecon':
        return f'dnsrecon preguntó al DNS por todos los registros del dominio.{ej} El DNS cuenta mucho: servidores de correo, subdominios, servicios…'
    if exe == 'whois':
        return 'whois preguntó al registro quién tiene el dominio y desde cuándo. Es información pública, el primer paso de cualquier reconocimiento.'
    if exe == 'hydra':
        if hits:
            return f'Hydra probó usuario y contraseña una tras otra contra el formulario, muy rápido, hasta que una funcionó.{ej} Por eso las contraseñas flojas caen en segundos: se prueban miles.'
        return 'Hydra agotó el diccionario sin acertar. Con una lista de contraseñas más grande (mira Diccionarios) tendría más opciones.'
    return f'Terminado con {hits} hallazgos.'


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
