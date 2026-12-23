"""Diccionarios (wordlists): las listas de palabras que usan gobuster, ffuf, hydra, john…

En vez de las diez contraseñas de prueba de la demo, aquí se descargan las listas de verdad
(rockyou, SecLists) a ~/.local/share/nimbo/wordlists, para tenerlas a mano en las herramientas.
Se bajan de GitHub (SecLists) o del paquete de Arch, según cuál.
"""
import shutil
from pathlib import Path

HOME = Path.home() / '.local/share/nimbo/wordlists'

# id -> {nombre, sobre, para, destino (nombre de fichero), url (descarga directa) o paquete (pacman/AUR)}
LISTAS = {
    'dirb-common': {'nombre': 'dirb/common', 'sobre': 'Rutas web comunes (~4.600). La de diario para gobuster/ffuf.', 'para': 'rutas web',
                    'destino': 'common.txt', 'url': 'https://raw.githubusercontent.com/danielmiessler/SecLists/master/Discovery/Web-Content/common.txt'},
    'directory-medium': {'nombre': 'directory-list 2.3 medium', 'sobre': 'El diccionario de rutas grande de DirBuster (~220.000). Para cuando common no basta.', 'para': 'rutas web',
                         'destino': 'directory-list-2.3-medium.txt', 'url': 'https://raw.githubusercontent.com/danielmiessler/SecLists/master/Discovery/Web-Content/directory-list-2.3-medium.txt'},
    'rockyou': {'nombre': 'rockyou (top 100k)', 'sobre': 'Las 100.000 contraseñas más usadas del famoso rockyou. Para hydra, john y hashcat.', 'para': 'contraseñas',
                'destino': 'rockyou-top100k.txt', 'url': 'https://raw.githubusercontent.com/danielmiessler/SecLists/master/Passwords/Common-Credentials/10-million-password-list-top-100000.txt'},
    'top-usernames': {'nombre': 'usuarios comunes', 'sobre': 'Los nombres de usuario que más se repiten. Para la parte -L de hydra.', 'para': 'usuarios',
                      'destino': 'usernames.txt', 'url': 'https://raw.githubusercontent.com/danielmiessler/SecLists/master/Usernames/top-usernames-shortlist.txt'},
    'subdominios': {'nombre': 'subdominios top 5k', 'sobre': 'Subdominios habituales, para gobuster dns / ffuf.', 'para': 'subdominios',
                    'destino': 'subdomains-top5000.txt', 'url': 'https://raw.githubusercontent.com/danielmiessler/SecLists/master/Discovery/DNS/subdomains-top1million-5000.txt'},
}

# el paquete entero de SecLists, por si prefieres tenerlo todo del tirón (AUR)
SECLISTS_PKG = 'seclists'


def local(dest):
    return HOME / dest


def have(lid):
    it = LISTAS.get(lid)
    return bool(it) and local(it['destino']).exists() and local(it['destino']).stat().st_size > 0


def catalogo():
    """El catálogo, marcando lo que ya tienes bajado y dónde."""
    out = []
    for lid, it in LISTAS.items():
        got = have(lid)
        out.append({**it, 'id': lid, 'instalado': got, 'ruta': str(local(it['destino'])) if got else ''})
    return out


def seclists_dir():
    """Si está instalado el paquete seclists del sistema, su carpeta (para enseñarla)."""
    for p in ('/usr/share/seclists', '/usr/share/wordlists/seclists'):
        if Path(p).exists():
            return p
    return ''


def download_argv(lid):
    """La orden real para bajar una lista con curl a su sitio. Se abre en terminal."""
    it = LISTAS.get(lid)
    if not it:
        return []
    dest = local(it['destino'])
    return ['bash', '-lc', f'mkdir -p {HOME} && curl -fL --progress-bar -o {dest} {it["url"]} && echo && echo "Guardado en {dest}"']


def download_all_argv():
    """Una sola orden para bajar de golpe todas las listas que falten. [] si no falta ninguna."""
    faltan = [lid for lid in LISTAS if not have(lid)]
    if not faltan:
        return []
    partes = [f'mkdir -p {HOME}']
    for lid in faltan:
        it = LISTAS[lid]
        partes.append(f'echo "· {it["nombre"]}" && curl -fL --progress-bar -o {local(it["destino"])} {it["url"]}')
    partes.append('echo && echo "Listo: diccionarios en ' + str(HOME) + '"')
    return ['bash', '-lc', ' && '.join(partes)]


def count():
    return sum(have(lid) for lid in LISTAS)


def best_path(familia):
    """La mejor lista local para una familia ('rutas web'|'contraseñas'|'usuarios'|'subdominios'), o ''.

    Mira primero las bajadas por Nimbo, luego el seclists del sistema, luego los clásicos de /usr/share.
    """
    for lid, it in LISTAS.items():
        if it['para'] == familia and have(lid):
            return str(local(it['destino']))
    sl = seclists_dir()
    if sl:
        guess = {'rutas web': sl + '/Discovery/Web-Content/common.txt',
                 'contraseñas': sl + '/Passwords/Common-Credentials/10-million-password-list-top-1000.txt',
                 'usuarios': sl + '/Usernames/top-usernames-shortlist.txt',
                 'subdominios': sl + '/Discovery/DNS/subdomains-top1million-5000.txt'}.get(familia, '')
        if guess and Path(guess).exists():
            return guess
    for classic in ('/usr/share/wordlists/dirb/common.txt', '/usr/share/wordlists/rockyou.txt'):
        if familia in ('rutas web', 'contraseñas') and Path(classic).exists():
            return classic
    return ''
