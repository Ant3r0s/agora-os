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
    'nmap': 'radar', 'dnsrecon': 'radar', 'whois': 'radar', 'rustscan': 'radar',
    'gobuster': 'arana', 'ffuf': 'arana', 'whatweb': 'arana', 'feroxbuster': 'arana',
    'nikto': 'rayosx', 'sqlmap': 'rayosx', 'wpscan': 'rayosx', 'commix': 'rayosx',
    'hydra': 'ejercito', 'medusa': 'ejercito',
    'torsocks': 'cebolla', 'proxychains': 'cebolla', 'tor': 'cebolla',
}

# las que tiene sentido lanzar en vivo (lo demás sigue estando en Herramientas y Auditar)
SANDBOX_TOOLS = ('nmap', 'rustscan', 'gobuster', 'ffuf', 'feroxbuster', 'whatweb', 'nikto', 'sqlmap', 'wpscan',
                 'dnsrecon', 'whois', 'hydra', 'medusa', 'torsocks', 'proxychains')

# para la demo de anonimato: comprobar tu propia salida por Tor (no es un ataque, es ver tu IP anónima)
TOR_CHECK = 'https://check.torproject.org/api/ip'

# lista mínima para la demo de fuerza bruta contra TU PROPIO laboratorio DVWA (nunca contra otra cosa)
_WORDLIST = ('password', '123456', 'admin', 'letmein', 'qwerty', 'dvwa', 'test', 'root', 'changeme', '12345678')


def _dvwa_login(base_url, timeout=8):
    """Entra en tu DVWA local con sus credenciales de fábrica (admin/password, las mismas que ya
    enseña «Abrir» en Campo de tiro) y pone la seguridad en 'low', para que el reto de fuerza bruta
    funcione de verdad. Sin esto, DVWA te manda siempre a login.php y Hydra solo prueba contra esa
    página, nunca contra el formulario vulnerable. Devuelve la cookie de sesión, o None si no pudo."""
    import http.cookiejar
    import urllib.error
    import urllib.parse
    import urllib.request
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))

    def _token(html):
        m = re.search(r"name=['\"]user_token['\"]\s+value=['\"]([0-9a-f]+)['\"]", html)
        return m.group(1) if m else ''

    try:
        html = opener.open(base_url + '/login.php', timeout=timeout).read().decode('utf-8', 'replace')
        data = urllib.parse.urlencode({'username': 'admin', 'password': 'password', 'Login': 'Login', 'user_token': _token(html)}).encode()
        opener.open(base_url + '/login.php', data=data, timeout=timeout)
        sec_html = opener.open(base_url + '/security.php', timeout=timeout).read().decode('utf-8', 'replace')
        data2 = urllib.parse.urlencode({'security': 'low', 'seclev_submit': 'Submit', 'user_token': _token(sec_html)}).encode()
        opener.open(base_url + '/security.php', data=data2, timeout=timeout)
    except (OSError, urllib.error.URLError):
        return None
    cookie = '; '.join(f'{c.name}={c.value}' for c in jar if c.name in ('PHPSESSID', 'security'))
    return cookie if 'PHPSESSID' in cookie else None


def _dvwa_hydra(target):
    host = seg.host_of(target)
    base_url = 'http://' + host + ':8080' if ':8080' not in host else 'http://' + host
    user_list = '/tmp/.nimbo-legacy-users'
    pass_list = '/tmp/.nimbo-legacy-pass'
    cookie = _dvwa_login(base_url)
    if not cookie:
        return None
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
    # mensaje real de DVWA cuando falla el login en Brute Force (con la cookie de sesión ya puesta,
    # para llegar a la página vulnerable y no a login.php)
    form = (f'/vulnerabilities/brute/:username=^USER^&password=^PASS^&Login=Login'
            f':Username and/or password incorrect.:H=Cookie: {cookie}')
    return ['hydra', '-L', user_list, '-P', pass_list, '-s', '8080', host, 'http-get-form', form]


def plan(exe, target):
    """{'ok','motivo','argv','style'} — la orden real (sin terminal) lista para ejecutar y animar."""
    style = STYLE.get(exe, 'pulso')
    if exe not in SANDBOX_TOOLS:
        return {'ok': False, 'motivo': 'Esa herramienta no tiene demo visual todavía. Lánzala desde Herramientas.', 'argv': [], 'style': style}
    if exe in ('torsocks', 'proxychains'):
        # demo de anonimato: NO es un ataque, es comprobar tu propia salida por Tor. No pasa por el candado de objetivo.
        if not seg.have(exe):
            return {'ok': False, 'motivo': f'{exe} no está instalado. Instala Tor y {exe} en Herramientas.', 'argv': [], 'style': style}
        if not seg.have('tor'):
            return {'ok': False, 'motivo': 'Necesitas Tor en marcha. Instálalo en Herramientas y arráncalo (systemctl start tor, o abre el Navegador Tor).', 'argv': [], 'style': style}
        cmd = ['torsocks', 'curl', '-s', TOR_CHECK] if exe == 'torsocks' else ['proxychains', '-q', 'curl', '-s', TOR_CHECK]
        return {'ok': True, 'motivo': 'Comprobando tu salida por la red Tor (3 saltos cifrados)…', 'argv': cmd, 'style': style}
    if exe == 'hydra':
        ok, why = seg.allowed(target, 'exploit')
        if not ok:
            return {'ok': False, 'motivo': '🔒 ' + why, 'argv': [], 'style': style}
        if 'dvwa' not in target and '8080' not in target:
            return {'ok': False, 'motivo': 'Hydra necesita saber el formulario de login. La demo está armada para tu laboratorio DVWA: levántalo en Campo de tiro y elige su dirección (127.0.0.1:8080).', 'argv': [], 'style': style}
        cmd = _dvwa_hydra(target)
        if not cmd:
            return {'ok': False, 'motivo': 'No he podido entrar en tu DVWA (admin/password) para dejarlo listo. ¿Está levantado en Campo de tiro?', 'argv': [], 'style': style}
        return {'ok': True, 'motivo': 'Lanzando la demo de fuerza bruta contra tu DVWA…', 'argv': cmd, 'style': style}
    out = seg.raw(exe, target)
    return {**out, 'style': style}


def explica(exe, hits, muestra=''):
    """Una frase que explica qué acaba de pasar, para que el aprendizaje se quede. muestra: un hallazgo de ejemplo."""
    ej = (' Por ejemplo: ' + muestra[:80]) if muestra else ''
    if exe in ('torsocks', 'proxychains'):
        if hits:
            return f'Tu tráfico salió por la red Tor: dio tres saltos cifrados por repetidores de voluntarios y apareció en internet con otra IP.{ej} Así nadie en medio sabe que eras tú ni a dónde ibas. Es la misma idea con la que funciona la web .onion.'
        return 'No se confirmó la salida por Tor. Asegúrate de que Tor está en marcha (systemctl start tor, o abre el Navegador Tor) y reintenta — si no, tu IP real quedaría a la vista.'
    if exe in ('nmap', 'rustscan'):
        if hits:
            return f'Llamó a la puerta de cada puerto. {hits} respondieron: hay un programa escuchando ahí.{ej} Un puerto abierto es una posible vía de entrada.'
        return 'No encontró puertos abiertos: o el objetivo no respondió, o tiene todo cerrado (buena señal defensiva).'
    if exe in ('gobuster', 'ffuf', 'feroxbuster'):
        if hits:
            return f'Probó muchos nombres de ruta de un diccionario. {hits} existían de verdad.{ej} Son páginas o ficheros que no estaban enlazados a la vista: material que el dueño quizá no quería público.'
        return 'Ninguna ruta del diccionario existía. Prueba con un diccionario más grande (hay más en Diccionarios).'
    if exe == 'whatweb':
        return f'WhatWeb leyó las pistas que la web deja (cabeceras, scripts, cookies) y dedujo qué tecnologías usa.{ej} Saber la versión exacta es el primer paso para buscar fallos conocidos.'
    if exe == 'nikto':
        if hits:
            return f'Nikto comparó el servidor contra su base de configuraciones peligrosas conocidas y marcó {hits}.{ej} Cada una es algo que revisar o cerrar.'
        return 'Nikto no marcó nada llamativo. Un servidor bien configurado da pocos resultados.'
    if exe in ('sqlmap', 'commix'):
        if hits:
            return f'Metió comillas y lógica en los parámetros y el servidor reaccionó distinto: eso delata una inyección.{ej} Desde aquí se puede leer la base de datos o ejecutar comandos.'
        return 'No vio inyección en esos parámetros. En DVWA, baja el nivel de seguridad a "low" y reintenta.'
    if exe == 'wpscan':
        return f'WPScan comparó el WordPress contra su base de versiones y plugins vulnerables.{ej}'
    if exe == 'dnsrecon':
        return f'dnsrecon preguntó al DNS por todos los registros del dominio.{ej} El DNS cuenta mucho: servidores de correo, subdominios, servicios…'
    if exe == 'whois':
        return 'whois preguntó al registro quién tiene el dominio y desde cuándo. Es información pública, el primer paso de cualquier reconocimiento.'
    if exe in ('hydra', 'medusa'):
        if hits:
            return f'Probó usuario y contraseña una tras otra contra el servicio, muy rápido, hasta que una funcionó.{ej} Por eso las contraseñas flojas caen en segundos: se prueban miles.'
        return 'Agotó el diccionario sin acertar. Con una lista de contraseñas más grande (mira Diccionarios) tendría más opciones.'
    return f'Terminado con {hits} hallazgos.'


def events(exe, line):
    """Traduce una línea de salida real a un evento de animación, o None si no dice nada nuevo.

    kind: 'hit' (algo encontrado/golpe en el objetivo), 'attempt' (un intento, aún sin resultado),
    'success' (ha funcionado), 'fail' (ha fallado), 'tick' (sigue vivo, sin novedad)."""
    line = line.strip()
    if not line:
        return None
    if exe in ('nmap', 'rustscan'):
        m = re.search(r'Discovered open port (\d+)/(tcp|udp)', line) or re.search(r'Open \S+:(\d+)', line) or re.search(r'^(\d+)/(tcp|udp)\s+open', line)
        if m:
            return {'kind': 'hit', 'label': m.group(1) + ('/' + m.group(2) if m.lastindex and m.lastindex > 1 else '')}
        if 'Nmap done' in line:
            return {'kind': 'done', 'label': line}
        return {'kind': 'tick', 'label': ''}
    if exe in ('torsocks', 'proxychains'):
        if '"IsTor":true' in line.replace(' ', '') or '"istor":true' in line.lower().replace(' ', ''):
            ip = re.search(r'"IP":"([^"]+)"', line)
            return {'kind': 'success', 'label': 'Anónimo ✓ ' + (ip.group(1) if ip else '')}
        if '"IsTor":false' in line.replace(' ', ''):
            return {'kind': 'fail', 'label': 'NO vas por Tor — tu IP real queda expuesta'}
        m = re.search(r'\|S-chain\|.*?(\d+\.\d+\.\d+\.\d+):(\d+)', line) or re.search(r'(\d+\.\d+\.\d+\.\d+):(\d+)', line)
        if m:
            return {'kind': 'hit', 'label': 'salto ' + m.group(1)}
        return {'kind': 'tick', 'label': ''}
    if exe in ('gobuster', 'ffuf', 'feroxbuster'):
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
    if exe in ('sqlmap', 'commix'):
        low = line.lower()
        if 'is vulnerable' in low or 'parameter:' in low or 'might be injectable' in low or 'injectable' in low:
            return {'kind': 'hit', 'label': line[:70]}
        if 'testing' in low or 'trying' in low:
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
    if exe in ('hydra', 'medusa'):
        low = line.lower()
        if ('login:' in low and 'password:' in low) or ('success' in low and 'user:' in low):
            return {'kind': 'success', 'label': line[:80]}
        if 'attempt' in low or '[attempt]' in low or 'head : attempt' in low or 'trying' in low:
            return {'kind': 'attempt', 'label': ''}
        if ('1 of 1 target' in low and 'finished' in low) or 'all done' in low:
            return {'kind': 'done', 'label': line}
        return {'kind': 'tick', 'label': ''}
    return {'kind': 'tick', 'label': ''}
