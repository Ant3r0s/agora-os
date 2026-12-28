"""Los botones que cada programa pinta en su propia cabecera (minimizar, maximizar y cerrar): con la de vidrio encima, sobran.
Los programas los leen del escritorio y los quitan al momento, sin reiniciarlos. Las ventanas sueltas, fuera de Ágora, los necesitan: con una suelta, vuelven."""
import json
import subprocess
from pathlib import Path

FILE = Path.home() / '.config/nimbo/cabeceras.json'
KEY = 'org.gnome.desktop.wm.preferences', 'button-layout'
NONE, USUAL = ':', 'icon:minimize,maximize,close'


def settings(**new):
    now = {'quitar': True, 'antes': USUAL}
    try:
        now.update({k: v for k, v in json.loads(FILE.read_text()).items() if k in now and type(v) is type(now[k])})
    except (OSError, ValueError, AttributeError):
        pass
    if new:
        now.update(new)
        FILE.parent.mkdir(parents=True, exist_ok=True)
        fresh = FILE.with_suffix('.nuevo')
        fresh.write_text(json.dumps(now))
        fresh.replace(FILE)
    return now


def _run(*args):
    return subprocess.run(['gsettings', *args], capture_output=True, text=True, timeout=5)


def follow(loose=False):
    """Deja los botones como toca. loose: hay alguna ventana suelta."""
    now = settings()
    try:
        got = _run('get', *KEY)
        if got.returncode:
            return False
        have = got.stdout.strip().strip("'")
        bare = have.strip(':') in ('', 'icon', 'appmenu')
        if now['quitar'] and not loose:
            if not bare:
                settings(antes=have)
                _run('set', *KEY, NONE)
        elif have == NONE:
            _run('set', *KEY, now['antes'])
    except (OSError, subprocess.TimeoutExpired):
        return False
    return True
