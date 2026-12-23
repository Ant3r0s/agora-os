"""Mando a distancia de Nimbo para Telegram: tarjetas con botones y lo que hace cada uno.

Cada botón lleva un código corto y cerrado; aquí no llega texto libre ni se ejecutan órdenes de terminal.
Los permisos de Nimbo se pueden retirar desde Telegram, pero no conceder: son el freno del propio bot.
"""
import os
import re
import subprocess
import time
from collections import namedtuple
from pathlib import Path

import nimbo_largo
import nimbo_permisos
import nimbo_routing

Card = namedtuple('Card', 'text rows files', defaults=((), ()))
HOME = Path.home()
R = Path(os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}'))
LIVE = ('preparando', 'ejecutando')
APPS = (('Chrome', 'google-chrome.desktop'), ('Archivos', 'org.kde.dolphin.desktop'), ('ChatGPT', 'chatgpt.desktop'),
        ('Software', 'org.kde.discover.desktop'), ('Discord', 'discord.desktop'), ('VLC', 'vlc.desktop'))
PAGES = (('Centro', 'control'), ('Ciudad', 'agents'), ('Conversación', 'chat'), ('Espacios', 'workspace'), ('Agenda', 'calendar'), ('Encargos', 'advanced'))
POWER = {'suspend': 'Suspender', 'reboot': 'Reiniciar', 'poweroff': 'Apagar'}
CONFIRM = 60


def run(*args, timeout=8):
    done = subprocess.run(args, capture_output=True, text=True, errors='replace', timeout=timeout)
    if done.returncode:
        raise RuntimeError((done.stderr or done.stdout).strip()[:160] or args[0] + ' no respondió')
    return done.stdout.strip()


def quiet(*args):
    try:
        return run(*args, timeout=4)
    except (OSError, RuntimeError, subprocess.SubprocessError):
        return ''


def centro(method, *args):
    try:
        return run('qdbus6', 'org.nimbo.Centro', '/Centro', 'org.nimbo.Centro.' + method, *args)
    except (OSError, RuntimeError, subprocess.SubprocessError):
        raise RuntimeError('Centro no responde. ¿Está Nimbo abierto en el PC?') from None


def locked():
    # Si no se puede saber, se trata como bloqueado.
    return quiet('qdbus6', 'org.freedesktop.ScreenSaver', '/ScreenSaver', 'org.freedesktop.ScreenSaver.GetActive') != 'false'


def heavy(*args, timeout=60):
    """Programas pesados, fuera del límite de memoria del bot."""
    return run('systemd-run', '--user', '--wait', '--pipe', '--collect', '--quiet', '--property=MemoryMax=1500M',
               f'--property=RuntimeMaxSec={timeout}', *args, timeout=timeout + 5)


BACK = [('‹ Panel', 'v:panel')]


# ---------- tarjetas ----------
def switch():
    """Codex o Claude de un toque, con lo que le queda a cada uno."""
    import nimbo_cuotas
    import nimbo_cuotas_claude
    now, row = str(nimbo_routing.selected()), []
    for key, title, source in (('codex', 'Codex', nimbo_cuotas), ('claude', 'Claude', nimbo_cuotas_claude)):
        left = next((w['remaining'] for w in (source.read() or {}).get('windows', []) if w.get('minutes') == 300), None)
        row.append((('✅ ' if now.split(':')[0] == key else '') + title + (f' · {left:.0f} %' if left is not None else ''), 'b:' + key))
    return row


def panel():
    name, jobs = nimbo_routing.label(nimbo_routing.selected()), [j for j in nimbo_largo.list_jobs() if j['status'] in LIVE]
    return Card(f'🏙 Nimbo\nPiensa con {name} · ' + (f'{len(jobs)} en marcha' if jobs else 'sin encargos en marcha')
                + (' · PC bloqueado' if locked() else ''), [
        switch(),
        [('🧠 Motor y límites', 'v:motor'), ('📋 Encargos', 'v:jobs')],
        [('🏙 Especialistas', 'v:city:0'), ('🖥 Mi PC', 'v:pc')],
        [('🔊 Sonido y brillo', 'v:media'), ('🚀 Abrir en el PC', 'v:open')],
        [('⏰ Programadas', 'v:timed'), ('🧾 Memoria', 'v:memory')],
        [('🎛 Rutinas', 'v:routine'), ('🔐 Permisos', 'v:perms')],
        [('📸 Captura', 'shot'), ('🔒 Bloquear', 'lock'), ('⏻ Energía', 'v:power')]])


def engine():
    from nimbo_telegram import quota
    route = str(nimbo_routing.selected())
    mark = lambda key, title: (('● ' if route == key else '') + title, 'm:' + key)
    return Card('Motor: ' + nimbo_routing.label(route) + '\n\n' + quota(), [
        [mark('codex', 'Codex'), mark('claude', 'Claude')],
        [mark('claude:opus', 'Opus'), mark('claude:sonnet', 'Sonnet'), mark('claude:haiku', 'Haiku')],
        [mark(nimbo_routing.AUTO, 'OpenRouter gratis')], [('↻ Actualizar', 'v:motor'), *BACK]])


def timed():
    import nimbo_programadas as p
    rows = p.rows()
    text = '\n\n'.join(('⏰ ' if r['activa'] else '⏸ ') + p.when(r) + '\n' + r['texto'][:160] + ('\n' + r['estado'] if r['estado'] else '') for r in rows)
    return Card(text or 'No hay tareas programadas. Pídemela normal: «cada viernes a las 9 resume las facturas».',
                [[(('⏸ ' if r['activa'] else '▶️ ') + r['texto'][:26], f"t:{r['id']}:x"), ('🗑', f"t:{r['id']}:d")] for r in rows[:12]] + [BACK])


def memory():
    import nimbo_memoria as m
    rows = m.rows()
    return Card('\n'.join('· ' + r['text'] for r in rows[-40:])[:3500] or 'Todavía no recuerdo nada. Dime «recuerda que…».', [[('🗑 ' + r['text'][:40], 'n:' + r['id'])] for r in rows[-8:]] + [BACK])


def job_list():
    from nimbo_agente import live
    now = [r for r in live() if r['status'] == 'ejecutando']
    if now:                                   # qué está haciendo ahora mismo, sin preguntárselo al motor
        lines = [('Claude' if r['route'] == 'claude' else 'Codex') + ': ' + r['goal'][:120] + '\n  ' + r['last'][:120]
                 + ''.join(f"\n  {a['name']} ({a['title'].capitalize()}): {a['text'][:80]}" for a in r['agents'].values() if a['state'] == 'trabajando') for r in now]
        return Card('Ahora mismo\n\n' + '\n\n'.join(lines), [[('■ Detener', 'halt'), ('↻ Actualizar', 'v:jobs')], [('📋 Encargos', 'v:jobs2'), *BACK]])
    return old_jobs()


def old_jobs():
    rows = nimbo_largo.list_jobs()[:8]
    icon = {'terminado': '✅', 'a medias': '🟡', 'no conseguido': '⚠️', 'error': '❌', 'interrumpido': '⏹'}
    return Card('Tus encargos. Para uno nuevo escribe /hermes y lo que necesitas.' if rows else 'Todavía no hay encargos. Escribe /hermes y lo que necesitas.',
                [[(icon.get(j['status'], '⏳') + ' ' + j.get('goal', '')[:44], 'j:' + j['id'])] for j in rows] + [[('↻ Actualizar', 'v:jobs'), *BACK]])


def find(ident):
    job = next((j for j in nimbo_largo.list_jobs() if j['id'] == ident), None)
    if not job:
        raise ValueError('Ese encargo ya no está en la lista')
    return job


def job_card(ident):
    job = find(ident)
    text = [job['status'].upper() + ' · ' + job.get('goal', '')[:300]]
    if job.get('plan'):
        text.append('\n'.join({'hecho': '✅', 'en curso': '▶️', 'fallido': '❌'}.get(s['state'], '▫️') + ' ' + s['text'] for s in job['plan']))
    team = [a for a in (job.get('agents') or {}).values()]
    if team:
        text.append('\n'.join(f"{a['name']} ({a['title'].capitalize()}): {a['text'][:90]}" for a in team[-8:]))
    if job['status'] in LIVE:
        text.append('Ahora: ' + job.get('last', '')[:200])
    elif job.get('answer') or job.get('error'):
        text.append((job.get('answer') or job['error'])[:2200])
    rows, ask = [], nimbo_largo.pending(job)
    if ask:
        rows.append(permission_row(job, ask))
    if job['status'] in LIVE:
        rows.append([('■ Detener', 'stop:' + ident), ('↻ Actualizar', 'j:' + ident)])
    elif job.get('files') and job.get('project'):
        rows.append([('📎 Enviarme los archivos', 'f:' + ident)])
    return Card('\n\n'.join(text), rows + [[('‹ Encargos', 'v:jobs'), *BACK]])


def permission_row(job, ask):
    return [('✅ Permitir', f"p:{job['id']}:{int(ask['id'])}:1"), ('✋ No', f"p:{job['id']}:{int(ask['id'])}:0")]


def permission(job, ask):
    return Card('✋ Nimbo te pide permiso para ' + ask['text'] + '\n\nEncargo: ' + job.get('goal', '')[:160]
                + '\nSin respuesta en 4 minutos, no se hace.', [permission_row(job, ask)])


def question(row):
    from nimbo_equipo import TEAM
    who = TEAM[row['slot']].title.capitalize() if row['slot'] in TEAM else 'Nimbo'
    options = [(('✅ ' if v in ('si', 'siempre') else '✋ ' if v == 'no' else '') + label[:40], f"w:{row['id']}:{v}") for v, label in row['options']]
    return Card(f"✋ {who} pregunta\n{row['text']}" + ('\n\n' + row['detail'][:2500] + ('\n⚠ Hay más: míralo entero en Nimbo antes de aceptar.' if len(row['detail']) > 2500 else '') if row['detail'].strip() else '') + '\n\nSin respuesta en 15 minutos, no se hace.',
                [options] if len(options) == 2 else [[o] for o in options])


def city(page):
    from nimbo_equipo import TEAM
    team = list(TEAM.values())
    page = max(0, min(2, page))
    part = team[page * 8:page * 8 + 8]
    rows = [[(r.title.capitalize(), 'e:' + r.key) for r in part[i:i + 2]] for i in range(0, 8, 2)]
    turn = ([('‹', f'v:city:{page - 1}')] if page else []) + ([('›', f'v:city:{page + 1}')] if page < 2 else [])
    return Card(f'Especialistas · barrio {page + 1} de 3', rows + [turn + BACK])


def specialist(key):
    from nimbo_equipo import TEAM
    from nimbo_equipo import card
    r, known = TEAM[key], card(key)['learned']
    return Card(f"{r.title} · {r.place}\n{r.detail}. {r.style}\n\nPor ejemplo:\n" + '\n'.join('· ' + e for e in card(key)['examples'])
                + ('\n\nHa aprendido: ' + ', '.join(k['nombre'] for k in known[:12]) if known else '')
                + '\n\nEstás en su edificio: escribe y habláis aquí. Sal con /panel.', [[('‹ Especialistas', 'v:city:0'), *BACK]])


def pc():
    import psutil
    mem, disk = psutil.virtual_memory(), psutil.disk_usage(str(HOME))
    battery = psutil.sensors_battery()
    lines = [f'CPU {psutil.cpu_percent(.3):.0f} % · RAM {mem.percent:.0f} % ({mem.available / 2**30:.1f} GB libres)',
             f'Disco {disk.percent:.0f} % ({disk.free / 2**30:.0f} GB libres)',
             f'Batería {battery.percent:.0f} %' + (' · cargando' if battery.power_plugged else '') if battery else 'Sin batería',
             f'Encendido hace {(time.time() - psutil.boot_time()) / 3600:.0f} h · ' + ('bloqueado' if locked() else 'desbloqueado')]
    wifi = next((line[4:] for line in quiet('nmcli', '-t', '-f', 'ACTIVE,SSID', 'dev', 'wifi', 'list', '--rescan', 'no').splitlines()
                 if line.startswith(('yes:', 'sí:'))), '')
    if wifi:
        lines.append('Wi-Fi ' + wifi)
    bad = [line.split()[0] for line in quiet('systemctl', '--user', '--failed', '--plain', '--no-legend').splitlines() if line.strip()]
    lines.append('Servicios con fallo: ' + ', '.join(bad[:4]) if bad else 'Servicios sin fallos')
    return Card('🖥 Tu PC\n' + '\n'.join(lines), [[('↻ Actualizar', 'v:pc'), ('📸 Captura', 'shot')], [('Reactivar agentes y oído', 'wake')], BACK])


def media():
    volume = re.search(r'([\d.]+)(.*MUTED)?', quiet('wpctl', 'get-volume', '@DEFAULT_AUDIO_SINK@').removeprefix('Volume:'))
    now = quiet('playerctl', 'metadata', '--format', '{{artist}} · {{title}}').strip(' ·')
    state = f'Volumen {float(volume[1]) * 100:.0f} %' + (' · silenciado' if volume[2] else '') if volume else 'Volumen sin datos'
    return Card('🔊 ' + state + '\n' + (now or 'Nada sonando'), [
        [('🔉 −', 's:down'), ('🔇', 's:mute'), ('🔊 +', 's:up')], [('⏮', 's:previous'), ('⏯', 's:play-pause'), ('⏭', 's:next')],
        [('🔅 Brillo −', 's:dim'), ('🔆 Brillo +', 's:bright')], BACK])


def launcher():
    pair = lambda items, code: [[(t, code + v) for t, v in items[i:i + 3]] for i in range(0, len(items), 3)]
    return Card('Abrir en el PC: arriba aplicaciones, abajo páginas de Nimbo. Para manejar una por dentro usa /pantalla.', [*pair(APPS, 'a:'), *pair(PAGES, 'o:'), BACK])


def routine():
    return Card('Rutinas', [[('Trabajo', 'r:trabajo'), ('Presentación', 'r:presentacion'), ('Ahorro', 'r:ahorro')], [('↶ Dejarlo como estaba', 'r:restaurar')], BACK])


def perms():
    policy = nimbo_permisos.policy()
    return Card('Permisos de Nimbo\n' + '\n'.join(('✅ ' if policy[k] else '⛔ ') + n for k, n in nimbo_permisos.NAMES.items())
                + '\n\nDesde aquí puedes quitarlos. Para volver a darlos, usa el PC.',
                [[('Quitar ' + n, 'q:' + k)] for k, n in nimbo_permisos.NAMES.items() if policy[k]] + [BACK])


def power():
    return Card('Energía. Si lo suspendes o lo apagas, no podrás encenderlo desde Telegram.',
                [[(name, 'z:' + key) for key, name in POWER.items()], BACK])


VIEWS = {'timed': timed, 'memory': memory, 'jobs2': old_jobs, 'panel': panel, 'motor': engine, 'jobs': job_list, 'pc': pc, 'media': media, 'open': launcher, 'routine': routine, 'perms': perms, 'power': power}
SOUND = {'up': ('wpctl', 'set-volume', '@DEFAULT_AUDIO_SINK@', '5%+', '--limit', '1'), 'down': ('wpctl', 'set-volume', '@DEFAULT_AUDIO_SINK@', '5%-'),
         'mute': ('wpctl', 'set-mute', '@DEFAULT_AUDIO_SINK@', 'toggle'), 'dim': ('brightnessctl', 'set', '10%-'), 'bright': ('brightnessctl', 'set', '+10%'),
         'previous': ('playerctl', 'previous'), 'play-pause': ('playerctl', 'play-pause'), 'next': ('playerctl', 'next')}


# ---------- acciones ----------
def set_engine(route):
    if not nimbo_routing.valid(route):
        raise ValueError('Ese motor no está disponible')
    try:
        centro('Brain', route)
    except RuntimeError:
        nimbo_routing.select(route)       # sin Centro abierto, queda elegido igualmente
        return
    until = time.monotonic() + 2
    while nimbo_routing.selected() != route and time.monotonic() < until:
        time.sleep(.1)


def capture():
    nimbo_permisos.require('pantalla', 'Captura para Telegram')
    if locked():
        raise RuntimeError('El PC está bloqueado; no hago capturas.')
    file = R / f'nimbo-telegram-{time.time_ns()}.png'
    try:
        heavy('spectacle', '-b', '-n', '-f', '-o', str(file), timeout=25)
        for _ in range(20):
            if file.is_file() and file.stat().st_size:
                break
            time.sleep(.2)
        if not file.is_file():
            raise RuntimeError('No llegó la captura')
        return file
    except Exception:
        file.unlink(missing_ok=True)
        raise


def deliverables(ident):
    """Archivos del encargo, solo de su carpeta y con topes de número y tamaño."""
    nimbo_permisos.require('archivos', 'Enviar archivos a Telegram')
    job = find(ident)
    root = Path(job['project']).resolve()
    if root.parent != nimbo_largo.PROJECTS.resolve() or not root.is_dir():
        raise ValueError('La carpeta de ese encargo ya no existe')
    out = []
    for row in job.get('files') or []:
        path = (root / row['path']).resolve()
        if root in path.parents and path.is_file() and '.nimbo' not in path.parts and 0 < path.stat().st_size < 45_000_000:
            out.append(path)
    return out[:10], max(0, len(job.get('files') or []) - len(out[:10]))


def press(data):
    """Un botón → (aviso breve, tarjeta o None)."""
    kind, _, rest = data.partition(':')
    if kind == 'v':
        name, _, arg = rest.partition(':')
        return '', city(int(arg or 0)) if name == 'city' else VIEWS[name]()
    if kind == 'm':
        set_engine(rest)
        return 'Ahora pienso con ' + nimbo_routing.label(rest), engine()
    if kind == 'b':
        if rest not in ('codex', 'claude'):
            raise ValueError('Ese motor no está disponible')
        if str(nimbo_routing.selected()).split(':')[0] != rest:      # si ya es Claude Opus, se queda en Opus
            set_engine(rest)
        return 'Ahora pienso con ' + nimbo_routing.label(rest), panel()
    if kind == 'j':
        return '', job_card(rest)
    if kind == 'stop':
        return nimbo_largo.cancel(rest), None
    if kind == 'p':
        ident, number, ok = rest.split(':')
        return nimbo_largo.reply(ident, ok == '1', int(number)), None
    if kind == 'w':
        from nimbo_agente import answer_question
        return answer_question(*rest.split(':', 1)), None
    if kind == 'f':
        files, missing = deliverables(rest)
        return 'Enviando…', Card(f'{len(files)} archivos' + (f'. Faltan {missing}: están en la carpeta del proyecto en el PC.' if missing else '.'), (), files)
    if kind == 'e':
        return '', specialist(rest)
    if kind == 's':
        run(*SOUND[rest])
        return 'Hecho', media()
    if kind == 'a':
        if rest not in dict((v, t) for t, v in APPS):
            raise ValueError('Aplicación no disponible')
        if locked():
            raise RuntimeError('El PC está bloqueado')
        centro('Launch', rest)
        return 'Abriendo en el PC', None
    if kind == 'o':
        if rest not in dict((v, t) for t, v in PAGES):
            raise ValueError('Página no disponible')
        if locked():
            raise RuntimeError('El PC está bloqueado')
        centro('Open', rest)
        return 'Abierta en el PC', None
    if kind == 'r':
        if rest not in ('trabajo', 'presentacion', 'ahorro', 'restaurar'):
            raise ValueError('Rutina no disponible')
        centro('Routine', rest)
        return 'Rutina pedida', None
    if kind == 'q':
        try:
            centro('Permission', rest, 'false')
        except RuntimeError:
            pass
        nimbo_permisos.set_permission(rest, False)       # queda guardado aunque Centro no esté abierto
        return 'Permiso retirado', perms()
    if kind == 'z':
        return '', Card(f'¿Seguro que quieres {POWER[rest].lower()} el PC?', [[('Sí, ' + POWER[rest].lower(), f'zz:{rest}:{int(time.time())}'), ('No', 'v:panel')]])
    if kind == 'zz':
        action, stamp = rest.split(':')
        if action not in POWER or not 0 <= time.time() - int(stamp) <= CONFIRM:
            return 'Ese botón ha caducado. Vuelve a pedirlo.', power()
        run('systemd-run', '--user', '--collect', '--quiet', '--on-active=4', 'systemctl', action)
        return POWER[action] + ' en 4 segundos', None
    if data == 'halt':
        from nimbo_agente import halt
        return 'Detenido' if halt() else 'Ya había terminado', None
    if kind == 't':
        import nimbo_programadas as p
        ident, action = rest.split(':')
        row = next((r for r in p.rows() if r['id'] == ident), None)
        if not row:
            raise ValueError('Esa tarea ya no existe')
        p.remove(ident) if action == 'd' else p.mark(ident, activa=not row['activa'], creada=time.time())
        return 'Borrada' if action == 'd' else 'Pausada' if row['activa'] else 'Activada', timed()
    if kind == 'n':
        import nimbo_memoria
        nimbo_memoria.forget(rest)
        return 'Olvidado', memory()
    if data == 'lock':
        run('loginctl', 'lock-session')
        return 'PC bloqueado', None
    if data == 'wake':
        run('systemctl', '--user', 'start', 'taller-agentes', *(['taller-oido'] if nimbo_permisos.policy()['microfono'] else []))
        return 'Reactivados', None
    if data == 'shot':
        return 'Haciendo la captura…', Card('Captura de ahora mismo', (), [capture()])
    raise ValueError('Botón no reconocido')


# ---------- notas de voz ----------
def transcribe(source):
    """Local: la nota de voz no sale del PC; solo el texto va al motor."""
    models = HOME / '.local/share/neon-jarvis/models'
    model = next((models / n for n in ('ggml-small.bin', 'ggml-base.bin', 'ggml-tiny.bin') if (models / n).is_file()), None)
    if not model:
        raise RuntimeError('No encuentro el modelo de voz en el PC')
    wav = Path(source).with_suffix('.wav')
    try:
        heavy('ffmpeg', '-nostdin', '-loglevel', 'error', '-y', '-t', '180', '-i', str(source), '-ar', '16000', '-ac', '1', str(wav), timeout=40)
        text = heavy(str(HOME / '.local/bin/whisper-cli'), '-m', str(model), '-f', str(wav), '-l', 'es', '-nt', '-np', timeout=150)
    finally:
        wav.unlink(missing_ok=True)
    text = ' '.join(re.sub(r'\[[^\]]*\]|\([^)]*\)', ' ', text).split())
    if not text:
        raise RuntimeError('No he entendido la nota de voz')
    return text[:3500]


def keyboard(rows):
    return {'inline_keyboard': [[{'text': t[:60], 'callback_data': d} for t, d in row] for row in rows if row]}


COMMANDS = [('panel', 'Mando a distancia de Nimbo'), ('codex', 'Pensar con Codex'), ('claude', 'Pensar con Claude'), ('nueva', 'Empezar otra conversación'), ('parar', 'Detener lo que estoy haciendo'), ('parte', 'Agenda, correo y PC de hoy'), ('deshacer', 'Deshacer el último cambio'), ('hermes', 'Encargo largo con especialistas'), ('pantalla', 'Manejar aplicaciones del PC'),
            ('encargos', 'Tus encargos'), ('motor', 'Motor, modelos y límites'), ('cuota', 'Lo que te queda'), ('captura', 'Ver la pantalla del PC'),
            ('bloquear', 'Bloquear el PC'), ('ayuda', 'Todo lo que puedo hacer')]
SHORTCUTS = {'/programadas': 'v:timed', '/memoria': 'v:memory', '/codex': 'b:codex', '/claude': 'b:claude', '/panel': 'v:panel', '/menu': 'v:panel', '/start': 'v:panel', '/encargos': 'v:jobs', '/estado': 'v:jobs', '/captura': 'shot',
             '/pc': 'v:pc', '/sonido': 'v:media', '/permisos': 'v:perms', '/energia': 'v:power', '/especialistas': 'v:city:0', '/abrir': 'v:open'}


