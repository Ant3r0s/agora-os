#!/usr/bin/env python3
"""Instala Ágora OS en tu carpeta personal, encima de KDE Plasma. No pide contraseña ni toca el sistema.

    ./instalar.py --revisar       mira si tu equipo puede con ella y qué falta. No cambia nada
    ./instalar.py                 la instala y la arranca
    ./instalar.py --actualizar    cambia el código por el de esta carpeta y la reinicia
    ./instalar.py --quitar        lo devuelve todo a como estaba

Tus ajustes (~/.config/nimbo) y lo que Ágora recuerda (~/.local/state/nimbo) no se borran nunca.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE, HOME = Path(__file__).resolve().parent, Path.home()
SHARE, UNITS = HOME / '.local/share', HOME / '.config/systemd/user'
APPS, BIN = SHARE / 'applications', HOME / '.local/bin'
STATE = HOME / '.local/state/nimbo/instalacion.json'
# Los nombres de destino son los de siempre: el código, los servicios y D-Bus se buscan por ellos
TREES = {'escritorio': 'nimbo-centro', 'agentes': 'taller', 'servicio': 'taller-agentes',
         'piezas/terminal': 'agora-term', 'piezas/estacion': 'taller-estacion', 'piezas/fortaleza': 'agora-legacy'}
GUARDED = ('nimbo-centro', 'taller', 'taller-agentes')      # las que vigila la red de seguridad, con su propio git
START = ('taller-agentes', 'nimbo-centro', 'nimbo-atajos', 'nimbo-espacios', 'nimbo-isla', 'nimbo-habitantes')
MODULES = {'PyQt6': 'python-pyqt6', 'PyQt6.QtWebEngineCore': 'python-pyqt6-webengine', 'PyQt6.QtSvg': 'qt6-svg', 'gi': 'python-gobject', 'cairo': 'python-cairo', 'PIL': 'python-pillow', 'numpy': 'python-numpy',
           'psutil': 'python-psutil', 'requests': 'python-requests', 'dbus': 'python-dbus', 'dateutil': 'python-dateutil', 'bs4': 'python-beautifulsoup4', 'cryptography': 'python-cryptography',
           'pygments': 'python-pygments', 'wcwidth': 'python-wcwidth'}
TOOLS = {'kwin_wayland': 'kwin', 'qdbus6': 'qt6-tools', 'kwriteconfig6': 'kconfig', 'xdg-mime': 'xdg-utils', 'git': 'git', 'wl-copy': 'wl-clipboard', 'wpctl': 'wireplumber', 'notify-send': 'libnotify'}
TYPELIBS = {('Gtk', '3.0'): 'gtk3', ('GtkLayerShell', '0.1'): 'gtk-layer-shell', ('Vte', '2.91'): 'vte3', ('Secret', '1'): 'libsecret'}
EXTRA_LIBS = {('Gst', '1.0'): ('gstreamer y gst-plugins-base', 'grabar la pantalla'), ('Poppler', '0.18'): ('poppler-glib', 'imprimir un PDF'),
              ('AppStream', '1.0'): ('appstream', 'las fichas de la Tienda'), ('Flatpak', '1.0'): ('flatpak', 'los programas de Flathub en la Tienda')}
EXTRA = {'claude': 'pensar con Claude (Claude Code, con tu cuenta)', 'codex': 'pensar con ChatGPT (Codex, con tu cuenta)', 'llama-server': 'la IA local, sin internet', 'mpv': 'Música', 'yt-dlp': 'Música desde la red',
         'ffmpeg': 'convertir y grabar', 'tesseract': 'leer el texto de una imagen', 'pdftotext': 'buscar dentro de los PDF', 'playerctl': 'mandos de otras aplicaciones de música', 'brightnessctl': 'brillo',
         'kdeconnect-cli': 'el móvil', 'qrencode': 'los códigos para el móvil y la wifi', 'bwrap': 'probar Ágora en una ventana y el taller aparte de los agentes', 'node': 'traducir sin internet', 'zstd': 'descargar el traductor'}


def said(*args):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as error:
        return subprocess.CompletedProcess(args, 1, '', str(error))


def do(*args, quiet=False):
    done = said(*map(str, args))
    if done.returncode and not quiet:
        print('  aviso:', ' '.join(map(str, args))[:90], '·', (done.stderr or done.stdout).strip()[:160])
    return done.returncode == 0


def ctl(*args, **more):
    return do('systemctl', '--user', *args, **more)


def library(name, number):
    try:
        import gi
        gi.require_version(name, number)
        return True
    except (ImportError, ValueError):
        return False


def lacks():
    """Lo que hace falta y no está: [(qué, paquete)]."""
    out = []
    for name, package in MODULES.items():
        try:
            found = importlib.util.find_spec(name)
        except (ImportError, ValueError):
            found = None
        out += [] if found else [(name, package)]
    out += [(f'{name} {number}', package) for (name, number), package in TYPELIBS.items() if not library(name, number)]
    return out + [(tool, package) for tool, package in TOOLS.items() if not shutil.which(tool)]


def check(session=True):
    """Dice qué falta. Devuelve si se puede seguir."""
    good = True
    if sys.version_info < (3, 12):
        good = bool(print('✗ Hace falta Python 3.12 o más nuevo; tienes', sys.version.split()[0]))
    if session and (os.environ.get('XDG_SESSION_TYPE') != 'wayland' or 'KDE' not in os.environ.get('XDG_CURRENT_DESKTOP', '')):
        good = bool(print('✗ Entra en una sesión de Plasma 6 con Wayland y lánzalo desde ahí.'))
    missing = lacks()
    if missing:
        good = False
        print('✗ Falta:', ', '.join(name for name, _ in missing))
        names = ' '.join(dict.fromkeys(package for _, package in missing))
        print('  En Arch y derivadas:  sudo pacman -S --needed ' + names if shutil.which('pacman') else '  Son estos paquetes (el nombre cambia según tu distribución): ' + names)
    for tool, what in EXTRA.items():
        if not shutil.which(tool):
            print(f'· Sin {tool} no tendrás: {what}')
    for (name, number), (package, what) in EXTRA_LIBS.items():
        if not library(name, number):
            print(f'· Sin {package} no tendrás: {what}')
    if good:
        print('✓ Este equipo puede con Ágora.')
    return good


def ours():
    try:
        return json.loads(STATE.read_text())
    except (OSError, ValueError):
        return {}


def dirty(place):
    """Cambios tuyos sin guardar en una carpeta de Ágora."""
    return (place / '.git').is_dir() and bool(said('git', '-C', str(place), 'status', '--porcelain').stdout.strip())


def version():
    return said('git', '-C', str(HERE), 'describe', '--tags', '--always').stdout.strip() or 'sin git'


def copy_trees():
    for source, name in TREES.items():
        place = SHARE / name
        place.mkdir(parents=True, exist_ok=True)
        for old in place.iterdir():                          # el .git se queda: es a lo que vuelve la red de seguridad
            if old.name != '.git':
                shutil.rmtree(old) if old.is_dir() and not old.is_symlink() else old.unlink()
        shutil.copytree(HERE / source, place, dirs_exist_ok=True, symlinks=True, ignore=shutil.ignore_patterns('__pycache__', '.git'))
        if name in GUARDED:
            git = ('git', '-C', str(place), '-c', 'user.name=Ágora', '-c', 'user.email=agora@localhost', '-c', 'commit.gpgsign=false')
            if not (place / '.git').is_dir():
                do('git', 'init', '-q', place)
            do(*git, 'add', '-A')
            if said(*git, 'diff', '--cached', '--quiet').returncode:
                do(*git, 'commit', '-qm', 'Ágora OS ' + version())
    words = SHARE / 'taller-estacion/tessdata'
    if not words.exists() and Path('/usr/share/tessdata').is_dir():
        words.symlink_to('/usr/share/tessdata')
    tools = SHARE / 'nimbo'                                  # aquí conviven los modelos de IA: solo se añaden los guiones
    tools.mkdir(parents=True, exist_ok=True)
    for file in (HERE / 'piezas/navegador').glob('*.cjs'):
        shutil.copy2(file, tools / file.name)


def loose():
    """Los archivos sueltos: {destino: contenido}."""
    out = {UNITS / f.name: f.read_text() for f in (HERE / 'piezas/servicios').iterdir()}
    out |= {APPS / f.name: f.read_text().replace('@CASA@', str(HOME)) for f in (HERE / 'piezas/accesos').iterdir()}
    return out | {BIN / f.name: f.read_text() for f in (HERE / 'piezas/lanzadores').iterdir()}


def copy_loose(state):
    before, new = state.setdefault('antes', {}), state.setdefault('nuevos', [])
    for path, text in loose().items():
        path.parent.mkdir(parents=True, exist_ok=True)
        if str(path) not in before and str(path) not in new:
            if path.is_file():
                before[str(path)] = path.read_text()
            else:
                new.append(str(path))
        path.write_text(text)
        path.chmod(0o755 if path.parent == BIN else 0o644)


def save(state):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    fresh = STATE.with_suffix('.tmp')
    fresh.write_text(json.dumps(state, ensure_ascii=False, indent=1))
    fresh.replace(STATE)


def step(text):
    print('·', text, flush=True)


def tool(name, *args):
    return do(sys.executable, SHARE / 'nimbo-centro' / name, *args)


def wait_for(name, seconds=45):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        if said('busctl', '--user', 'status', name).returncode == 0:
            return True
        time.sleep(1)
    return False


def install(only_copy=False):
    state = ours()
    taken = [n for n in TREES.values() if (SHARE / n).exists() and any((SHARE / n).iterdir())]
    if taken and not state:
        sys.exit('Ya hay una Ágora que no puso este instalador (' + ', '.join(taken) + ' en ~/.local/share). No la toco: apártala tú si quieres esta.')
    unsaved = [n for n in GUARDED if dirty(SHARE / n)]
    if unsaved:
        sys.exit('Tienes cambios sin guardar en ' + ', '.join(unsaved) + '. Guárdalos o apártalos antes: no quiero pisarlos.')
    state |= {'version': version(), 'cuando': time.strftime('%Y-%m-%d %H:%M')}
    step('Copio Ágora a tu carpeta')
    save(state)
    copy_trees()
    copy_loose(state)
    save(state)
    if only_copy:
        return
    step('La arranco')
    ctl('daemon-reload')
    ctl('enable', *(s + '.service' for s in START), 'taller-wifi.timer')
    ctl('restart', *(s + '.service' for s in START))
    if not wait_for('org.nimbo.Centro'):
        sys.exit('Ágora no ha llegado a arrancar, así que KDE sigue como estaba.\n  Mira por qué:  journalctl --user -u nimbo-centro -n 50\n  Vuelve atrás:  ./instalar.py --quitar')
    step('Los programas de Ágora abren tus archivos')
    tool('propios.py', '--poner')
    step('El bloqueo, el apagado y las teclas')
    tool('pantallas/instalar.py')
    tool('atajos_kde.py')
    tool('tecla_windows.py')
    step('El panel de KDE se retira; vuelve solo si Ágora falla')
    tool('concha.py', '--poner')
    print('\nÁgora OS está en marcha. Meta abre las aplicaciones, Meta + K busca, y Meta + Mayús + Esc la aparta si algo se atasca.\nPara dejarlo todo como estaba:  ./instalar.py --quitar')


def remove():
    state = ours()
    if not state:
        sys.exit('Aquí no hay ninguna Ágora puesta por este instalador.')
    unsaved = [n for n in GUARDED if dirty(SHARE / n)]
    if unsaved:
        sys.exit('Tienes cambios sin guardar en ' + ', '.join(unsaved) + '. Guárdalos en otro sitio antes de quitarla.')
    step('Vuelve el escritorio de KDE')
    tool('concha.py', '--quitar')
    tool('tecla_windows.py', '--deshacer')
    tool('atajos_kde.py', '--deshacer')
    tool('pantallas/instalar.py', '--quitar')
    tool('propios.py', '--quitar')
    step('Paro lo de Ágora')
    names = [f.name for f in (HERE / 'piezas/servicios').iterdir()]
    ctl('disable', '--now', *names, quiet=True)
    for script in ('nimbo-centro-atajos', 'nimbo-espacios', 'nimbo-habitantes', 'taller-voz-atajo'):
        do(SHARE / 'taller/register-kwin-script', '--quitar', script, quiet=True)
    step('Quito sus archivos')
    for path in state.get('nuevos', []):
        Path(path).unlink(missing_ok=True)
    for path, text in state.get('antes', {}).items():
        Path(path).write_text(text)
    for name in TREES.values():
        shutil.rmtree(SHARE / name, ignore_errors=True)
    ctl('daemon-reload')
    do('update-desktop-database', APPS, quiet=True)
    STATE.unlink(missing_ok=True)
    print('\nQuitada. Tus ajustes siguen en ~/.config/nimbo y tu memoria en ~/.local/state/nimbo, por si vuelves.')


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else ''
    if os.geteuid() == 0:
        sys.exit('Sin sudo: Ágora vive en tu carpeta y no necesita ser administrador.')
    if what == '--revisar':
        sys.exit(0 if check() else 1)
    if what == '--solo-copiar':                              # la usan la prueba en ventana y el laboratorio
        return install(only_copy=True)
    if what == '--quitar':
        return remove()
    if what == '--actualizar' and not ours():
        sys.exit('Aquí no hay ninguna Ágora que actualizar. Lánzalo sin nada para instalarla.')
    if what not in ('', '--actualizar'):
        sys.exit(__doc__)
    return install() if check() else sys.exit(1)


if __name__ == '__main__':
    main()
