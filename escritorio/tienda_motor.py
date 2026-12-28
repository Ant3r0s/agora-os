"""Los programas que se pueden poner: buscarlos, saber qué traen, instalarlos y quitarlos sin tocar lo que usa Ágora.

Salen de dos sitios que el equipo ya tenía: los repositorios del sistema y Flathub (programas aislados).
Instala el propio sistema; la contraseña, si hace falta, la pide su ventana de siempre y aquí no se ve.
Antes de instalar o quitar se ensaya. No se instala nada que cambie piezas ya puestas, y nada de lo que necesita Ágora se va por «sobrar».
"""
import contextlib
import html
import importlib.util
import os
import re
import shutil
import subprocess
import threading
import time
import unicodedata
from pathlib import Path

HERE, TALLER = Path(__file__).resolve().parent, Path.home() / '.local/share/taller'
STATE = Path.home() / '.local/state/nimbo/tienda'
NAME = re.compile(r'[A-Za-z0-9@_+][A-Za-z0-9@._+-]{0,200}')
SHELVES = (('AudioVideo', 'Música y vídeo', 'musica', '#ee4f9b', ('AudioVideo', 'Audio', 'Video')), ('Graphics', 'Foto y dibujo', 'fotos', '#f5b21d', ('Graphics', 'Photography')),
           ('Game', 'Juegos', 'juegos', '#ff5d73', ('Game',)), ('Office', 'Trabajar', 'notas', '#5a8df0', ('Office',)), ('Network', 'Internet', 'web', '#25c0c8', ('Network',)),
           ('Education', 'Aprender', 'taller', '#2fb8a0', ('Education', 'Science')), ('Development', 'Programar', 'terminal', '#9b6be0', ('Development',)), ('Utility', 'Herramientas', 'ajustes', '#ff8f6b', ('Utility', 'System', 'Settings')))
# Para empezar: conocidos, de los que no tienen ya uno de Ágora
PICKS = ('org.inkscape.inkscape', 'org.audacityteam.audacity', 'com.valvesoftware.steam', 'org.signal.signal', 'org.freecad.freecad', 'org.musescore.musescore', 'org.kde.kdenlive', 'org.darktable.darktable', 'org.godotengine.godot',
         'net.lutris.lutris', 'org.kde.krita', 'org.stellarium.stellarium', 'com.spotify.client', 'fr.handbrake.ghb', 'org.supertuxproject.supertux', 'org.kde.gcompris', 'org.gnome.boxes', 'org.scummvm.scummvm', 'org.luanti.luanti', 'com.usebottles.bottles',
         'org.zotero.zotero', 'org.openshot.openshot', 'org.ardour.ardour', 'org.shotcut.shotcut')
# El suelo que pisa Ágora: esto no se quita desde aquí aunque alguien lo pida. Los nombres con * valen por su principio.
FLOOR = ('kwin', 'kwin-*', 'plasma-*', 'kglobalacceld', 'kscreen*', 'libplasma', 'systemsettings', 'spectacle', 'krfb', 'kdeconnect', 'kwallet*', 'powerdevil', 'polkit*', 'sddm*', 'linux', 'linux-*', 'systemd*', 'glibc', 'pacman*', 'flatpak',
         'pipewire*', 'wireplumber', 'networkmanager', 'bluez*', 'xdg-desktop-portal*', 'python', 'python-*', 'qt5-*', 'qt6-*', 'pyside*', 'gtk3', 'gtk4', 'gtk-layer-shell', 'vte*', 'webkit*', 'gst-*', 'gstreamer', 'mesa*', 'vulkan-*',
         'appstream', 'archlinux-appstream-data', 'snapper', 'snap-pac', 'limine*', 'grub', 'zsh', 'bash', 'nimbo-*', 'cachyos-settings', 'cachyos-keyring', 'archlinux-keyring', 'kio*', 'baloo*', 'breeze*', 'kf6*', 'layer-shell-qt')


def out(*args, timeout=25):
    done = subprocess.run(args, capture_output=True, text=True, timeout=timeout, env={**os.environ, 'LC_ALL': 'C.UTF-8'})
    if done.returncode:
        raise RuntimeError((done.stderr + done.stdout).strip()[-900:])
    return done.stdout


def said(*args, timeout=25):
    with contextlib.suppress(RuntimeError, OSError, subprocess.SubprocessError):
        return out(*args, timeout=timeout)
    return ''


def plain(text):
    """Sin tildes ni mayúsculas."""
    return ''.join(c for c in unicodedata.normalize('NFD', (text or '').casefold()) if not unicodedata.combining(c))


def ident(name):
    return name.lower().removesuffix('.desktop')


def size(n):
    for unit in ('B', 'kB', 'MB', 'GB'):
        if n < 1000 or unit == 'GB':
            return (f'{n:.1f}' if unit == 'GB' and n < 100 else f'{n:.0f}').replace('.', ',') + ' ' + unit
        n /= 1000
    return ''


def paragraphs(markup):
    """La descripción, en texto: párrafos y puntos."""
    text = re.sub(r'<li>\s*', '\n· ', markup or '')
    text = re.sub(r'</(p|ul|ol)>', '\n', text)
    text = html.unescape(re.sub(r'<[^>]+>', '', text))
    rows = [' '.join(x.split()) for x in text.split('\n') if x.strip()]
    return re.sub(r'\n\n(?=· )', '\n', '\n\n'.join(rows)) if rows else ''


# ---------- el catálogo ----------
class Catalogo:
    """Uno para todo el programa. Se carga aparte; las fichas completas se piden una a una."""

    def __init__(self):
        self.lock, self.rows, self.by, self.pool, self.parts = threading.RLock(), [], {}, None, {}
        self.packages, self.flats = set(), {}

    def load(self):
        import gi
        gi.require_version('AppStream', '1.0')
        from gi.repository import AppStream
        with self.lock:
            if self.pool is None:
                pool = AppStream.Pool()
                pool.set_flags(AppStream.PoolFlags.LOAD_OS_CATALOG | AppStream.PoolFlags.LOAD_FLATPAK)
                pool.load(None)
                flat, wanted = AppStream.BundleKind.FLATPAK, {AppStream.ComponentKind.DESKTOP_APP, AppStream.ComponentKind.CONSOLE_APP}
                for c in self.each(pool.get_components()):
                    if c.get_kind() not in wanted or not c.get_name():
                        continue
                    bundle, pkg = c.get_bundle(flat), c.get_pkgname()
                    if not bundle and not (pkg and NAME.fullmatch(pkg)):
                        continue
                    self.add(c, 'flathub' if bundle else 'sistema', bundle.get_id() if bundle else pkg)
                self.pool = pool
                self.rows = sorted(self.by.values(), key=lambda r: plain(r['nombre']))
            self.refresh()
        return self

    @staticmethod
    def each(box):
        return box.as_array() if hasattr(box, 'as_array') else box

    def add(self, c, origin, ref):
        key = ident(c.get_id())
        r = self.by.get(key)
        if r is None:
            r = self.by[key] = {'id': key, 'app': c.get_id().removesuffix('.desktop'), 'nombre': c.get_name(), 'dice': c.get_summary() or '', 'ramas': set(c.get_categories()), 'de': {}, 'icono': '', 'puesto': ''}
        r['de'][origin] = ref
        if origin == 'sistema' and c.get_summary():
            r['nombre'], r['dice'] = c.get_name(), c.get_summary()
        best = max((i for i in c.get_icons() if i.get_filename() and i.get_width() <= 128), key=lambda i: i.get_width(), default=None)
        if best is not None and (not r['icono'] or origin == 'flathub'):
            r['icono'] = best.get_filename()
        self.parts[key, origin] = c

    def refresh(self):
        """Qué está puesto ahora."""
        self.packages = set(said('pacman', '-Qq').split())
        self.flats = {}
        with contextlib.suppress(Exception):
            self.flats = {ref.get_name(): ref for one in installations() for ref in one.list_installed_refs()}
        for r in self.by.values():
            pkg, flat = r['de'].get('sistema'), r['de'].get('flathub', '')
            r['puesto'] = 'sistema' if pkg in self.packages else 'flathub' if flat.split('/')[1:2] and flat.split('/')[1] in self.flats else ''

    def shelf(self, key):
        want = next((set(s[4]) for s in SHELVES if s[0] == key), set())
        return [r for r in self.rows if want & r['ramas'] and r['icono']]

    def picks(self):
        return [r for r in (self.by.get(p) for p in PICKS) if r]

    def installed(self):
        """Lo que se puede abrir o quitar; las piezas que sostienen el escritorio no son programas tuyos."""
        return [r for r in self.rows if r['puesto'] and not floor(r['de'].get('sistema') if r['puesto'] == 'sistema' else r['id']) and r['id'] not in ('org.kde.discover',)]

    def search(self, text):
        """Por nombre primero; luego, lo que el catálogo entiende que buscas."""
        words = plain(text).split()
        if not words:
            return []
        with self.lock:
            order = {}
            for c in self.each(self.pool.search(text)):
                order.setdefault(ident(c.get_id()), len(order))
        whole = ' '.join(words)

        def rank(r):
            name = plain(r['nombre'])
            return (0 if name == whole else 1 if name.startswith(whole) else 2 if all(w in name for w in words) else 3, order.get(r['id'], 9999), name)
        return sorted((r for r in self.rows if r['id'] in order or all(w in plain(r['nombre'] + ' ' + r['id']) for w in words)), key=rank)[:300]

    def tools(self, text, known=()):
        """Herramientas sin ventana, para la terminal: las que encuentra el sistema y no salen con ficha."""
        words = [re.escape(w) for w in text.split() if len(w) > 1]
        if not words:
            return []
        have, rows = {p for r in self.rows for p in (r['de'].get('sistema'),) if p} | set(known), []
        for head, what in re.findall(r'^(\S+/\S+ .*)\n    (.*)$', said('pacman', '-Ss', *words), re.M):
            name = head.split('/', 1)[1].split()[0]
            if name in have or re.search(r'^lib|-(devel|docs?|debug|git|headers)$|^(python|perl|haskell|ruby|r|lib32|js|php|ocaml)-', name):
                continue
            have.add(name)
            rows.append({'id': name, 'app': name, 'nombre': name, 'dice': what, 'ramas': set(), 'de': {'sistema': name}, 'icono': '', 'puesto': 'sistema' if name in self.packages else '', 'terminal': True})
        low = plain(text)
        return sorted(rows, key=lambda r: (r['nombre'] != low, not r['nombre'].startswith(low), len(r['nombre'])))[:24]

    def card(self, row, origin):
        """La ficha entera."""
        c = self.parts.get((row['id'], origin))
        if c is None:
            info = dict(re.findall(r'^(\S[^:]*?)\s*: (.*)$', said('pacman', '-Si', '--', row['de']['sistema']), re.M))
            return {'texto': info.get('Description', row['dice']), 'autor': '', 'licencia': info.get('Licenses', ''), 'web': info.get('URL', ''), 'fotos': []}
        from gi.repository import AppStream
        with self.lock:
            shots = []
            for s in c.get_screenshots_all():
                pics = [i for i in s.get_images() if (i.get_url() or '').startswith('https://')]
                fit = [i for i in pics if 500 <= i.get_width() <= 1300] or pics
                if fit:
                    shots.append(min(fit, key=lambda i: abs((i.get_width() or 1600) - 800)).get_url())
            maker = c.get_developer()
            return {'texto': paragraphs(c.get_description()) or row['dice'], 'autor': (maker.get_name() if maker else '') or '', 'licencia': licence(c.get_project_license()),
                    'web': c.get_url(AppStream.UrlKind.HOMEPAGE) or '', 'fotos': shots[:6]}


def licence(text):
    text = text or ''
    if not text:
        return ''
    return 'De pago o cerrado: su código no se puede ver' if 'LicenseRef-proprietary' in text else 'Libre (' + text.split(' AND ')[0].removesuffix('-or-later').removesuffix('-only') + ')'


def installations():
    import gi
    gi.require_version('Flatpak', '1.0')
    from gi.repository import Flatpak
    rows = [Flatpak.Installation.new_system(None)]
    with contextlib.suppress(Exception):
        rows.append(Flatpak.Installation.new_user(None))
    return rows


# ---------- lo que necesita Ágora ----------
def floor(name):
    return any(name == f or f.endswith('*') and name.startswith(f[:-1]) for f in FLOOR)


_needs = None


def needs():
    """Los paquetes de los que tira el código de Ágora, leídos del propio código: módulos, bibliotecas y órdenes."""
    global _needs
    if _needs is not None:
        return _needs
    paths, words = set(), set()
    for file in [*HERE.glob('*.py'), *TALLER.glob('*.py'), *HERE.glob('*.js')]:
        with contextlib.suppress(OSError):
            text = file.read_text(encoding='utf-8', errors='replace')
            words |= {('m', m.split('.')[0]) for m in re.findall(r'^\s*(?:import|from) ([A-Za-z_][\w.]*)', text, re.M)}
            words |= {('g', a + '-' + b) for a, b in re.findall(r"require_version\('(\w+)', ?'([\d.]+)'\)", text)}
            words |= {('b', b) for b in re.findall(r"""['"](?:/usr/bin/)?([a-z][a-z0-9_.+-]{1,40})['"]""", text)}
    for kind, word in words:
        if kind == 'm':
            with contextlib.suppress(Exception):
                spec = importlib.util.find_spec(word)
                if spec and spec.origin and spec.origin.startswith('/usr/'):
                    paths.add(spec.origin)
        elif kind == 'g':
            paths.add(f'/usr/lib/girepository-1.0/{word}.typelib')
        elif found := shutil.which(word, path='/usr/bin'):
            paths.add(found)
    done = subprocess.run(['pacman', '-Qoq', *sorted(p for p in paths if os.path.exists(p))], capture_output=True, text=True, timeout=40)
    _needs = set(done.stdout.split())
    return _needs


# ---------- ensayar ----------
class No(Exception):
    """No se hace, y por qué. go: a dónde ir para arreglarlo."""

    def __init__(self, text, go=''):
        super().__init__(text)
        self.go = go


STALE = 'Primero pon el sistema al día: este programa necesita piezas más nuevas que las tuyas, y mezclarlas podría romper algo.'


def plan(row, origin):
    """{'baja': bytes, 'con': [lo que viene con él]} o No."""
    if origin == 'flathub':
        return plan_flat(row['de']['flathub'])
    pkg = row['de']['sistema']
    if not NAME.fullmatch(pkg):
        raise No('Ese nombre no es de un programa.')
    try:
        text = out('pacman', '-Sp', '--needed', '--print-format', '%n\t%v\t%s', '--', pkg)
    except RuntimeError as error:
        raise No(STALE if 'could not satisfy' in str(error) else 'El sistema no lo encuentra. Pon el equipo al día y vuelve a probar.', 'actualizar') from error
    have = {a: b for a, _, b in (x.partition(' ') for x in said('pacman', '-Q').splitlines())}
    rows = [x.split('\t') for x in text.splitlines() if x.count('\t') == 2]
    if any(n in have and have[n] != v for n, v, _s in rows):     # cambiaría algo ya puesto: eso solo lo hace la actualización, entera
        raise No(STALE, 'actualizar')
    clash = conflicts([n for n, _v, _s in rows], have)
    if clash:
        raise No(f'No puede estar a la vez que «{clash}», que ya tienes. Prueba con la versión de Flathub, si la hay.')
    return {'baja': sum(int(s) for _n, _v, s in rows if s.isdigit()), 'con': [n for n, _v, _s in rows if n != pkg], 'todos': [n for n, _v, _s in rows]}


def conflicts(names, have):
    """El primero de los que tienes que chocaría con lo nuevo, o ''."""
    if not names:
        return ''
    text = said('pacman', '-Si', '--', *names)
    for line in re.findall(r'^Conflicts With\s*: (.*(?:\n {10,}.*)*)', text, re.M):
        for word in line.split():
            name = re.split(r'[<>=]', word)[0]
            if name in have and name not in names and word == name:
                return name
    return ''


def plan_flat(ref):
    from gi.repository import GLib
    name, branch = ref.split('/')[1], ref.split('/')[-1]
    base = installations()[0]
    from gi.repository import Flatpak
    try:
        _ok, download, _full = base.fetch_remote_size_sync('flathub', Flatpak.Ref.parse(ref), None)
        meta = bytes(base.fetch_remote_metadata_sync('flathub', Flatpak.Ref.parse(ref), None).get_data()).decode('utf-8', 'replace')
    except GLib.Error as error:
        raise No('No llego a Flathub ahora mismo. Mira la conexión y vuelve a probar.') from error
    runtime = re.search(r'^runtime=([^/]+)/\S+?/(\S+)', meta, re.M)
    have = {(r.get_name(), r.get_branch()) for one in installations() for r in one.list_installed_refs()}
    return {'baja': download, 'con': [], 'base': bool(runtime and (runtime[1], runtime[2]) not in have), 'puede': allowed(meta), 'todos': [name], 'rama': branch}


def allowed(meta):
    """Lo que un programa aislado pide poder tocar, en cristiano."""
    part = re.search(r'^\[Context\]\n(.*?)(?=^\[|\Z)', meta, re.M | re.S)
    rows = dict(x.split('=', 1) for x in part[1].splitlines() if '=' in x) if part else {}
    files, shared, devices, words = [f for f in rows.get('filesystems', '').split(';') if f], rows.get('shared', ''), rows.get('devices', ''), []
    if any(f.split(':')[0] in ('host', 'home') for f in files):
        words.append('tus archivos' + (', solo leerlos' if all(f.endswith(':ro') for f in files if f.split(':')[0] in ('host', 'home')) else ''))
    elif any(f.startswith('xdg-') and not f.startswith(('xdg-run', 'xdg-config', 'xdg-data', 'xdg-cache')) for f in files):
        words.append('algunas de tus carpetas')
    if 'network' in shared:
        words.append('internet')
    if 'all' in devices.split(';'):
        words.append('cámara y aparatos conectados')
    return words


def plan_out(row):
    """Quitar: {'orden': [...], 'con': [...], 'libera': bytes} o No."""
    if row['puesto'] == 'flathub':
        name = row['de']['flathub'].split('/')[1]
        return {'orden': None, 'con': [], 'libera': 0, 'todos': [name]}
    pkg = row['de']['sistema']
    if floor(pkg):
        raise No('Este no se puede quitar: es una pieza de las que sostienen el escritorio.')
    try:
        text = out('pacman', '-Rsp', '--print-format', '%n\t%s', '--', pkg)
    except RuntimeError as error:
        who = re.findall(r'required by (\S+)', str(error))
        raise No('Lo necesita ' + (f'«{who[0]}»' if who else 'otro programa') + ', que se quedaría sin funcionar.') from error
    rows = [x.split('\t') for x in text.splitlines() if x.count('\t') == 1]
    extra, used = [n for n, _s in rows if n != pkg], pkg in needs()
    if any(floor(n) or n in needs() for n in extra):     # al sistema le parecen sobras, pero las usa Ágora: se quedan
        return {'orden': '-R', 'con': [], 'libera': next((int(s) for n, s in rows if n == pkg), 0), 'todos': [pkg], 'usa': used}
    return {'orden': '-Rs', 'con': extra, 'libera': sum(int(s) for _n, s in rows if s.isdigit()), 'todos': [n for n, _s in rows], 'usa': used}


# ---------- hacer ----------
def reason(text, code):
    """Por qué no ha podido ser, en cristiano."""
    if code in (126, 127):
        return 'Sin la contraseña no se instala nada. No ha cambiado nada.'
    if re.search(r'404|failed to synchronize|failed retrieving file', text):
        return 'Los programas del servidor ya son más nuevos que tu lista. Pon el sistema al día y vuelve a probar.'
    if 'unable to lock database' in text:
        return 'Otro programa está instalando algo ahora mismo. Espera a que acabe.'
    if 'conflict' in text:
        return 'Choca con algo que ya tienes. No ha cambiado nada.'
    if re.search(r'not enough free disk space|No space left', text):
        return 'No queda sitio en el disco.'
    if re.search(r'signature|PGP|invalid or corrupted', text):
        return 'Lo descargado no lleva la firma correcta, así que no se ha instalado.'
    if re.search(r'Could not resolve host|Connection|timed out', text, re.I):
        return 'Se ha cortado la conexión. No ha cambiado nada.'
    return 'No ha podido ser. ' + (next((x for x in reversed(text.splitlines()) if x.startswith('error')), '')[:160] or 'El sistema no ha dicho por qué.')


def hurdle():
    import sys
    if str(TALLER) not in sys.path:
        sys.path.append(str(TALLER))
    import nimbo_actualizar
    return nimbo_actualizar.hurdle()


def run_pacman(args, names, tell, ask=('pkexec',)):
    """Lo hace el sistema y sigue aunque se cierre la tienda. tell(parte 0..1, qué)."""
    STATE.mkdir(parents=True, exist_ok=True)
    log = STATE / 'ultima.log'
    with log.open('w', encoding='utf-8') as pen:
        child = subprocess.Popen(['systemd-inhibit', '--what=shutdown:sleep', '--who=Ágora', '--why=Se está instalando un programa', *ask, '/usr/bin/pacman', *args], stdin=subprocess.DEVNULL, stdout=pen, stderr=subprocess.STDOUT, start_new_session=True)
    total, shown = max(1, len(names)), None
    while True:
        code = child.poll()
        text = log.read_text(encoding='utf-8', errors='replace')
        got, put = len(re.findall(r'^ ?\S+ downloading\.\.\.$', text, re.M)), len(re.findall(r'^(?:installing|removing) \S+\.\.\.$', text, re.M))
        now = (min(.98, .05 + .6 * min(1, got / total) + .33 * min(1, put / total)) if got or put else 0, 'Colocándolo' if put else 'Descargando' if got else 'Esperando tu permiso')
        if now != shown:
            shown = now
            tell(*now)
        if code is not None:
            break
        time.sleep(.3)
    if code:
        raise No(reason(text, code), 'actualizar' if '404' in text or 'failed retrieving' in text else '')


def run_flat(refs, remove, tell):
    """refs: ['app/org.x.Y/x86_64/stable']; vacío para poner al día lo que haya."""
    import gi
    gi.require_version('Flatpak', '1.0')
    from gi.repository import Flatpak, GLib
    places = installations()
    base = next((p for p in places if refs and any(r.get_name() == refs[0].split('/')[1] for r in p.list_installed_refs())), places[0])
    job, seen = Flatpak.Transaction.new_for_installation(base, None), [0, 1]

    def ready(t):
        seen[1] = max(1, len(t.get_operations()))
        return True

    def step(_t, _op, progress):
        seen[0] += 1
        k = seen[0]
        progress.set_update_frequency(400)
        progress.connect('changed', lambda p: tell(min(.99, (k - 1 + p.get_progress() / 100) / seen[1]), 'Quitándolo' if remove else 'Descargando'))
    job.connect('ready', ready)
    job.connect('new-operation', step)
    try:
        for ref in refs:
            job.add_uninstall(ref) if remove else job.add_install('flathub', ref, None)
        if not refs:
            for r in base.list_installed_refs_for_update(None):
                job.add_update(r.format_ref(), None, None)
        tell(0, 'Preparándolo')
        job.run(None)
    except GLib.Error as error:
        text = str(error.message)
        raise No('Sin tu permiso no se toca nada.' if re.search(r'not allowed|not authorized|dismissed', text, re.I) else reason(text, 1).replace('El sistema no ha dicho por qué.', text[:160])) from error


def install(row, origin, tell):
    """Lo pone y devuelve el nombre de su lanzador, o ''."""
    stop = hurdle()
    if stop:
        raise No(stop)
    if origin == 'flathub':
        run_flat([row['de']['flathub']], False, tell)
        return launcher(row, origin)
    names = plan(row, origin)['todos']                   # se ensaya otra vez: pudo cambiar mientras leías la ficha
    run_pacman(['-S', '--noconfirm', '--needed', '--noprogressbar', '--color', 'never', '--', row['de']['sistema']], names, tell)
    if not said('pacman', '-Qq', '--', row['de']['sistema']).strip():
        raise No('El sistema dice que ha acabado, pero el programa no está.')
    return launcher(row, origin)


def remove(row, tell):
    stop = hurdle() if row['puesto'] == 'sistema' else ''
    if stop and 'batería' not in stop and 'sitio' not in stop:
        raise No(stop)
    way = plan_out(row)
    if row['puesto'] == 'flathub':
        return run_flat([row['de']['flathub']], True, tell)
    return run_pacman([way['orden'], '--noconfirm', '--noprogressbar', '--color', 'never', '--', row['de']['sistema']], way['todos'], tell)


def launcher(row, origin):
    """El lanzador que se ve en el menú."""
    if origin == 'flathub' or row['puesto'] == 'flathub':
        name = row['de']['flathub'].split('/')[1]
        return name if any((Path(d) / (name + '.desktop')).exists() for d in ('/var/lib/flatpak/exports/share/applications', Path.home() / '.local/share/flatpak/exports/share/applications')) else ''
    files = [Path(p) for p in said('pacman', '-Qlq', '--', row['de']['sistema']).split('\n') if re.search(r'/applications/[^/]+\.desktop$', p)]
    seen = [p for p in files if not re.search(r'^(NoDisplay|Hidden)\s*=\s*true', p.read_text(errors='replace') if p.is_file() else '', re.M | re.I)]
    return next((p.stem for p in seen if ident(p.name) == row['id']), seen[0].stem if seen else '')


def fresh_flats():
    """Cuántos programas aislados tienen versión nueva."""
    with contextlib.suppress(Exception):
        return sum(len(one.list_installed_refs_for_update(None)) for one in installations() if one.list_installed_refs())
    return 0


def asked(text, catalog):
    """De un enlace appstream:, un .flatpakref de Flathub o un nombre, la ficha que toca."""
    text = text.strip()
    if text.startswith(('appstream:', 'flatpak:')):
        text = text.split(':', 1)[1].strip('/')
    elif text.endswith('.flatpakref'):
        path = Path(text.removeprefix('file://'))
        body = path.read_text(encoding='utf-8', errors='replace')[:20000] if path.is_file() else ''
        name, url = re.search(r'^Name=(\S+)', body, re.M), re.search(r'^Url=(\S+)', body, re.M)
        if not name or not url or not url[1].startswith('https://dl.flathub.org/'):      # de otro sitio no se sabe quién responde
            return None
        text = name[1]
    return catalog.by.get(ident(text)) or next((r for r in catalog.rows if text in (r['de'].get('sistema'), r['app'])), None)
