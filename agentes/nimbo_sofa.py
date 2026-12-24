"""Modo sofá: buscar un vídeo y ponerlo en la tele con mpv, sin abrir el navegador.

La búsqueda la hace yt-dlp. SponsorBlock solo recibe cuatro caracteres de la huella del vídeo, no cuál es.
"""
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

R = Path(os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}'))
SOCKET, NOW = R / 'nimbo-sofa.sock', R / 'nimbo-sofa.json'
HERE = Path(__file__).parent
APP = 'nimbo-sofa'
SKIP = ('sponsor', 'selfpromo', 'interaction')
KEYS = {'pausa': ['cycle', 'pause'], 'atras': ['seek', -10], 'adelante': ['seek', 30], 'subtitulos': ['cycle', 'sub'], 'cerrar': ['quit']}


def missing():
    need = [name for name in ('mpv', 'yt-dlp') if not shutil.which(name)]
    if not any(shutil.which(n) for n in ('deno', 'node', 'bun', 'qjs')):
        need.append('deno')                       # YouTube exige resolver un reto en JavaScript
    return 'sudo pacman -S --needed ' + ' '.join(need) if need else ''


def video(url):
    """Identificador de YouTube, o ''."""
    parts = urllib.parse.urlsplit(str(url))
    host = (parts.hostname or '').removeprefix('www.').removeprefix('m.').removeprefix('music.')
    found = parts.path[1:] if host == 'youtu.be' else (urllib.parse.parse_qs(parts.query).get('v') or [''])[0] if host == 'youtube.com' and parts.path == '/watch' else \
        parts.path.split('/')[2] if host == 'youtube.com' and re.match(r'/(shorts|live|embed)/.', parts.path) else ''
    return found if re.fullmatch(r'[\w-]{11}', found) else ''


def search(text, count=8):
    text = ' '.join(str(text).split())[:120]
    if not text:
        raise ValueError('Escribe qué quieres ver')
    if missing():
        raise RuntimeError('Falta instalar: ' + missing())
    done = subprocess.run(['yt-dlp', '--ignore-config', '--flat-playlist', '--no-warnings', '-J', '--', f'ytsearch{count}:{text}'], capture_output=True, text=True, timeout=40)
    if done.returncode:
        raise RuntimeError('YouTube no respondió. Si sigue igual, actualiza yt-dlp.')
    rows = []
    for e in json.loads(done.stdout).get('entries') or []:
        if re.fullmatch(r'[\w-]{11}', str(e.get('id'))):
            rows.append({'id': e['id'], 'titulo': str(e.get('title') or '')[:140], 'canal': str(e.get('channel') or e.get('uploader') or '')[:60], 'dura': clock(e.get('duration'))})
    return rows


def clock(seconds):
    s = int(seconds or 0)
    return '' if not s else f'{s // 3600}:{s // 60 % 60:02}:{s % 60:02}' if s >= 3600 else f'{s // 60}:{s % 60:02}'


def command(*args, wait=2):
    """Una orden a mpv por su enchufe. Devuelve el dato, o None si no está abierto."""
    try:
        with socket.socket(socket.AF_UNIX) as link:
            link.settimeout(wait)
            link.connect(str(SOCKET))
            link.sendall(json.dumps({'command': list(args), 'request_id': 7}).encode() + b'\n')
            data = b''
            while True:
                piece = link.recv(65536)
                if not piece:
                    return None
                data += piece
                for line in data.split(b'\n')[:-1]:
                    row = json.loads(line)
                    if row.get('request_id') == 7:
                        return row.get('data', True) if row.get('error') == 'success' else None
    except (OSError, ValueError):
        return None


def segments(ident):
    """Tramos patrocinados. Si SponsorBlock no contesta, se ve el vídeo entero."""
    prefix = hashlib.sha256(ident.encode()).hexdigest()[:4]
    query = urllib.parse.urlencode({'categories': json.dumps(SKIP)})
    try:
        with urllib.request.urlopen(urllib.request.Request(f'https://sponsor.ajay.app/api/skipSegments/{prefix}?{query}', headers={'User-Agent': 'Ágora'}), timeout=6) as r:
            return pick(json.loads(r.read(2_000_000)), ident)
    except (OSError, ValueError):
        return []


def pick(rows, ident):
    return sorted((float(s['segment'][0]), float(s['segment'][1])) for row in rows if row.get('videoID') == ident for s in row.get('segments', [])
                  if s.get('actionType', 'skip') == 'skip' and s['segment'][1] - s['segment'][0] > 1)


def screens():
    from bridge import run
    return run("return workspace.screens.map(s=>s.name);")


def tv(names):
    """La tele es la primera pantalla que no sea la del portátil."""
    return next((n for n in names if not n.startswith(('eDP', 'LVDS'))), names[0] if names else '')


def arguments(target, screen=''):
    return ['mpv', '--no-config', '--no-terminal', '--force-window=immediate', '--fs', f'--wayland-app-id={APP}', f'--input-ipc-server={SOCKET}', f'--script={HERE / "sofa.lua"}', '--hwdec=auto-safe',
            '--ytdl-format=bestvideo[height<=1080][vcodec^=avc1]+bestaudio/best[height<=1080]/best', '--slang=es,en', '--cache=yes', '--demuxer-max-bytes=80MiB', '--demuxer-max-back-bytes=20MiB',
            *([f'--fs-screen-name={screen}'] if screen else []), '--', target]


def play(target, title='', screen=None):
    """target: identificador de YouTube, enlace http(s) o archivo que ya está en este PC."""
    if missing():
        raise RuntimeError('Falta instalar: ' + missing())
    ident = target if re.fullmatch(r'[\w-]{11}', str(target)) else video(target)
    if ident:
        url = 'https://www.youtube.com/watch?v=' + ident
    elif urllib.parse.urlsplit(str(target)).scheme in ('http', 'https'):
        url = str(target)
    elif Path(target).is_file():
        url = str(Path(target).resolve())
    else:
        raise ValueError('No sé cómo abrir eso')
    if command('get_property', 'pid'):
        command('loadfile', url)
        command('set_property', 'pause', False)
    else:
        if screen is None:
            try:
                screen = tv(screens())
            except Exception:
                screen = ''
        SOCKET.unlink(missing_ok=True)
        log = (R / 'nimbo-sofa.log').open('wb')
        subprocess.Popen(['systemd-run', '--user', '--scope', '--quiet', '--collect', *arguments(url, screen)] if shutil.which('systemd-run') and not os.environ.get('ÁGORA_PRUEBAS') else arguments(url, screen),
                         stdout=log, stderr=log, stdin=subprocess.DEVNULL, start_new_session=True)
    NOW.write_text(json.dumps({'id': ident, 'titulo': title or 'Vídeo', 'at': time.time()}))
    threading.Thread(target=dress, args=(ident,), daemon=True).start()
    return True


def dress(ident):
    """Cuando arranca: delante de todo en la tele, y los tramos que se saltan."""
    end = time.monotonic() + 15
    while command('get_property', 'pid') is None:
        if time.monotonic() > end:
            return
        time.sleep(.3)
    try:
        from workspace import kwin
        kwin("for(const w of workspace.windowList())if(String(w.desktopFileName)==='" + APP + "'){w.keepAbove=true;workspace.activeWindow=w;}")
    except Exception:
        pass
    parts = segments(ident) if ident else []
    if parts:
        while not command('get_property', 'duration') and time.monotonic() < end + 30:
            time.sleep(.4)
        command('script-message', 'nimbo-tramos', ';'.join(f'{a:.2f},{b:.2f}' for a, b in parts))


def status():
    where = command('get_property', 'time-pos', wait=.6)
    alive = where is not None or command('get_property', 'pid', wait=.6) is not None
    if not alive:
        return {}
    try:
        now = json.loads(NOW.read_text())
    except (OSError, ValueError):
        now = {}
    return {'titulo': command('get_property', 'media-title', wait=.6) or now.get('titulo', ''), 'va': clock(where if isinstance(where, (int, float)) else 0) or '0:00', 'dura': clock(command('get_property', 'duration', wait=.6) or 0),
            'pausa': command('get_property', 'pause', wait=.6) is True}


def press(key):
    if key not in KEYS:
        raise ValueError('Botón no disponible')
    if key == 'cerrar':                           # al salir ya no contesta
        there = command('get_property', 'pid') is not None
        command('quit')
        return there
    return command(*KEYS[key]) is not None
