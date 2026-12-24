"""Modo Legacy: motor de aprendizaje de auditoría. Todo gira en torno a un candado de alcance.

Solo se puede escanear o atacar: tu propia máquina (localhost), tu red local, los laboratorios
vulnerables que levantas tú mismo, y un puñado de objetivos públicos cuyos dueños publican que
autorizan pruebas. Cualquier otra cosa se bloquea con un aviso. Esto no es un arma: es un campo
de tiro para aprender, como Kali o Parrot, pero con las barandillas puestas.
"""
import ipaddress
import json
import os
import re
import shutil
import subprocess
import time
import urllib.parse
from pathlib import Path

import nimbo_permisos as files

CONFIG = Path.home() / '.config/nimbo/seguridad.json'
STATE = Path.home() / '.local/state/nimbo/seguridad'
LAB_PREFIX = 'nimbo-lab-'

# ---- objetivos públicos que SÍ autorizan pruebas, según sus propios dueños ----
# scope: 'scan' = solo escaneo de puertos, nunca exploits ni DoS (regla de nmap).
#        'full' = su dueño lo publica como campo de pruebas de ataques web.
AUTHORIZED = {
    'scanme.nmap.org': ('scan', 'El proyecto Nmap autoriza escanearlo. Sin exploits ni DoS, y máximo una docena de escaneos al día.'),
    'scanme2.nmap.org': ('scan', 'Reservado por Nmap para lo mismo que scanme.nmap.org.'),
    'scanme3.nmap.org': ('scan', 'Reservado por Nmap para lo mismo que scanme.nmap.org.'),
    'testphp.vulnweb.com': ('full', 'Acunetix lo publica como web vulnerable de prueba (PHP/MySQL).'),
    'testasp.vulnweb.com': ('full', 'Acunetix lo publica como web vulnerable de prueba (ASP).'),
    'testaspnet.vulnweb.com': ('full', 'Acunetix lo publica como web vulnerable de prueba (ASP.NET).'),
    'testhtml5.vulnweb.com': ('full', 'Acunetix lo publica como web vulnerable de prueba (HTML5).'),
    'google-gruyere.appspot.com': ('full', 'Google lo ofrece como entrenamiento de ataques web (Gruyere).'),
    'zero.webappsecurity.com': ('full', 'Banca de prueba vulnerable, publicada para practicar.'),
}
# Plataformas de entrenamiento: autorizadas dentro de su propia cuenta/VPN. Solo enlazamos.
PLATFORMS = [
    ('PortSwigger Web Security Academy', 'https://portswigger.net/web-security', 'Laboratorios web gratis, cada uno con su instancia propia. El mejor sitio para empezar en web.'),
    ('TryHackMe', 'https://tryhackme.com', 'Salas guiadas de principiante a avanzado, con máquinas por VPN.'),
    ('Hack The Box', 'https://www.hackthebox.com', 'Máquinas y retos; autorizado dentro de su plataforma y su VPN.'),
    ('OverTheWire', 'https://overthewire.org/wargames/', 'Wargames por SSH para aprender lo básico de Linux y redes.'),
    ('PicoCTF', 'https://picoctf.org', 'CTF educativo, pensado para empezar.'),
    ('VulnHub', 'https://www.vulnhub.com', 'Máquinas virtuales vulnerables para descargar y montar en tu PC.'),
    ('HackerOne', 'https://hackerone.com/directory/programs', 'Programas de bug bounty reales: solo dentro del alcance que cada empresa publica.'),
]

# ---- laboratorios que levantas en tu propio PC (autorizados por ser tuyos) ----
# Se atan a 127.0.0.1 a propósito: nunca deben quedar expuestos a la red.
LABS = {
    'juice-shop': {'nombre': 'OWASP Juice Shop', 'imagen': 'bkimminich/juice-shop', 'puerto_host': 3000, 'puerto': 3000, 'ram': 400,
                   'nivel': 'Principiante → experto', 'sobre': 'La referencia de 2026. Más de 100 retos web: inyección, XSS, control de acceso, criptografía… Empieza por aquí.'},
    'dvwa': {'nombre': 'DVWA', 'imagen': 'vulnerables/web-dvwa', 'puerto_host': 8080, 'puerto': 80, 'ram': 200,
             'nivel': 'Principiante', 'sobre': 'Damn Vulnerable Web App. El clásico, con dificultad ajustable. SQLi y XSS de manual. Entra con admin / password.'},
    'webgoat': {'nombre': 'WebGoat', 'imagen': 'webgoat/webgoat', 'puerto_host': 8081, 'puerto': 8080, 'ram': 350,
                'nivel': 'Principiante → medio', 'sobre': 'Lecciones guiadas de OWASP, paso a paso, dentro de la propia web.'},
    'bwapp': {'nombre': 'bWAPP', 'imagen': 'raesene/bwapp', 'puerto_host': 8082, 'puerto': 80, 'ram': 200,
              'nivel': 'Principiante → medio', 'sobre': 'Buggy Web App: más de 100 fallos web distintos para cacharrear.'},
    'vapi': {'nombre': 'VAmPI (API REST)', 'imagen': 'erev0s/vampi', 'puerto_host': 5001, 'puerto': 5000, 'ram': 120,
             'nivel': 'Medio', 'sobre': 'API vulnerable aposta: para aprender a auditar APIs, no solo webs.'},
    'dvga': {'nombre': 'Damn Vulnerable GraphQL', 'imagen': 'dolevf/dvga', 'puerto_host': 5013, 'puerto': 5013, 'ram': 180,
             'nivel': 'Medio', 'sobre': 'API GraphQL vulnerable a propósito: inyección, batching, DoS, introspección… lo moderno que ni Kali te explica.'},
    'mutillidae': {'nombre': 'OWASP Mutillidae II', 'imagen': 'webpwnized/mutillidae', 'puerto_host': 8083, 'puerto': 80, 'ram': 300,
                   'nivel': 'Principiante → medio', 'sobre': 'El clásico de OWASP: decenas de fallos con pistas y vídeos integrados. Trae su propia base de datos.'},
    'securedojo': {'nombre': 'OWASP Security Shepherd', 'imagen': 'ismisepaul/securityshepherd', 'puerto_host': 8085, 'puerto': 80, 'ram': 400,
                   'nivel': 'Medio → avanzado', 'sobre': 'Plataforma de retos de OWASP con marcador y niveles. Más gamificado que DVWA.'},
}

# ---- herramientas, al estilo del menú de Kali ----
# categoría -> [(ejecutable, nombre, paquete arch, para qué, con qué practicar)]
TOOLS = {
    'Reconocimiento': [
        ('nmap', 'Nmap', 'nmap', 'Descubre hosts, puertos y servicios de una red.', 'scanme.nmap.org o tu propia LAN'),
        ('rustscan', 'RustScan', 'rustscan', 'Escáner de puertos modernísimo y rapidísimo; luego pasa a nmap.', 'tu propia LAN'),
        ('whatweb', 'WhatWeb', 'whatweb', 'Identifica qué tecnologías usa una web.', 'tus laboratorios'),
        ('dnsrecon', 'DNSRecon', 'dnsrecon', 'Enumera registros DNS de un dominio.', 'tu propio dominio'),
        ('whois', 'whois', 'whois', 'Consulta a quién pertenece un dominio o IP.', 'cualquier dominio público'),
        ('masscan', 'masscan', 'masscan', 'Escáner de puertos muy rápido para redes grandes.', 'tu propia LAN'),
        ('arp-scan', 'arp-scan', 'arp-scan', 'Descubre todos los equipos de tu LAN por ARP, muy rápido.', 'tu propia LAN'),
    ],
    'OSINT (fuentes abiertas)': [
        ('theHarvester', 'theHarvester', 'theharvester', 'Recoge correos, subdominios y nombres públicos de un dominio, sin tocarlo.', 'tu propio dominio'),
        ('sherlock', 'Sherlock', 'sherlock', 'Busca un nombre de usuario en cientos de redes sociales.', 'tu propio alias'),
        ('amass', 'Amass', 'amass', 'Mapea toda la superficie de un dominio (subdominios, DNS).', 'tu propio dominio'),
        ('spiderfoot', 'SpiderFoot', 'spiderfoot', 'Automatiza el OSINT: junta decenas de fuentes en un panel.', 'tu propio dominio'),
        ('recon-ng', 'Recon-ng', 'recon-ng', 'Marco de reconocimiento con módulos, estilo Metasploit pero para OSINT.', 'tu propio dominio'),
    ],
    'Web': [
        ('nikto', 'Nikto', 'nikto', 'Busca configuraciones y archivos peligrosos en un servidor web.', 'tus laboratorios'),
        ('zaproxy', 'OWASP ZAP', 'zaproxy', 'Proxy y escáner web completo, con interfaz. Alternativa libre a Burp.', 'Juice Shop'),
        ('sqlmap', 'sqlmap', 'sqlmap', 'Automatiza la detección y explotación de inyección SQL.', 'DVWA o testphp.vulnweb.com'),
        ('wpscan', 'WPScan', 'wpscan', 'Audita instalaciones de WordPress.', 'un WordPress tuyo'),
        ('gobuster', 'Gobuster', 'gobuster', 'Descubre rutas y subdominios ocultos por fuerza bruta de diccionario.', 'tus laboratorios'),
        ('feroxbuster', 'feroxbuster', 'feroxbuster', 'Descubridor de rutas recursivo y rapidísimo, en Rust.', 'tus laboratorios'),
        ('ffuf', 'ffuf', 'ffuf', 'Fuzzing web muy rápido: rutas, parámetros, subdominios.', 'tus laboratorios'),
        ('commix', 'Commix', 'commix', 'Automatiza la inyección de comandos del sistema en webs.', 'tus laboratorios'),
    ],
    'Contraseñas': [
        ('hydra', 'Hydra', 'hydra', 'Prueba credenciales contra servicios de red (SSH, FTP, formularios…).', 'DVWA'),
        ('medusa', 'Medusa', 'medusa', 'Otro probador de credenciales por red, paralelo y rápido.', 'DVWA'),
        ('john', 'John the Ripper', 'john', 'Rompe hashes de contraseñas que ya tengas.', 'hashes de prueba propios'),
        ('hashcat', 'hashcat', 'hashcat', 'Rompe hashes aprovechando la GPU.', 'hashes de prueba propios'),
        ('crunch', 'crunch', 'crunch', 'Genera diccionarios a medida (patrones, longitudes…).', '—'),
    ],
    'Redes': [
        ('wireshark', 'Wireshark', 'wireshark-qt', 'Captura y analiza el tráfico de tu red.', 'tu propia red'),
        ('tcpdump', 'tcpdump', 'tcpdump', 'Captura de paquetes desde la terminal.', 'tu propia red'),
        ('bettercap', 'bettercap', 'bettercap', 'Navaja suiza para redes: sniffing, MITM… solo en tu red.', 'tu propia LAN'),
        ('ncat', 'Netcat (ncat)', 'nmap', 'La navaja de red: conecta, escucha, mueve datos entre puertos.', 'tu propia máquina'),
    ],
    'Explotación': [
        ('msfconsole', 'Metasploit', 'metasploit', 'Marco de explotación. Aquí, para lanzar módulos contra tus laboratorios.', 'tus laboratorios o VulnHub'),
        ('searchsploit', 'SearchSploit', 'exploitdb', 'Busca exploits conocidos en la base Exploit-DB, sin conexión.', '—'),
    ],
    'Anonimato · Tor · Deep Web': [
        ('tor', 'Tor', 'tor', 'La red Tor: enruta tu tráfico por tres saltos cifrados para anonimizarlo. Base de todo lo demás.', 'tu propia navegación'),
        ('torsocks', 'torsocks', 'torsocks', 'Mete cualquier comando dentro de Tor: «torsocks curl …» sale por la red Tor.', 'comprobar tu IP anónima'),
        ('proxychains', 'proxychains-ng', 'proxychains-ng', 'Encadena proxies (incluido Tor) para cualquier herramienta: «proxychains nmap …».', 'tus propias pruebas'),
        ('nyx', 'Nyx', 'nyx', 'Monitor de tu repetidor/relé Tor en la terminal: ancho de banda, circuitos, conexiones.', 'tu propio Tor'),
        ('onionshare', 'OnionShare', 'onionshare', 'Comparte ficheros o monta una web anónima y temporal en .onion, sin servidores.', 'compartir algo tuyo'),
        ('torbrowser-launcher', 'Tor Browser', 'torbrowser-launcher', 'El navegador para entrar a la web .onion con seguridad. Lo baja y lo verifica.', 'la red .onion'),
    ],
    'Pistas y notas': [
        ('cyberchef', 'CyberChef', 'cyberchef', 'Codifica, descodifica y transforma datos (base64, cifrados…).', '—'),
    ],
}


def _run(args, timeout=6, **kw):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout,
                              env={**os.environ, 'LC_ALL': 'C.UTF-8', 'LANG': 'C.UTF-8'}, **kw)
    except subprocess.TimeoutExpired as to:
        class Fail:
            returncode, timed_out = 1, True
            stdout = (to.stdout or b'').decode('utf-8', 'replace') if isinstance(to.stdout, bytes) else (to.stdout or '')
            stderr = (to.stderr or b'').decode('utf-8', 'replace') if isinstance(to.stderr, bytes) else (to.stderr or '')
        return Fail()
    except (OSError, subprocess.SubprocessError):
        class Fail:
            returncode, stdout, stderr, timed_out = 1, '', '', False
        return Fail()


# ================= candado de alcance =================
_HOSTNAME_RE = re.compile(r'^[a-z0-9]([a-z0-9-]{0,62})(\.[a-z0-9]([a-z0-9-]{0,62}))*$')


def _valid_host(host):
    """¿Tiene forma de IP, red o nombre de equipo de verdad? Corta la basura (comodines, flags de
    línea de orden, símbolos sueltos) antes de que llegue a clasificarse como propia o de un vecino."""
    if not host:
        return False
    try:
        ipaddress.ip_network(host, strict=False)
        return True
    except ValueError:
        pass
    return bool(_HOSTNAME_RE.fullmatch(host))


def host_of(target):
    """Saca el host de una URL, un host:puerto, una IP o una red. '' si no hay o si no tiene forma válida."""
    target = (target or '').strip()
    if not target:
        return ''
    if '://' in target:
        target = urllib.parse.urlsplit(target).hostname or ''
    elif target.startswith('[') and ']' in target:                 # [IPv6]:puerto
        target = target[1:target.index(']')]
    elif target.count(':') == 1 and '/' not in target:             # host:puerto
        target = target.split(':', 1)[0]
    elif '/' in target and not target.replace('.', '').replace('/', '').isdigit():
        target = target.split('/', 1)[0]                           # host/ruta (no una red x.x.x.x/24)
    host = target.strip('/').lower()
    return host if _valid_host(host) else ''


def _private(host):
    try:
        net = ipaddress.ip_network(host, strict=False)
        return net.is_private or net.is_loopback or net.is_link_local
    except ValueError:
        return host in ('localhost', 'localhost.localdomain', 'ip6-localhost') or host.endswith('.local') or host.endswith('.lab') or host.endswith('.home') or host.endswith('.arpa')


def extra():
    """Objetivos que el propio usuario ha marcado como suyos o con permiso por escrito."""
    try:
        data = json.loads(CONFIG.read_text())
        return {h: d for h, d in data.get('objetivos', {}).items() if isinstance(d, dict)}
    except (OSError, ValueError, AttributeError):
        return {}


def classify(target):
    """('mia'|'lab'|'autor-scan'|'autor-full'|'propia'|'desconocido', explicación)."""
    host = host_of(target)
    if not host:
        return 'desconocido', 'No reconozco ningún objetivo ahí.'
    if _private(host):
        kind = 'lab' if host in ('localhost', '127.0.0.1', '::1') else 'mia'
        return kind, 'Tu propia máquina.' if kind == 'lab' else 'Tu red local: es tuya, puedes auditarla.'
    if host in AUTHORIZED:
        scope, why = AUTHORIZED[host]
        return ('autor-scan' if scope == 'scan' else 'autor-full'), why
    mine = extra()
    if host in mine:
        return 'propia', mine[host].get('nota') or 'La marcaste como tuya o con permiso por escrito.'
    for h, d in mine.items():
        if host == h or host.endswith('.' + h):
            return 'propia', d.get('nota') or 'Dentro de un objetivo que marcaste como tuyo.'
    return 'desconocido', 'No es tuyo ni está en la lista de objetivos que autorizan pruebas.'


# Herramientas que solo descubren puertos/equipos o leen fuentes públicas (whois, DNS): es lo único
# que un sitio "solo escaneo" como scanme.nmap.org autoriza. Cualquier otra cuenta como ataque real.
PORT_SCAN_TOOLS = {'nmap', 'rustscan', 'masscan', 'arp-scan', 'whois', 'dnsrecon', 'amass', 'theHarvester',
                    'sherlock', 'spiderfoot', 'recon-ng'}


def action_for(exe):
    """Clasifica una herramienta para el candado de alcance: 'scan' (descubrir) o 'exploit' (atacar).

    Úsalo siempre que se vaya a lanzar una herramienta contra un objetivo, para no tener que acordarte
    tú mismo de qué herramientas son "solo mirar" y cuáles "tocan": una lista sola, no una por sitio.
    """
    return 'scan' if exe in PORT_SCAN_TOOLS else 'exploit'


def allowed(target, action='scan'):
    """¿Se puede? action: 'scan' | 'web' | 'exploit' | 'auditar'. Devuelve (sí, motivo)."""
    kind, why = classify(target)
    if kind in ('mia', 'lab', 'propia', 'autor-full'):
        return True, why
    if kind == 'autor-scan':
        if action in ('scan', 'auditar'):
            return True, why + ' (solo reconocimiento).'
        return False, 'Ese objetivo solo autoriza escaneo de puertos, no ' + ('exploits' if action == 'exploit' else 'ataques web') + '. ' + why
    return False, why + ' Practica contra un laboratorio tuyo, tu LAN, o un sitio que autorice pruebas. Si es tuyo o tienes permiso por escrito, añádelo en Objetivos.'


def remember_target(host, nota='', mine=True):
    host = host_of(host)
    if not host or _private(host) or host in AUTHORIZED:
        raise ValueError('Ese objetivo ya está cubierto o no es válido')
    if '/' in host:
        raise ValueError('Esto es para un dominio o una IP tuya, no un rango entero: una red grande no es "tuya" solo por escribirla.')
    try:
        ipaddress.ip_address(host)                                                 # una IP suelta: siempre vale
    except ValueError:
        if '.' not in host:
            raise ValueError('Eso parece un dominio de primer nivel (.com, .es…), no un sitio tuyo. Escribe el dominio completo (p. ej. "mi-web.es").')
    data = extra()
    data[host] = {'nota': ' '.join(nota.split())[:160] or 'Marcado por mí como propio o con permiso.', 'mío': bool(mine), 'at': time.time()}
    _save({'objetivos': data})
    return host


def forget_target(host):
    data = extra()
    data.pop(host_of(host), None)
    _save({'objetivos': data})


def _save(patch):
    try:
        data = json.loads(CONFIG.read_text())
    except (OSError, ValueError):
        data = {}
    data.update(patch)
    files._atomic(CONFIG, data)


def targets():
    """Lista para la pestaña Objetivos: lo tuyo, los labs activos y los públicos autorizados."""
    rows = [{'host': 'localhost / 127.0.0.1', 'tipo': 'mia', 'nota': 'Tu propia máquina. Vía libre.'},
            {'host': 'Tu red local (LAN)', 'tipo': 'mia', 'nota': 'Las IP privadas de tu casa. Vía libre.'}]
    for lab in running_labs().values():
        rows.append({'host': lab['url'], 'tipo': 'lab', 'nota': lab['nombre'] + ' — laboratorio tuyo en marcha.'})
    for host, (scope, why) in AUTHORIZED.items():
        rows.append({'host': host, 'tipo': 'autor-scan' if scope == 'scan' else 'autor-full', 'nota': why})
    for host, d in extra().items():
        rows.append({'host': host, 'tipo': 'propia', 'nota': d.get('nota', ''), 'tuyo': True})
    return rows


# ================= tu propia máquina (solo lectura) =================
def listening():
    """Puertos a la escucha en tu máquina: [(proto, dirección:puerto, programa)]."""
    out = _run(['ss', '-tulpnH']).stdout
    rows = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) < 5:
            continue
        proto, local = parts[0], parts[4]
        prog = re.search(r'users:\(\("([^"]+)"', line)
        rows.append((proto, local, prog.group(1) if prog else '—'))
    seen, uniq = set(), []
    for r in rows:
        if r[1] not in seen:
            seen.add(r[1])
            uniq.append(r)
    return sorted(uniq, key=lambda r: _portnum(r[1]))


def _portnum(addr):
    m = re.search(r':(\d+)$', addr)
    return int(m.group(1)) if m else 0


def connections():
    """Conexiones establecidas ahora mismo: [(local, remoto, programa)]."""
    out = _run(['ss', '-tunpH', 'state', 'established']).stdout
    rows = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) < 5:
            continue
        prog = re.search(r'users:\(\("([^"]+)"', line)
        rows.append((parts[3], parts[4], prog.group(1) if prog else '—'))
    return rows[:60]


def firewall():
    """Estado del cortafuegos, con lo que se pueda leer sin ser root."""
    bits = []
    for unit, name in (('ufw', 'UFW'), ('firewalld', 'firewalld'), ('nftables', 'nftables')):
        state = _run(['systemctl', 'is-active', unit]).stdout.strip()
        if state == 'active':
            bits.append(name + ' activo')
    nft = _run(['nft', 'list', 'ruleset']).stdout
    rules = len(re.findall(r'\b(drop|reject|accept)\b', nft))
    if rules:
        bits.append(f'{rules} reglas nftables')
    if not bits:
        return 'Sin cortafuegos activo que yo pueda ver. En Arch puedes activar UFW: sudo pacman -S ufw && sudo ufw enable'
    return ' · '.join(bits)


def auth_events(limit=14):
    """Entradas y intentos de acceso recientes, de lo que el registro deje leer."""
    out = _run(['journalctl', '-q', '-n', '400', '--no-pager', '-o', 'short-iso',
                '_COMM=sshd', '+', '_COMM=sudo', '+', 'SYSLOG_FACILITY=10']).stdout
    rows = []
    for line in out.splitlines():
        low = line.lower()
        if 'failed password' in low or 'authentication failure' in low or 'invalid user' in low:
            rows.append(('fallo', line[:160]))
        elif 'accepted' in low or 'session opened' in low or 'new session' in low:
            rows.append(('ok', line[:160]))
    if not rows:
        last = _run(['last', '-n', str(limit), '-w']).stdout.splitlines()
        rows = [('ok', l[:160]) for l in last if l and not l.startswith('wtmp')]
    if not rows:
        return [('info', 'No puedo leer el registro de accesos. Para verlo: sudo usermod -aG systemd-journal $USER (y vuelve a entrar).')]
    return rows[-limit:]


# ================= tu red (sin escanear: solo lo ya conocido) =================
def own_ips():
    out = _run(['ip', '-j', 'addr']).stdout
    ips = []
    try:
        for dev in json.loads(out):
            for a in dev.get('addr_info', []):
                if a.get('family') == 'inet' and not a['local'].startswith('127.'):
                    ips.append((dev.get('ifname', '?'), a['local'] + '/' + str(a.get('prefixlen', 24))))
    except (ValueError, KeyError):
        pass
    return ips


def gateway():
    out = _run(['ip', '-j', 'route', 'show', 'default']).stdout
    try:
        return json.loads(out)[0].get('gateway', '')
    except (ValueError, KeyError, IndexError):
        return ''


def neighbors():
    """Vecinos ya conocidos de tu LAN (caché ARP), sin lanzar ningún escaneo. [(ip, mac, estado)]."""
    out = _run(['ip', '-j', 'neigh']).stdout
    rows = []
    try:
        for n in json.loads(out):
            ip = n.get('dst', '')
            if ip and ':' not in ip and n.get('lladdr'):
                rows.append((ip, n.get('lladdr', ''), (n.get('state') or ['?'])[0] if isinstance(n.get('state'), list) else n.get('state', '?')))
    except (ValueError, KeyError):
        pass
    return sorted(rows, key=lambda r: tuple(int(x) for x in r[0].split('.')) if r[0].count('.') == 3 else (0,))


def sweep(timeout=40):
    """Barrido suave de TU LAN para descubrir qué hay vivo. Usa nmap si está; si no, el ARP de siempre."""
    ips = own_ips()
    if not ips:
        return [], 'No veo ninguna IP de red local.'
    net = ipaddress.ip_interface(ips[0][1]).network
    if net.prefixlen < 22:                                         # redes enormes: no barremos a lo bestia
        return neighbors(), 'Tu red es muy grande; te muestro solo los vecinos ya conocidos.'
    if not shutil.which('nmap'):
        return neighbors(), 'Instala nmap para un barrido completo (sudo pacman -S nmap). De momento, los vecinos conocidos.'
    out = _run(['nmap', '-sn', '-T4', '--max-retries', '1', str(net)], timeout=timeout).stdout
    found = []
    ip = None
    for line in out.splitlines():
        m = re.search(r'Nmap scan report for (?:(\S+) \()?([\d.]+)\)?', line)
        if m:
            ip = m.group(2)
            found.append([ip, '', m.group(1) or ''])
        elif 'MAC Address' in line and ip:
            mac = re.search(r'MAC Address: (\S+) \((.*)\)', line)
            if mac:
                found[-1][1] = mac.group(1) + ' · ' + mac.group(2)
    return [(f[0], f[1], f[2]) for f in found], f'{len(found)} equipos vivos en {net}.'


# ================= mapa de la LAN: recordar qué equipos ya conocías =================
DEVICES = STATE / 'dispositivos.json'


def _devices_load():
    try:
        return json.loads(DEVICES.read_text())
    except (OSError, ValueError):
        return {}


def _devices_save(data):
    STATE.mkdir(parents=True, exist_ok=True)
    files._atomic(DEVICES, data)


def known_devices():
    """Equipos de tu LAN que ya has visto antes en este PC, por IP: {'ip','mac','nombre','primera_vez','vista'}."""
    return _devices_load()


def sweep_y_recordar(timeout=40):
    """Como sweep(), pero recordando qué equipos conocías ya: para el Panel y para avisar de intrusos.

    Devuelve (encontrados, motivo, nuevos): encontrados es la lista de sweep() tal cual, y nuevos son
    las IPs de ese barrido que no habías visto antes desde este PC.
    """
    encontrados, motivo = sweep(timeout)
    known = _devices_load()
    nuevos = []
    now = time.time()
    for ip, mac, nombre in encontrados:
        if ip not in known:
            nuevos.append(ip)
            known[ip] = {'ip': ip, 'mac': mac, 'nombre': nombre, 'primera_vez': now, 'vista': now}
        else:
            known[ip]['mac'] = mac or known[ip].get('mac', '')
            known[ip]['nombre'] = nombre or known[ip].get('nombre', '')
            known[ip]['vista'] = now
    _devices_save(known)
    return encontrados, motivo, nuevos


def forget_device(ip):
    """Quita un equipo de la lista de conocidos (por si cambió de dueño o quieres que vuelva a avisar de él)."""
    known = _devices_load()
    known.pop(ip, None)
    _devices_save(known)


# ================= parte defensivo: lo que escuchas, explicado =================
# puerto -> (nombre, qué es, riesgo si escucha más allá de 127.0.0.1, cómo cerrarlo)
PUERTOS_CONOCIDOS = {
    21: ('FTP', 'Transferencia de archivos, a menudo sin cifrar: usuario y contraseña viajan en claro.', 'medio', 'Si lo necesitas, usa SFTP (va por SSH) en su lugar.'),
    22: ('SSH', 'Acceso remoto a una terminal.', 'alto', 'Si no entras desde fuera de tu LAN, bloquéalo en el cortafuegos hacia internet. Si entras desde fuera, usa solo claves (nunca contraseña) e instala fail2ban.'),
    23: ('Telnet', 'Terminal remota sin cifrar: la contraseña viaja en claro.', 'alto', 'Desactívalo del todo; usa SSH.'),
    80: ('HTTP web', 'Un servidor web sin cifrar.', 'medio', 'Si no sirves nada a propósito, para ese servicio. Si sí, pasa a HTTPS (443).'),
    139: ('NetBIOS/Samba', 'Compartir carpetas al estilo Windows.', 'medio', 'Átalo a tu LAN; nunca lo expongas a internet.'),
    443: ('HTTPS web', 'Un servidor web cifrado.', 'bajo', 'Normal si sirves algo a propósito; comprueba que el certificado sea válido y esté al día.'),
    445: ('SMB', 'Compartir carpetas (el puerto que usó WannaCry).', 'alto', 'Nunca lo expongas a internet; mantén el sistema actualizado.'),
    631: ('CUPS (impresión)', 'Servicio de impresión.', 'bajo', 'Normal en un escritorio Linux; solo preocupa si escucha hacia fuera de tu LAN.'),
    3306: ('MySQL/MariaDB', 'Una base de datos SQL.', 'alto', 'No debería escuchar fuera de 127.0.0.1 salvo que lo necesites de verdad: pon bind-address = 127.0.0.1 en su configuración.'),
    3389: ('RDP (escritorio remoto Windows)', 'Acceso remoto de escritorio.', 'alto', 'No lo expongas nunca a internet sin VPN: es de los puntos de entrada más atacados que hay.'),
    5432: ('PostgreSQL', 'Otra base de datos SQL.', 'alto', 'Igual que MySQL: átala a 127.0.0.1 si no la necesitas desde fuera.'),
    5900: ('VNC', 'Escritorio remoto.', 'alto', 'Como RDP: nunca a internet sin VPN, y pon una contraseña fuerte.'),
    6379: ('Redis', 'Caché/base en memoria que por defecto no pide contraseña.', 'alto', 'Pon requirepass en su configuración, o átalo a 127.0.0.1: Redis sin clave es de las fugas más típicas que hay.'),
}


def _addr_host(direccion):
    """'0.0.0.0:22' -> '0.0.0.0'; '[::]:22' -> '::'; '192.168.1.5:80' -> '192.168.1.5'."""
    if direccion.startswith('['):
        return direccion[1:direccion.index(']')]
    return direccion.rsplit(':', 1)[0]


def defensa():
    """Tu propio Panel, pero mirado al revés: qué tienes escuchando, qué significa y cómo cerrarlo si no
    lo necesitas. No es una auditoría contra nadie más: es información de tu máquina, ya disponible en
    el Panel, explicada para que se entienda sin tener que saber de memoria qué es cada puerto."""
    filas = []
    alto = medio = 0
    ufw = _run(['systemctl', 'is-active', 'ufw']).stdout.strip() == 'active'
    for proto, direccion, programa in listening():
        puerto = _portnum(direccion)
        solo_local = _addr_host(direccion) in ('127.0.0.1', '::1')
        nombre, que_es, riesgo, arreglo = PUERTOS_CONOCIDOS.get(puerto, (programa, 'Puerto sin catalogar: revisa si el programa que lo abre te suena.', 'info', 'Si no lo reconoces, para el programa que lo tiene abierto (columna «Programa» del Panel) y mira qué era.'))
        if solo_local:
            riesgo_mostrado, alcance = 'bajo', 'Solo tu propia máquina (127.0.0.1): no se ve desde tu red.'
        else:
            riesgo_mostrado = riesgo
            alcance = 'Visible desde tu red local' + (', y posiblemente desde internet si tu router lo reenvía.' if riesgo in ('alto', 'medio') else '.')
            if riesgo == 'alto':
                alto += 1
            elif riesgo == 'medio':
                medio += 1
        fila = {'puerto': puerto, 'proto': proto, 'programa': programa, 'nombre': nombre, 'que_es': que_es,
                'riesgo': riesgo_mostrado, 'alcance': alcance, 'arreglo': arreglo}
        if not solo_local and riesgo in ('alto', 'medio') and ufw:
            fila['orden_cerrar'] = f'sudo ufw deny {puerto}/{proto}'
        filas.append(fila)
    if not filas:
        resumen = 'No tienes nada escuchando ahora mismo.'
    elif not alto and not medio:
        resumen = 'Nada que preocupe: lo que escucha hacia fuera es de riesgo bajo, o solo se ve desde tu propia máquina.'
    else:
        resumen = f'{alto} de riesgo alto y {medio} de riesgo medio visibles desde tu red (o más allá, si tu router los reenvía).'
    return {'filas': filas, 'resumen': resumen, 'alto': alto, 'medio': medio}


# ================= laboratorios (Docker/Podman, atados a 127.0.0.1) =================
def engine():
    for e in ('docker', 'podman'):
        if shutil.which(e):
            return e
    return ''


def _lab_url(lab):
    return f'http://127.0.0.1:{lab["puerto_host"]}'


def lab_run_cmd(eng, lab_id):
    """La orden exacta. El puerto se ata a 127.0.0.1 a propósito: el laboratorio NO debe salir a la red."""
    lab = LABS[lab_id]
    return [eng, 'run', '-d', '--rm', '--name', LAB_PREFIX + lab_id,
            '-p', f'127.0.0.1:{lab["puerto_host"]}:{lab["puerto"]}', lab['imagen']]


def running_labs():
    eng = engine()
    if not eng:
        return {}
    out = _run([eng, 'ps', '--filter', f'name={LAB_PREFIX}', '--format', '{{.Names}}']).stdout
    live = {}
    for name in out.split():
        lab_id = name[len(LAB_PREFIX):]
        if lab_id in LABS:
            live[lab_id] = {**LABS[lab_id], 'id': lab_id, 'url': _lab_url(LABS[lab_id])}
    return live


def start_lab(lab_id, solo=True):
    """Levanta un laboratorio. solo=True para antes los demás (cuida la RAM)."""
    eng = engine()
    if not eng:
        raise RuntimeError('Necesitas Docker o Podman. En Arch: sudo pacman -S docker && sudo systemctl enable --now docker (y añádete al grupo docker).')
    if lab_id not in LABS:
        raise ValueError('Ese laboratorio no existe')
    if solo:
        for other in running_labs():
            if other != lab_id:
                stop_lab(other)
    done = _run(lab_run_cmd(eng, lab_id), timeout=25)
    if done.returncode:
        err = done.stderr.strip()
        if 'Unable to find image' in err or 'manifest' in err.lower() or not err:
            raise RuntimeError('Descargando la imagen por primera vez; puede tardar un par de minutos. Vuelve a darle en cuanto baje.')
        if 'permission denied' in err.lower() or 'cannot connect' in err.lower():
            raise RuntimeError('Docker no responde. Arráncalo (sudo systemctl start docker) y añádete al grupo: sudo usermod -aG docker $USER.')
        if 'port is already allocated' in err.lower() or 'address already in use' in err.lower():
            raise RuntimeError(f'El puerto {LABS[lab_id]["puerto_host"]} ya está ocupado. Para lo que lo use y reintenta.')
        raise RuntimeError(err[:200])
    return _lab_url(LABS[lab_id])


def stop_lab(lab_id):
    eng = engine()
    if eng:
        _run([eng, 'rm', '-f', LAB_PREFIX + lab_id], timeout=20)


def pulling():
    """Imágenes que se están descargando ahora (para avisar en la interfaz)."""
    eng = engine()
    if not eng:
        return False
    return bool(_run([eng, 'ps', '--filter', f'name={LAB_PREFIX}', '--filter', 'status=created', '--format', '{{.Names}}']).stdout.strip())


def image_present(lab_id):
    """¿Ya tienes la imagen de este laboratorio descargada? Si no, levantarlo va a tardar (la baja primero)."""
    eng = engine()
    if not eng or lab_id not in LABS:
        return False
    return bool(_run([eng, 'images', '-q', LABS[lab_id]['imagen']], timeout=10).stdout.strip())


def pull_argv(lab_id):
    """La orden para bajar de antemano la imagen de un laboratorio, con su progreso real por delante."""
    eng = engine()
    if not eng or lab_id not in LABS:
        return []
    return [eng, 'pull', LABS[lab_id]['imagen']]


_CAPA_RE = re.compile(r'^([0-9a-fA-F]{12}):\s+(.+)$')


def pull_progreso(linea):
    """Traduce una línea de salida de `docker/podman pull` a {'capa','estado'}, o None si no dice nada
    (una línea vacía). 'capa' es el id corto de la capa si la línea lo trae, para poder contar cuántas
    de las que se han visto ya han terminado (Pull complete / Download complete / Already exists)."""
    linea = linea.strip()
    if not linea:
        return None
    m = _CAPA_RE.match(linea)
    if m:
        return {'capa': m.group(1), 'estado': m.group(2)[:70]}
    return {'capa': '', 'estado': linea[:80]}


# ================= herramientas instaladas =================
def have(exe):
    return bool(shutil.which(exe))


def tool_rack():
    """El menú de herramientas, marcando lo que tienes instalado."""
    rack = {}
    for group, items in TOOLS.items():
        rack[group] = [{'exe': e, 'nombre': n, 'paquete': p, 'para': d, 'practica': pr, 'instalado': have(e)} for e, n, p, d, pr in items]
    return rack


def installed_count():
    return sum(have(e) for items in TOOLS.values() for e, *_ in items)


def aur_helper():
    for h in ('yay', 'paru'):
        if shutil.which(h):
            return h
    return ''


# herramientas que NO están en pacman/AUR y se instalan con pipx: desde PyPI si el paquete es el
# bueno y de verdad (dnsrecon, sherlock-project), o si no, directo del propio repo del proyecto —
# theHarvester y recon-ng NO se instalan desde su nombre en PyPI: ese paquete lo tiene otra persona
# con una versión antigua (0.0.1) que no es la herramienta real, así que mejor ir a la fuente.
PIPX_TOOLS = {'theHarvester': 'git+https://github.com/laramies/theHarvester.git',
              'dnsrecon': 'dnsrecon', 'recon-ng': 'git+https://github.com/lanmaster53/recon-ng.git',
              'sherlock': 'sherlock-project'}
# herramientas que son webs: no se instalan, se abren
WEB_TOOLS = {'cyberchef': 'https://gchq.github.io/CyberChef/'}


def _pm():
    """El prefijo del gestor de paquetes: yay/paru si están, si no sudo pacman."""
    helper = aur_helper()
    return [helper] if helper else ['sudo', 'pacman']


def install_argv(pkg):
    """La orden real de instalación de un paquete de pacman/AUR."""
    return [*_pm(), '-S', '--needed', '--noconfirm', pkg]


def install_one_argv(exe, pkg):
    """Instala UNA herramienta por el método que le toca: pipx, web (no instala) o pacman/AUR."""
    if exe in WEB_TOOLS:
        return None                                                                # es una web: se abre, no se instala
    if exe in PIPX_TOOLS:
        source = PIPX_TOOLS[exe]
        # «pipx upgrade» quiere el nombre ya instalado, no una URL de git; ahí va el ejecutable, que coincide
        return ['bash', '-lc', f'command -v pipx >/dev/null || sudo pacman -S --needed --noconfirm python-pipx; '
                               f'pipx install {source} || pipx upgrade {exe}; pipx ensurepath']
    return install_argv(pkg)


def missing_packages():
    """Paquetes pacman/AUR de las herramientas que aún no tienes (sin pipx, sin web, sin repetir)."""
    pkgs = []
    for items in TOOLS.values():
        for e, n, pkg, *_ in items:
            if not have(e) and e not in PIPX_TOOLS and e not in WEB_TOOLS and pkg not in pkgs:
                pkgs.append(pkg)
    return pkgs


def missing_pipx():
    """Herramientas Python que faltan y se bajan con pipx."""
    return [(e, PIPX_TOOLS[e]) for e in PIPX_TOOLS if not have(e)]


def install_all_argv():
    """Un script resiliente que instala TODO lo que falte sin abortar si uno falla.

    Cada paquete va por su lado (continúa aunque uno no exista), los de Python por pipx, y avisa de lo
    que no entró (suele estar en BlackArch). [] si no falta nada.
    """
    pac, pipx = missing_packages(), missing_pipx()
    if not pac and not pipx:
        return []
    pm = ' '.join(_pm())
    lines = ['echo "Instalo lo que falte; si uno falla, sigo con el resto."', 'fallos=""']
    if pipx:
        lines.append('command -v pipx >/dev/null || sudo pacman -S --needed --noconfirm python-pipx')
    for pkg in pac:
        lines.append(f'echo; echo "· {pkg}"; {pm} -S --needed --noconfirm {pkg} || fallos="$fallos {pkg}"')
    for exe, source in pipx:
        lines.append(f'echo; echo "· {exe} (pipx)"; pipx install {source} || pipx upgrade {exe} || fallos="$fallos {exe}"')
    lines.append('echo; if [ -n "$fallos" ]; then echo "⚠ No entraron:$fallos"; echo "   Suelen estar en BlackArch: míralo en «Preparar el campo» → Instalar BlackArch."; else echo "✓ Todo instalado."; fi')
    return ['bash', '-lc', '; '.join(lines)]


# ================= BlackArch: el «Kali» de Arch (repo con 2800+ herramientas) =================
BLACKARCH_DOWNLOADS = 'https://blackarch.org/downloads.html'
# categorías de BlackArch, el equivalente al menú de Kali. Instalar una entera baja MUCHO: avisar.
BLACKARCH_GROUPS = [
    ('blackarch-scanner', 'Escáneres', 'Decenas de escáneres de red y web (nmap, masscan y mucho más).'),
    ('blackarch-recon', 'Reconocimiento', 'OSINT y enumeración: amass, recon-ng, theHarvester, sublist3r…'),
    ('blackarch-webapp', 'Web', 'Todo lo de webs: sqlmap, nikto, wpscan, gobuster, nuclei…'),
    ('blackarch-cracker', 'Contraseñas', 'john, hashcat, hydra, medusa y crackers de hashes.'),
    ('blackarch-fuzzer', 'Fuzzing', 'ffuf, wfuzz, feroxbuster y otros fuzzers.'),
    ('blackarch-exploitation', 'Explotación', 'metasploit, frameworks y colecciones de exploits.'),
    ('blackarch-sniffer', 'Red y sniffing', 'wireshark, bettercap, captura y MITM.'),
    ('blackarch-crypto', 'Cripto', 'Herramientas de cifrado, hashes y esteganografía.'),
]


_blackarch_cache = [0.0, False]


def blackarch_ready():
    """¿Está el repo de BlackArch configurado en pacman? (rápido, con caché de 30 s)."""
    now = time.time()
    if now - _blackarch_cache[0] < 30:
        return _blackarch_cache[1]
    out = _run(['pacman-conf', '--repo-list'], timeout=5)
    ready = 'blackarch' in out.stdout.split() if out.returncode == 0 else ('blackarch' in _run(['grep', '-l', 'blackarch', '/etc/pacman.conf'], timeout=3).stdout)
    _blackarch_cache[0], _blackarch_cache[1] = now, ready
    return ready


def blackarch_setup_argv():
    """Añade el repo de BlackArch, con verificación del strap.sh (paso de seguridad incluido)."""
    script = ('set -e; cd /tmp; echo "Bajando strap.sh de BlackArch…"; '
              'curl -fsSLO https://blackarch.org/strap.sh; '
              'echo; echo "SHA1 del fichero que has bajado:"; sha1sum strap.sh; '
              f'echo; echo "Compáralo con el que publica BlackArch en {BLACKARCH_DOWNLOADS} ANTES de seguir."; '
              'read -p "¿Coincide? Pulsa Enter para continuar, o Ctrl-C para abortar. "; '
              'chmod +x strap.sh; sudo ./strap.sh; sudo pacman -Syu --noconfirm; '
              'echo; echo "✓ BlackArch listo. Ya puedes instalar sus herramientas y grupos."')
    return ['bash', '-lc', script]


def blackarch_group_argv(group):
    """Instala una categoría entera de BlackArch (¡baja mucho!)."""
    return ['sudo', 'pacman', '-S', '--needed', '--noconfirm', group]


# ================= auditorías orquestadas (con candado) =================
AUDITS = {
    'puertos': ('Puertos rápidos', 'Los cien puertos TCP más habituales. Lo más rápido.'),
    'puertos_todos': ('Puertos · todos (TCP)', 'Los 65535 puertos TCP, uno a uno. Tarda más pero no se deja nada.'),
    'puertos_rango': ('Puertos · rango', 'Tú eliges el rango o la lista de puertos (abajo).'),
    'puertos_udp': ('Puertos UDP', 'Los puertos UDP más habituales. Necesita privilegios: se abre en terminal.'),
    'servicios': ('Servicios y versiones', 'Identifica qué programa y versión escucha en cada puerto.'),
    'os': ('Sistema operativo', 'Intenta averiguar el sistema operativo del objetivo. Necesita privilegios: se abre en terminal.'),
    'agresivo': ('Todo a la vez (agresivo)', 'Versión, sistema operativo, scripts básicos y ruta. Necesita privilegios: se abre en terminal.'),
    'vuln': ('Vulnerabilidades conocidas', 'Lanza los scripts de nmap que buscan fallos conocidos.'),
    'web': ('Revisión web', 'Busca configuraciones y archivos peligrosos en una web.'),
    'cabeceras': ('Cabeceras de seguridad', 'Comprueba las cabeceras HTTP de defensa de una web.'),
    'tls': ('Cifrado TLS', 'Revisa qué cifrados admite el HTTPS.'),
}
NEEDS_ROOT = {'puertos_udp', 'os', 'agresivo'}
SCAN_KINDS = {'puertos', 'puertos_todos', 'puertos_rango', 'puertos_udp', 'servicios', 'os', 'agresivo', 'vuln', 'tls'}


def audit_cmd(kind, target, rango=''):
    host = host_of(target)
    if kind == 'puertos':
        return ['nmap', '-T4', '-F', host]
    if kind == 'puertos_todos':
        return ['nmap', '-T4', '-p-', host]
    if kind == 'puertos_rango':
        return ['nmap', '-T4', '-p', rango or '1-1024', host]
    if kind == 'puertos_udp':
        return ['sudo', 'nmap', '-sU', '-T4', '--top-ports', '30', host]
    if kind == 'servicios':
        return ['nmap', '-sV', '-T4', '--version-light', host]
    if kind == 'os':
        return ['sudo', 'nmap', '-O', '-T4', host]
    if kind == 'agresivo':
        return ['sudo', 'nmap', '-A', '-T4', host]
    if kind == 'vuln':
        return ['nmap', '-T4', '--script', 'vuln', host]
    if kind == 'web':
        return ['nikto', '-host', target if '://' in target else 'http://' + host] if have('nikto') else ['whatweb', '-a', '3', target]
    if kind == 'tls':
        return ['nmap', '--script', 'ssl-enum-ciphers', '-p', '443', host]
    return []


# algunos tipos tardan de más por su propia naturaleza (todos los puertos, scripts de vulnerabilidades)
_TIMEOUTS = {'puertos_todos': 900, 'vuln': 400}


def audit(kind, target, rango='', timeout=None):
    """Lanza una auditoría sobre un objetivo permitido. Esto es lo que Codex y Claude orquestan.

    Devuelve {'ok', 'resumen', 'orden', 'salida', 'objetivo', 'tipo'}. Si hace falta privilegios ('root':True),
    la UI debe abrirla en terminal en vez de capturar la salida aquí.
    """
    timeout = timeout if timeout is not None else _TIMEOUTS.get(kind, 240)
    if kind not in AUDITS:
        return {'ok': False, 'resumen': 'No sé hacer esa auditoría.', 'orden': '', 'salida': '', 'objetivo': target, 'tipo': kind, 'root': False}
    ok, why = allowed(target, 'scan' if kind in SCAN_KINDS else 'web')
    if not ok:
        return {'ok': False, 'resumen': '🔒 Fuera de alcance: ' + why, 'orden': '', 'salida': '', 'objetivo': target, 'tipo': kind, 'root': False}
    if kind == 'cabeceras':
        return {**_headers(target, why), 'root': False}
    if kind in NEEDS_ROOT:
        cmd = audit_cmd(kind, target, rango)
        return {'ok': True, 'resumen': 'Necesita tu contraseña: se abre en una terminal.', 'orden': ' '.join(cmd), 'salida': '', 'objetivo': target, 'tipo': kind, 'root': True, 'argv': terminal_argv(cmd)}
    cmd = audit_cmd(kind, target, rango)
    if not cmd or not have(cmd[0]):
        return {'ok': False, 'resumen': f'Falta {cmd[0] if cmd else "la herramienta"}. Instálala para esta auditoría.', 'orden': ' '.join(cmd), 'salida': '', 'objetivo': target, 'tipo': kind, 'root': False}
    done = _run(cmd, timeout=timeout)
    STATE.mkdir(parents=True, exist_ok=True)
    text = (done.stdout + done.stderr).strip()
    if getattr(done, 'timed_out', False):
        return {'ok': False, 'resumen': f'Se ha cortado a los {timeout}s sin terminar (no es que no haya nada: es que no dio tiempo). Prueba un rango de puertos más pequeño o un tipo más rápido.',
                'orden': ' '.join(cmd), 'salida': text[:8000], 'objetivo': target, 'tipo': kind, 'root': False}
    return {'ok': done.returncode == 0 or bool(done.stdout), 'resumen': _summary(kind, text, why), 'orden': ' '.join(cmd), 'salida': text[:8000], 'objetivo': target, 'tipo': kind, 'root': False}


def _headers(target, why):
    import urllib.request
    url = target if '://' in target else 'http://' + host_of(target)
    want = {'content-security-policy': 'CSP (frena XSS e inyección de contenido)', 'strict-transport-security': 'HSTS (obliga a HTTPS)',
            'x-frame-options': 'Anti-clickjacking', 'x-content-type-options': 'Evita adivinar el tipo de contenido', 'referrer-policy': 'Controla el Referer'}
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Ágora-Legacy/1.0'})
        with urllib.request.urlopen(req, timeout=12) as resp:
            got = {k.lower(): v for k, v in resp.getheaders()}
    except Exception as error:
        return {'ok': False, 'resumen': 'No pude conectar: ' + str(error)[:120], 'orden': 'GET ' + url, 'salida': '', 'objetivo': target, 'tipo': 'cabeceras'}
    lines, faltan = [], []
    for h, desc in want.items():
        if h in got:
            lines.append(f'✓ {h}: {got[h][:80]}')
        else:
            lines.append(f'✗ falta {h} — {desc}')
            faltan.append(h)
    server = got.get('server', '')
    resumen = ('Están todas las cabeceras de defensa. 👏' if not faltan else f'Faltan {len(faltan)} cabeceras de defensa.') + (f' Servidor: {server}.' if server else '')
    return {'ok': True, 'resumen': resumen + ' ' + why, 'orden': 'GET ' + url, 'salida': '\n'.join(lines), 'objetivo': target, 'tipo': 'cabeceras'}


def resumir(kind, text, why=''):
    """Resume la salida de una auditoría (para el modo persistente, que recoge la salida en la UI)."""
    return _summary(kind, text, why)


# cabecera que falta -> (gravedad, qué hacer)
_CABECERA_SOLUCION = {
    'content-security-policy': ('alta', 'Añade una cabecera Content-Security-Policy que limite de dónde puede cargar scripts la página.'),
    'strict-transport-security': ('media', 'Añade Strict-Transport-Security: max-age=31536000; includeSubDomains para forzar HTTPS.'),
    'x-frame-options': ('media', 'Añade X-Frame-Options: DENY o SAMEORIGIN para evitar clickjacking.'),
    'x-content-type-options': ('baja', 'Añade X-Content-Type-Options: nosniff.'),
    'referrer-policy': ('baja', 'Añade Referrer-Policy: strict-origin-when-cross-origin o similar.'),
}


def hallazgos_de(kind, texto):
    """Saca hallazgos concretos (título, gravedad, qué hacer) de la salida de una auditoría, en vez de
    dejarla como un bloque de texto sin clasificar. Se usa para que el informe de campaña liste cada
    cosa encontrada con su gravedad y su arreglo, no solo el resumen de una línea."""
    out = []
    texto = texto or ''
    if kind == 'cabeceras':
        for m in re.finditer(r'✗ falta (\S+)', texto):
            h = m.group(1).lower()
            grav, sol = _CABECERA_SOLUCION.get(h, ('baja', f'Añade la cabecera {h}.'))
            out.append({'titulo': f'Falta la cabecera {h}', 'gravedad': grav, 'solucion': sol})
    elif kind == 'vuln':
        script = ''
        for linea in texto.splitlines():
            # el nombre del script va con un solo espacio tras la barra ("| nombre-script: "); los
            # subcampos (VULNERABLE, State...) van más sangrados ("|   VULNERABLE:"), por eso el espacio
            # único y no "[_ ]*" (que también habría colado esos subcampos como si fueran el nombre)
            m = re.match(r'^\| (\S.*?):\s*$', linea)
            if m:
                script = m.group(1)
            elif 'VULNERABLE' in linea and script:
                out.append({'titulo': script, 'gravedad': 'alta',
                            'solucion': 'Actualiza el servicio o aplica el parche de seguridad correspondiente a este fallo conocido.'})
                script = ''
    elif kind == 'tls':
        debiles = sorted(set(re.findall(r'(SSLv3|TLSv1\.0|RC4|NULL|EXPORT|DES|MD5)', texto)))
        if debiles:
            out.append({'titulo': 'Cifrados TLS débiles: ' + ', '.join(debiles), 'gravedad': 'alta',
                        'solucion': 'Desactiva esos protocolos/cifrados en la configuración del servidor y deja solo TLS 1.2+ con cifrados modernos.'})
    elif kind == 'web':
        for linea in texto.splitlines():
            if linea.startswith('+ ') and len(linea) > 3:
                out.append({'titulo': linea[2:140], 'gravedad': 'media',
                            'solucion': 'Revisa ese fichero o configuración expuesta: retíralo del servidor si no debería ser público, o protégelo con autenticación.'})
    return out


def _summary(kind, text, why):
    if kind in ('puertos', 'puertos_todos', 'puertos_rango', 'puertos_udp', 'servicios'):
        ports = re.findall(r'^(\d+)/(tcp|udp)\s+open\s+(\S+)(?:[ \t]+(.*))?$', text, re.M)
        if not ports:
            return 'No veo puertos abiertos (o el objetivo no respondió). ' + why
        shown = ', '.join(f'{p}/{proto} {svc}' + (f' ({ver.strip()})' if ver and kind == "servicios" else '') for p, proto, svc, ver in ports[:12])
        return f'{len(ports)} puertos abiertos: {shown}.'
    if kind == 'os':
        m = re.search(r'Running: (.+)', text) or re.search(r'OS details: (.+)', text) or re.search(r'Aggressive OS guesses: (.+)', text)
        return ('Parece ser: ' + m.group(1)[:120] + '.') if m else 'No he podido adivinar el sistema operativo (puede necesitar más puertos abiertos).'
    if kind == 'agresivo':
        ports = re.findall(r'^(\d+)/(tcp|udp)\s+open\s+(\S+)', text, re.M)
        osm = re.search(r'Running: (.+)', text)
        return f'{len(ports)} puertos abiertos.' + (f' Sistema: {osm.group(1)[:100]}.' if osm else '')
    if kind == 'vuln':
        hits = len(re.findall(r'VULNERABLE', text))
        return (f'⚠ {hits} posibles vulnerabilidades encontradas por los scripts.' if hits else 'Los scripts de vulnerabilidades no han marcado nada como VULNERABLE.')
    if kind == 'tls':
        weak = re.findall(r'(SSLv3|TLSv1\.0|RC4|NULL|EXPORT|DES|MD5)', text)
        grade = re.search(r'least strength: (\w)', text)
        return ('Cifrado correcto.' if not weak else f'⚠ Cifrados débiles: {", ".join(sorted(set(weak)))}.') + (f' Nota mínima: {grade.group(1)}.' if grade else '')
    if kind == 'web':
        osvdb = len(re.findall(r'OSVDB|\+ ', text))
        return f'Revisión web terminada ({osvdb} hallazgos marcados con +). Mira el detalle abajo.'
    return 'Auditoría terminada.'


# ================= montar laboratorios y conexiones =================
def in_group(group):
    return group in _run(['id', '-nG']).stdout.split()


def setup_steps():
    """Checklist para dejar el campo de tiro listo. Lo que pide root se da como orden para copiar."""
    eng = engine()
    steps = []
    docker = shutil.which('docker')
    if docker:
        up = _run(['docker', 'info'], timeout=8).returncode == 0
        if up:
            steps.append({'clave': 'docker', 'estado': 'ok', 'titulo': 'Docker funcionando', 'detalle': 'Listo para levantar laboratorios.', 'orden': ''})
        else:
            steps.append({'clave': 'docker', 'estado': 'parcial', 'titulo': 'Docker instalado pero parado', 'detalle': 'Arráncalo y que empiece solo al encender:', 'orden': 'sudo systemctl enable --now docker'})
        if not up or not in_group('docker'):
            steps.append({'clave': 'grupo', 'estado': 'ok' if in_group('docker') else 'falta', 'titulo': 'Usar Docker sin sudo', 'detalle': 'Añádete al grupo docker y vuelve a iniciar sesión:', 'orden': 'sudo usermod -aG docker $USER'})
    elif shutil.which('podman'):
        steps.append({'clave': 'podman', 'estado': 'ok', 'titulo': 'Podman funcionando', 'detalle': 'Sirve igual que Docker, y sin demonio.', 'orden': ''})
    else:
        steps.append({'clave': 'docker', 'estado': 'falta', 'titulo': 'Falta Docker (o Podman)', 'detalle': 'Es la vía rápida para los laboratorios, ligera para tu RAM:', 'orden': 'sudo pacman -S --needed docker && sudo systemctl enable --now docker && sudo usermod -aG docker $USER'})
    vms = shutil.which('virt-manager') or shutil.which('VBoxManage')
    steps.append({'clave': 'vm', 'estado': 'ok' if vms else 'opcional', 'titulo': 'Máquinas virtuales (opcional)', 'detalle': 'Para máquinas enteras de VulnHub. Pesa más que Docker; con 7 GB, una cada vez:',
                  'orden': '' if vms else 'sudo pacman -S --needed virt-manager qemu-full libvirt dnsmasq && sudo systemctl enable --now libvirtd && sudo usermod -aG libvirt $USER'})
    if not have('nmap'):
        steps.append({'clave': 'nmap', 'estado': 'falta', 'titulo': 'Nmap, la herramienta base', 'detalle': 'Para descubrir y escanear:', 'orden': 'sudo pacman -S --needed nmap'})
    steps.append({'clave': 'engine', 'estado': 'ok' if eng else 'falta', 'titulo': 'Motor de contenedores', 'detalle': ('Usando ' + eng + '.') if eng else 'Sin Docker ni Podman no puedo levantar laboratorios todavía.', 'orden': ''})
    ba = blackarch_ready()
    steps.append({'clave': 'blackarch', 'estado': 'ok' if ba else 'opcional',
                  'titulo': 'BlackArch — el «Kali» de Arch' + (' (instalado)' if ba else ''),
                  'detalle': ('Repo con 2800+ herramientas disponible. Úsalo desde Herramientas.' if ba else
                              'El repositorio que te pone al nivel de Kali/Parrot: 2800+ herramientas para pacman. Se añade con su verificación de seguridad desde el botón de Herramientas.'),
                  'orden': ''})
    return steps


def lab_help(lab_id):
    """Cómo entrar a un laboratorio y con qué credenciales."""
    lab = LABS.get(lab_id, {})
    creds = {'dvwa': 'Entra con admin / password, y pulsa «Create / Reset Database» la primera vez.',
             'juice-shop': 'No hace falta login: regístrate tú o empieza a trastear directamente. El panel de retos está en /#/score-board.',
             'bwapp': 'Regístrate la primera vez en /install.php, luego entra con bee / bug.',
             'webgoat': 'Regístrate con cualquier usuario; las lecciones van dentro.',
             'vapi': 'Es una API: pruébala con curl o Postman contra /createUser, /users/v1, etc.',
             'dvga': 'Entra directo. Prueba el endpoint /graphql y su interfaz GraphiQL para lanzar consultas.',
             'mutillidae': 'Entra directo. La primera vez ve a «Setup/reset the DB». Ajusta la dificultad arriba (Security Level).',
             'securedojo': 'Regístrate como jugador la primera vez. El panel de retos y el marcador van dentro.'}
    return {'url': _lab_url(lab) if lab else '', 'credenciales': creds.get(lab_id, ''),
            'conexion': 'Está atado a 127.0.0.1, así que solo se ve desde este PC. Eso es lo que quieres: nunca expongas un laboratorio vulnerable a la red.'}


def _wordlist(familia):
    """La mejor lista de palabras local para una familia, o un sitio razonable por defecto."""
    try:
        import nimbo_diccionarios
        got = nimbo_diccionarios.best_path(familia)
        if got:
            return got
    except Exception:
        pass
    return {'rutas web': '/usr/share/wordlists/dirb/common.txt', 'contraseñas': '/usr/share/wordlists/rockyou.txt',
            'usuarios': '/usr/share/wordlists/metasploit/unix_users.txt', 'subdominios': '/usr/share/wordlists/dnsmap.txt'}.get(familia, '')


def recon(target, timeout=90):
    """Reconocimiento pasivo de un dominio de un botón: whois + DNS + (si está) theHarvester.

    No toca el objetivo con escaneos de puertos: solo consulta fuentes públicas. Aun así pasa por el
    candado, porque solo tiene sentido sobre un dominio tuyo o autorizado.
    """
    host = host_of(target)
    if not host:
        return {'ok': False, 'resumen': 'No reconozco ningún dominio ahí.', 'bloques': []}
    ok, why = allowed(target, 'scan')
    if not ok:
        return {'ok': False, 'resumen': '🔒 ' + why, 'bloques': []}
    bloques = []
    if have('whois'):
        w = _run(['whois', host], timeout=20).stdout
        claves = {}
        for line in w.splitlines():
            m = re.match(r'\s*(Registrar|Creation Date|Registry Expiry Date|Name Server|Organization|Country):\s*(.+)', line, re.I)
            if m:
                claves.setdefault(m.group(1).title(), m.group(2).strip())
        bloques.append(('whois', '\n'.join(f'{k}: {v}' for k, v in claves.items()) or w[:600]))
    if have('dnsrecon'):
        d = _run(['dnsrecon', '-d', host], timeout=30).stdout
        hits = [l.strip() for l in d.splitlines() if re.search(r'\b(A|AAAA|MX|NS|TXT|SOA|CNAME)\b', l)][:30]
        bloques.append(('DNS', '\n'.join(hits) or 'Sin registros visibles.'))
    else:
        import socket
        try:
            bloques.append(('DNS', 'A: ' + socket.gethostbyname(host)))
        except OSError:
            pass
    if have('theHarvester'):
        h = _run(['theHarvester', '-d', host, '-b', 'duckduckgo'], timeout=timeout).stdout
        correos = sorted(set(re.findall(r'[\w.+-]+@[\w.-]+\.\w+', h)))
        subs = sorted(set(re.findall(r'[\w.-]+\.' + re.escape(host), h)))
        bloques.append(('theHarvester', (f'{len(correos)} correos: ' + ', '.join(correos[:15]) if correos else 'Sin correos públicos.') +
                        (f'\n{len(subs)} subdominios: ' + ', '.join(subs[:15]) if subs else '')))
    total = sum(len(b[1].splitlines()) for b in bloques)
    return {'ok': True, 'resumen': f'Reconocimiento de {host} terminado · {len(bloques)} fuentes, {total} líneas. ' + why,
            'bloques': bloques, 'objetivo': host}


def shodan_key():
    """La clave de Shodan guardada desde Recon, o la que exportaste en SHODAN_API_KEY."""
    try:
        saved = json.loads(CONFIG.read_text()).get('shodan_key', '')
    except (OSError, ValueError):
        saved = ''
    return saved or os.environ.get('SHODAN_API_KEY', '')


def set_shodan_key(key):
    _save({'shodan_key': (key or '').strip()})


def shodan(target, apikey=''):
    """Consulta Shodan (puertos y servicios que ya conoce de una IP, sin escanear). Necesita API key."""
    host = host_of(target)
    apikey = (apikey or shodan_key()).strip()
    if not apikey:
        return {'ok': False, 'resumen': 'Shodan necesita una API key. Consíguela gratis en shodan.io (cuenta) y pégala en Objetivos, o exporta SHODAN_API_KEY.'}
    import socket
    import urllib.request
    try:
        ip = host if re.match(r'^[\d.]+$', host) else socket.gethostbyname(host)
    except OSError:
        return {'ok': False, 'resumen': 'No pude resolver ' + host + '.'}
    try:
        with urllib.request.urlopen(f'https://api.shodan.io/shodan/host/{ip}?key={urllib.parse.quote(apikey)}', timeout=15) as r:
            data = json.loads(r.read().decode('utf-8', 'replace'))
    except Exception as error:
        return {'ok': False, 'resumen': 'Shodan no respondió: ' + str(error)[:120]}
    ports = data.get('ports', [])
    org = data.get('org', '') or data.get('isp', '')
    return {'ok': True, 'resumen': f'{ip} ({org}) — Shodan conoce {len(ports)} puertos: {", ".join(map(str, sorted(ports)))}.',
            'salida': json.dumps({k: data.get(k) for k in ('ports', 'hostnames', 'org', 'os', 'country_name', 'tags')}, indent=2, ensure_ascii=False)}


def starter(exe, target):
    """Una orden de arranque razonable para una herramienta contra un objetivo permitido."""
    host = host_of(target)
    url = target if '://' in target else ('http://' + host if host else '')
    table = {
        'nmap': ['nmap', '-A', '-T4', host or 'scanme.nmap.org'],
        'masscan': ['sudo', 'masscan', host or '127.0.0.1', '-p1-1000', '--rate', '1000'],
        'whatweb': ['whatweb', '-a', '3', url or 'http://127.0.0.1:3000'],
        'nikto': ['nikto', '-host', url or 'http://127.0.0.1:3000'],
        'sqlmap': ['sqlmap', '-u', (url or 'http://127.0.0.1:8080') + '/vulnerabilities/sqli/?id=1&Submit=Submit', '--batch', '--banner'],
        'gobuster': ['gobuster', 'dir', '-u', url or 'http://127.0.0.1:3000', '-w', _wordlist('rutas web')],
        'ffuf': ['ffuf', '-u', (url or 'http://127.0.0.1:3000') + '/FUZZ', '-w', _wordlist('rutas web')],
        'theHarvester': ['theHarvester', '-d', host or 'example.com', '-b', 'duckduckgo'],
        'sherlock': ['sherlock', '--timeout', '10', host or 'usuario'],
        'amass': ['amass', 'enum', '-passive', '-d', host or 'example.com'],
        'rustscan': ['rustscan', '-a', host or '127.0.0.1'],
        'feroxbuster': ['feroxbuster', '-u', url or 'http://127.0.0.1:3000', '-w', _wordlist('rutas web')],
        'commix': ['commix', '--url', (url or 'http://127.0.0.1:8080') + '/vulnerabilities/exec/', '--batch'],
        'medusa': ['medusa', '-h', host or '127.0.0.1', '-u', 'admin', '-P', _wordlist('contraseñas'), '-M', 'ssh'],
        'crunch': ['crunch', '4', '6', 'abcdef0123456789'],
        'ncat': ['ncat', '-h'],
        'arp-scan': ['sudo', 'arp-scan', '--localnet'],
        'recon-ng': ['recon-ng'],
        'tor': ['tor', '--version'],
        'torsocks': ['torsocks', 'curl', '-s', 'https://check.torproject.org/api/ip'],
        'proxychains': ['proxychains', '-q', 'curl', '-s', 'https://check.torproject.org/api/ip'],
        'nyx': ['nyx'],
        'hydra': ['hydra', '-h'],
        'dnsrecon': ['dnsrecon', '-d', host or 'example.com'],
        'whois': ['whois', host or 'example.com'],
        'searchsploit': ['searchsploit', 'apache'],
        'john': ['john', '--help'],
        'hashcat': ['hashcat', '--help'],
        'tcpdump': ['sudo', 'tcpdump', '-i', 'any', '-c', '50'],
    }
    return table.get(exe, [exe])


GUI_TOOLS = {'zaproxy', 'wireshark', 'msfconsole', 'bettercap', 'cyberchef', 'torbrowser-launcher', 'onionshare', 'spiderfoot'}


def terminal_argv(cmd, keep=True):
    """Konsole con la orden ya escrita y lista. keep deja una shell viva después para que sigas."""
    import shlex
    pretty = ' '.join(shlex.quote(c) for c in cmd)
    banner = 'printf "\\033[1;31m[ ÁGORA · MODO LEGACY ]\\033[0m %s\\n\\n" ' + shlex.quote(pretty)
    tail = '; echo; echo "— fin —"; exec bash' if keep else ''
    return ['konsole', '--hold', '-p', 'colors=Linux', '-e', 'bash', '-lc', banner + '; ' + pretty + tail]


def prepare(exe, target):
    """Lo que Codex y Claude usan para proponer un ataque: comprueba el alcance y devuelve la orden.

    {'ok', 'motivo', 'orden', 'argv'(konsole), 'gui'}.
    """
    gui = exe in GUI_TOOLS
    cmd = [exe] if gui else starter(exe, target)
    if not have(exe):
        return {'ok': False, 'motivo': f'{exe} no está instalado.', 'orden': ' '.join(cmd), 'argv': None, 'gui': gui}
    if target and not gui:
        ok, why = allowed(target, action_for(exe))
        if not ok:
            return {'ok': False, 'motivo': '🔒 ' + why, 'orden': ' '.join(cmd), 'argv': None, 'gui': gui}
    return {'ok': True, 'motivo': 'Listo. Revisa la orden antes de darle a Enter.', 'orden': ' '.join(cmd), 'argv': None if gui else terminal_argv(cmd), 'gui': gui}


# ================= entrar/salir de Modo Legacy =================
def enter_legacy():
    """Al entrar: los habitantes (mascotas) se apartan, para centrarse en ciberseguridad."""
    _run(['systemctl', '--user', 'stop', 'nimbo-habitantes'], timeout=10)


def leave_legacy():
    """Al salir: si las mascotas estaban encendidas por el usuario, vuelven."""
    import nimbo_extras
    if nimbo_extras.on('habitantes'):
        _run(['systemctl', '--user', 'start', 'nimbo-habitantes'], timeout=10)


def raw(exe, target):
    """Como prepare(), pero sin envolver en terminal: la orden tal cual, para ejecutarla y ver en vivo lo que hace.

    {'ok', 'motivo', 'argv'}. Nunca incluye herramientas gráficas ni que necesiten sudo (esas se quedan para terminal).
    """
    if exe in GUI_TOOLS:
        return {'ok': False, 'motivo': 'Esa herramienta tiene ventana propia: ábrela con «Abrir» en Herramientas.', 'argv': []}
    if not have(exe):
        return {'ok': False, 'motivo': f'{exe} no está instalado. Instálalo en Herramientas.', 'argv': []}
    cmd = starter(exe, target)
    if cmd and cmd[0] == 'sudo':
        return {'ok': False, 'motivo': 'Esa herramienta necesita privilegios: lánzala desde Herramientas (se abre en terminal).', 'argv': []}
    if target:
        ok, why = allowed(target, action_for(exe))
        if not ok:
            return {'ok': False, 'motivo': '🔒 ' + why, 'argv': []}
    return {'ok': True, 'motivo': 'Lanzando…', 'argv': cmd}


def for_agents():
    """Resumen que leen Codex y Claude para orquestar sin salirse del alcance."""
    labs = running_labs()
    lines = ['MODO LEGACY · campo de tiro de auditoría de Ágora.',
             'REGLA DE ORO: solo se escanea/ataca lo propio (localhost, tu LAN), tus laboratorios locales, o objetivos que publican que autorizan pruebas. Todo lo demás se rechaza.',
             'Motor de contenedores: ' + (engine() or 'ninguno (hace falta Docker/Podman)') + '.',
             'Laboratorios en marcha: ' + (', '.join(f'{v["nombre"]} ({v["url"]})' for v in labs.values()) if labs else 'ninguno.'),
             'Herramientas instaladas: ' + str(installed_count()) + '.',
             'Para auditar: nimbo_seguridad.audit(tipo, objetivo) con tipo en ' + ', '.join(AUDITS) + '.',
             'Objetivos públicos autorizados: ' + ', '.join(AUTHORIZED) + ' (scanme.nmap.org solo escaneo de puertos).']
    return '\n'.join(lines)
